"""RAG 检索主入口：Qdrant 混合检索 + RRF 融合 + BGE-Reranker 精排。

检索链路
--------
1. Query 编码：调 ``embedding_service.encode`` 得到 dense + sparse 双向量。
2. Qdrant 混合检索：一次 ``query_points`` 同时下发 dense 和 sparse prefetch，
   Server 端用 ``Fusion.RRF``（Reciprocal Rank Fusion）融合两路结果。
3. Cross-Encoder 精排：对融合 top_fused 条候选调
   ``reranker_service.rerank`` 再打分排序。
4. 输出 top_k 条最相关 chunk（含来源 metadata）。

对外主接口：``retrieve(query, filters=None, top_k=15) -> list[dict]``。
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any, Optional

from loguru import logger

from app.services.embedding_service import EmbeddingError, encode
from app.services.reranker_service import RerankerError, rerank

# ---- 常量：从 .env 读取，未配置时保姆级默认 ----
QDRANT_URL: str = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION: str = os.getenv("QDRANT_COLLECTION", "gaokao_knowledge")
TOP_DENSE: int = int(os.getenv("RAG_TOP_K_DENSE", "60"))
TOP_SPARSE: int = int(os.getenv("RAG_TOP_K_SPARSE", "60"))
TOP_FUSED: int = int(os.getenv("RAG_TOP_K_FUSED", "40"))
TOP_RERANK: int = int(os.getenv("RAG_TOP_K_RERANK", "15"))
QDRANT_TIMEOUT: float = float(os.getenv("QDRANT_TIMEOUT", "10"))
# ★ P0：相关性阈值。低于此值的 chunk 被视为"弱相关"丢弃，触发上层裸 LLM 兜底。
# BGE-Reranker 分数无严格上界，0.3 是保守起点，可根据实际召回质量微调。
RELEVANCE_THRESHOLD: float = float(os.getenv("RAG_RELEVANCE_THRESHOLD", "0.3"))


class RAGError(RuntimeError):
    """RAG 检索链路的统一异常类型。"""


@lru_cache(maxsize=1)
def get_client():
    """获取（并缓存）Qdrant 同步客户端。"""
    try:
        from qdrant_client import QdrantClient  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise RAGError(
            "未安装 qdrant-client，请先执行 pip install -r requirements.txt"
        ) from e

    logger.info(f"[RAG] Connecting Qdrant at {QDRANT_URL}")
    try:
        client = QdrantClient(url=QDRANT_URL, timeout=QDRANT_TIMEOUT)
    except Exception as e:
        raise RAGError(f"Qdrant 客户端初始化失败：{e}") from e
    return client


def _build_filter(filters: Optional[dict]):
    """把 dict 形式的过滤条件转成 Qdrant 的 ``Filter`` 对象。

    None 值会被自动忽略，方便调用方直接把 user_profile 传进来。
    """
    if not filters:
        return None
    from qdrant_client import models  # type: ignore

    must = [
        models.FieldCondition(key=k, match=models.MatchValue(value=v))
        for k, v in filters.items()
        if v is not None
    ]
    return models.Filter(must=must) if must else None


def retrieve(
    query: str,
    filters: Optional[dict] = None,
    top_k: int = TOP_RERANK,
) -> list[dict]:
    """混合检索 + RRF 融合 + 精排的一站式入口。

    Args:
        query: 用户自然语言 query，例如 "广东物理类 600 分能上什么 985"。
        filters: 元数据过滤，例如 ``{"province": "广东", "year": 2025}``；
            值为 None 的 key 会被自动忽略。
        top_k: 返回的 chunk 条数（精排后）。

    Returns:
        列表，每项形如::

            {
                "text": "chunk 原文...",
                "score": 0.9123,          # reranker 分数
                "metadata": {"source": "...", "province": "...", ...},
            }

        检索无结果时返回空列表（不抛异常）。

    Raises:
        RAGError: query 编码、Qdrant 检索、rerank 任一步骤失败。
    """
    if not query or not query.strip():
        logger.warning("[RAG] Empty query, return []")
        return []

    # 延迟导入，避免顶层依赖污染
    from qdrant_client import models  # type: ignore

    # 1. Query 编码
    try:
        vec = encode([query])[0]
    except EmbeddingError as e:
        raise RAGError(f"Query 编码失败：{e}") from e

    qfilter = _build_filter(filters)

    # 2. Qdrant Server 端 RRF 融合（1.10+ 支持 query_points prefetch）
    client = get_client()
    try:
        result = client.query_points(
            collection_name=COLLECTION,
            prefetch=[
                models.Prefetch(
                    query=vec["dense"],
                    using="dense",
                    limit=TOP_DENSE,
                    filter=qfilter,
                ),
                models.Prefetch(
                    query=models.SparseVector(
                        indices=vec["sparse"]["indices"],
                        values=vec["sparse"]["values"],
                    ),
                    using="sparse",
                    limit=TOP_SPARSE,
                    filter=qfilter,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=TOP_FUSED,
            with_payload=True,
        )
    except Exception as e:
        raise RAGError(f"Qdrant 检索失败（URL={QDRANT_URL}, coll={COLLECTION}）：{e}") from e

    fused = result.points
    if not fused:
        logger.info(f"[RAG] No hits for query={query[:60]!r} filters={filters}")
        return []

    # 3. Cross-Encoder 精排
    docs = [p.payload.get("text", "") for p in fused]
    try:
        scores = rerank(query, docs)
    except RerankerError as e:
        raise RAGError(f"Reranker 打分失败：{e}") from e

    ranked = sorted(zip(fused, scores), key=lambda x: x[1], reverse=True)[:top_k]

    # ★ P0：相关性阈值过滤。低于阈值的弱相关 chunk 全部丢弃，
    # 若全部被过滤则返回空列表，让上层触发裸 LLM 兜底，避免低质量片段误导 LLM。
    max_score = max(scores) if scores else 0.0
    min_score = min(scores) if scores else 0.0
    kept = [(p, s) for p, s in ranked if s >= RELEVANCE_THRESHOLD]
    if not kept:
        logger.warning(
            f"[RAG] all top_k below threshold {RELEVANCE_THRESHOLD} "
            f"(max={max_score:.3f} min={min_score:.3f}), fallback to plain LLM. "
            f"query={query[:60]!r} filters={filters}"
        )
        return []

    logger.info(
        f"[RAG] query={query[:60]!r} filters={filters} "
        f"fused={len(fused)} -> top_k={len(ranked)} -> kept={len(kept)} "
        f"(score range {min_score:.3f}~{max_score:.3f}, threshold={RELEVANCE_THRESHOLD})"
    )

    return [
        {
            "text": p.payload.get("text", ""),
            "score": float(s),
            "metadata": {k: v for k, v in p.payload.items() if k != "text"},
        }
        for p, s in kept
    ]


def health_check() -> dict[str, Any]:
    """检查 Qdrant 是否可连、collection 是否存在。供上层 /health 复用。"""
    try:
        client = get_client()
        exists = client.collection_exists(COLLECTION)
        return {"qdrant": "ok", "collection": COLLECTION, "exists": exists}
    except Exception as e:
        return {"qdrant": "error", "detail": str(e)}
