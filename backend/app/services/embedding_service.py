"""BGE-M3 本地推理服务（Dense + Sparse 双向量）。

设计要点
--------
- 模型常驻：通过 ``functools.lru_cache`` 保证 ``BGEM3FlagModel`` 仅加载一次，
  避免每次调用都 IO 重读 2.3GB 权重。
- MPS 加速：默认 ``DEVICE=mps``，配合 ``PYTORCH_ENABLE_MPS_FALLBACK=1``
  兜底不支持的算子（如某些 index_put 变体），M4 单条 embedding 约 30–60ms。
- fp16：``use_fp16=True`` 在 MPS 上更省内存也更快，精度损失对检索不敏感。
- 双向量：一次 forward 同时产出 dense（1024 维余弦相似度）和
  learned sparse（token_id → weight 稀疏字典），用于 Qdrant 混合检索。

对外主接口：``encode(texts, batch_size=8) -> list[dict]``。
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

from loguru import logger

# 常量：全部从 .env 读取，未配置时给出保姆级默认
MODEL_PATH: str = os.getenv("EMBEDDING_MODEL_PATH", "./models/bge-m3")
DEVICE: str = os.getenv("DEVICE", "mps")
DEFAULT_BATCH_SIZE: int = int(os.getenv("RAG_EMBED_BATCH_SIZE", "8"))
DEFAULT_MAX_LENGTH: int = int(os.getenv("RAG_EMBED_MAX_LENGTH", "8192"))


class EmbeddingError(RuntimeError):
    """Embedding 相关错误的统一异常类型。"""


@lru_cache(maxsize=1)
def get_model() -> Any:
    """加载并缓存 BGE-M3 模型（进程级单例）。

    Returns:
        BGEM3FlagModel: 已加载到 ``DEVICE`` 上的模型实例。

    Raises:
        EmbeddingError: 模型加载失败（如权重文件缺失、MPS 不可用等）。
    """
    try:
        # 延迟导入：FlagEmbedding 依赖 torch，避免顶层 import 让脚本启动变慢
        from FlagEmbedding import BGEM3FlagModel  # type: ignore
    except ImportError as e:  # pragma: no cover
        raise EmbeddingError(
            "未安装 FlagEmbedding，请先执行 pip install -r requirements.txt"
        ) from e

    logger.info(f"[BGE-M3] Loading from {MODEL_PATH} on device={DEVICE}")
    try:
        model = BGEM3FlagModel(MODEL_PATH, use_fp16=True, device=DEVICE)
    except Exception as e:
        raise EmbeddingError(
            f"BGE-M3 加载失败：{e}。请检查 EMBEDDING_MODEL_PATH={MODEL_PATH} "
            f"是否存在，或 DEVICE={DEVICE} 是否可用。"
        ) from e
    logger.success("[BGE-M3] Model loaded")
    return model


def encode(
    texts: list[str],
    batch_size: int = DEFAULT_BATCH_SIZE,
    max_length: int = DEFAULT_MAX_LENGTH,
) -> list[dict]:
    """将文本列表编码为 Dense + Sparse 双向量。

    Args:
        texts: 待编码的文本列表。
        batch_size: 批处理大小，M4 24GB 建议 8。
        max_length: 单条最大 token 数，BGE-M3 上限 8192。

    Returns:
        与输入等长的列表，每项形如::

            {
                "dense": [f1, f2, ..., f1024],           # 1024 维 float
                "sparse": {
                    "indices": [tok_id, ...],            # 稀疏项索引
                    "values":  [weight,  ...],           # 对应权重
                },
            }

    Raises:
        EmbeddingError: 编码过程中任何异常。
    """
    if not texts:
        return []

    model = get_model()
    try:
        out = model.encode(
            texts,
            batch_size=batch_size,
            max_length=max_length,
            return_dense=True,
            return_sparse=True,
            return_colbert_vecs=False,
        )
    except Exception as e:
        raise EmbeddingError(f"BGE-M3 encode 失败：{e}") from e

    results: list[dict] = []
    for dense, sparse in zip(out["dense_vecs"], out["lexical_weights"]):
        # sparse 是 {token_id_str: weight} 的 dict，转成 Qdrant 需要的 indices/values 形态
        indices = [int(k) for k in sparse.keys()]
        values = [float(v) for v in sparse.values()]
        results.append(
            {
                "dense": dense.tolist(),
                "sparse": {"indices": indices, "values": values},
            }
        )
    return results


def encode_one(text: str) -> dict:
    """便捷方法：编码单条文本。等价于 ``encode([text])[0]``。"""
    return encode([text])[0]
