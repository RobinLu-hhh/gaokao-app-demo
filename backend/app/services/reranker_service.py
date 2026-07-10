"""BGE-Reranker-v2-m3 Cross-Encoder 精排服务。

Cross-Encoder 输入 ``(query, chunk)`` 对，输出相关性分数，比 dense 向量的
双塔相似度更精细（因为可以做 query-doc 之间的 token 级 attention）。

使用场景：接在混合检索（dense + sparse + RRF 融合）之后，对前 40 条候选
再打一次分，取最相关的 top_k 供 LLM 使用。

对外主接口：``rerank(query, docs) -> list[float]``。
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from loguru import logger

MODEL_PATH: str = os.getenv("RERANKER_MODEL_PATH", "./models/bge-reranker-v2-m3")
DEVICE: str = os.getenv("DEVICE", "mps")
DEFAULT_MAX_LENGTH: int = int(os.getenv("RAG_RERANK_MAX_LENGTH", "1024"))


class RerankerError(RuntimeError):
    """Reranker 相关错误的统一异常类型。"""


@lru_cache(maxsize=1)
def get_reranker() -> Any:
    """加载并缓存 BGE-Reranker（进程级单例）。

    Returns:
        FlagReranker: 已加载到 ``DEVICE`` 上的模型实例。

    Raises:
        RerankerError: 模型加载失败。
    """
    try:
        from FlagEmbedding import FlagReranker  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise RerankerError(
            "未安装 FlagEmbedding，请先执行 pip install -r requirements.txt"
        ) from e

    logger.info(f"[BGE-Reranker] Loading from {MODEL_PATH} on device={DEVICE}")
    try:
        reranker = FlagReranker(MODEL_PATH, use_fp16=True, device=DEVICE)
    except Exception as e:
        raise RerankerError(
            f"BGE-Reranker 加载失败：{e}。请检查 RERANKER_MODEL_PATH={MODEL_PATH} "
            f"是否存在，或 DEVICE={DEVICE} 是否可用。"
        ) from e
    logger.success("[BGE-Reranker] Model loaded")
    return reranker


def rerank(
    query: str,
    docs: list[str],
    max_length: int = DEFAULT_MAX_LENGTH,
    normalize: bool = True,
) -> list[float]:
    """对候选文档做 Cross-Encoder 打分。

    Args:
        query: 用户 query。
        docs: 候选文档文本列表。
        max_length: 单个 (query, doc) 对的最大 token 数。表格 chunk 可能较长，
            默认 1024 兜底防止显存爆掉。
        normalize: 是否将 logit 归一化到 (0, 1) 概率区间。

    Returns:
        与 ``docs`` 等长的分数列表，值越大越相关。

    Raises:
        RerankerError: 打分过程中任何异常。
    """
    if not docs:
        return []

    reranker = get_reranker()
    pairs = [[query, d] for d in docs]
    try:
        scores = reranker.compute_score(pairs, max_length=max_length, normalize=normalize)
    except Exception as e:
        raise RerankerError(f"BGE-Reranker 打分失败：{e}") from e

    # 单条时 FlagReranker 返回 float，多条时返回 list[float]，此处统一成 list
    if isinstance(scores, (int, float)):
        return [float(scores)]
    return [float(s) for s in scores]
