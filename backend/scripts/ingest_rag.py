"""一次性 RAG 灌库脚本。

流程
----
1. 递归遍历 ``--data-dir`` 下所有 ``*.md``。
2. 从相对路径提取元数据（category / year / province / source）。
3. 分块：层级递归分块 — 先按 #/##/### 标题切，再按表格边界切，
   再按段落边界切，最后 token 滑窗硬切（512 token / 10% overlap）。
4. 批量调 ``embedding_service.encode`` 得到 dense + sparse 双向量。
5. 批量 upsert 到 Qdrant（Named Vectors + Sparse）。id 用
   ``md5(source::chunk_index)`` 稳定生成，重跑不会重复也不会漏。

用法
----
::

    cd backend
    python scripts/ingest_rag.py \\
        --data-dir ../高考志愿填报数据库 \\
        --collection gaokao_knowledge
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import uuid
from pathlib import Path
from typing import Optional

from loguru import logger

# 允许直接以 `python scripts/ingest_rag.py` 运行时找到 app 包
_THIS = Path(__file__).resolve()
_BACKEND_ROOT = _THIS.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

# 提前加载 backend/.env，让 embedding_service 等模块在 import 时读到用户配置
try:
    from dotenv import load_dotenv  # type: ignore

    _ENV_PATH = _BACKEND_ROOT / ".env"
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH)
except ImportError:
    pass

from app.services.embedding_service import encode  # noqa: E402

# ---- 分块常量 ----
CHUNK_TOKENS = int(os.getenv("RAG_CHUNK_TOKENS", "512"))
OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "51"))  # ~10%
MIN_CHUNK_CHARS = int(os.getenv("RAG_MIN_CHUNK_CHARS", "20"))
BATCH_SIZE = int(os.getenv("RAG_INGEST_BATCH", "32"))

# markdown 表格识别：|---|---| 分隔行 + 至少一行数据
TABLE_RE = re.compile(
    r"(\n\|.+\|\n\|[-:\| ]+\|\n(?:\|.+\|\n?)+)",
    re.MULTILINE,
)

# 目录名 → 语义 category 映射
_CATEGORY_MAP = {
    "01_各省分数线": "分数线",
    "02_各省位次表": "位次表",
    "03_大学招生计划": "招生计划",
    "04_专业招生详情": "专业详情",
}

# 34 个省市自治区 + 特别行政区。用于 province 抽取的白名单。
PROVINCES = [
    "北京", "天津", "河北", "山西", "内蒙古",
    "辽宁", "吉林", "黑龙江",
    "上海", "江苏", "浙江", "安徽", "福建", "江西", "山东",
    "河南", "湖北", "湖南", "广东", "广西", "海南",
    "重庆", "四川", "贵州", "云南", "西藏",
    "陕西", "甘肃", "青海", "宁夏", "新疆",
    "台湾", "香港", "澳门",
]

# category 抽取：路径首段以 "01_/02_/03_/04_" 前缀开头即可命中
_CATEGORY_PREFIX_MAP = {
    "01": "分数线",
    "02": "位次表",
    "03": "招生计划",
    "04": "专业详情",
}


def extract_category(md_path: Path, root: Path) -> str:
    """从相对路径首段的 ``01/02/03/04_...`` 数字前缀判定 category。

    只看 **目录名前 2 位数字**，不依赖文件名匹配，避免因文件名各异漏判。
    命中不到时回落成首段目录名本身；再没有则返回 "未知"。
    """
    rel = md_path.relative_to(root)
    parts = rel.parts
    if not parts:
        return "未知"
    top = parts[0]
    prefix = top[:2]
    if prefix in _CATEGORY_PREFIX_MAP:
        return _CATEGORY_PREFIX_MAP[prefix]
    # 兼容旧映射（万一目录里就叫 "分数线" 之类）
    return _CATEGORY_MAP.get(top, top)


def extract_province(md_path: Path, chunk_text: str) -> Optional[str]:
    """双重策略抽 province：优先路径匹配，其次扫内容前 200 字。

    Args:
        md_path: 文档路径（用它的 str 形式扫是否包含省名）。
        chunk_text: 当前 chunk 文本（截前 200 字符匹配）。

    Returns:
        命中的省份名（如 "广东"），全都没匹配返回 ``None``。
    """
    # 1) 路径匹配：把整个绝对路径转字符串，看是否包含省名
    path_str = str(md_path)
    for prov in PROVINCES:
        if prov in path_str:
            return prov

    # 2) 内容匹配：扫 chunk 开头 200 字符
    head = (chunk_text or "")[:200]
    for prov in PROVINCES:
        if prov in head:
            return prov

    return None


# ---------- 元数据抽取 ----------
def parse_meta_from_path(md_path: Path, root: Path) -> dict:
    """从相对路径抽 **文件级** 元数据（不含 province，因为需按 chunk 内容再判）。

    对不满足约定的路径，尽力兜底而不抛异常。
    """
    rel = md_path.relative_to(root)
    parts = rel.parts
    category = extract_category(md_path, root)
    year = next(
        (int(p) for p in parts if p.isdigit() and len(p) == 4),
        None,
    )
    return {
        "category": category,
        "year": year,
        "source": str(rel),
    }


# ---------- 分块 ----------
def split_by_tables(text: str) -> list[tuple[str, bool]]:
    """把文本切成 ``[(片段, 是否表格), ...]``，表格整块保留不再细切。"""
    parts: list[tuple[str, bool]] = []
    last = 0
    for m in TABLE_RE.finditer(text):
        if m.start() > last:
            parts.append((text[last : m.start()], False))
        parts.append((m.group(1), True))
        last = m.end()
    if last < len(text):
        parts.append((text[last:], False))
    return parts


def chunk_markdown(text: str, encoder, level: int = 1) -> list[str]:
    """层级递归分块：标题 → 表格 → 段落 → 硬切 四级 fallback。

    Args:
        text: 待分块的 Markdown 文本。
        encoder: tiktoken encoder，用于 token 计数。
        level: 当前递归的标题层级（1=``#``, 2=``##``, 3=``###``）。

    Returns:
        分块后的文本片段列表。
    """
    # 终止条件：当前块 token 数已达标
    if len(encoder.encode(text)) <= CHUNK_TOKENS:
        stripped = text.strip()
        return [stripped] if stripped else []

    # ---- 第一优先级：按标题层级切 ----
    if level <= 3:
        # 使用零宽断言确保标题行本身保留在子块开头
        heading_patterns = {
            1: r"^(?=#{1}\s)",
            2: r"^(?=#{2}\s)",
            3: r"^(?=#{3}\s)",
        }
        pattern = heading_patterns[level]
        segments = re.split(pattern, text, flags=re.MULTILINE)
        segments = [s.strip() for s in segments if s.strip()]

        # 如果只切出一个块（说明该级标题没命中），继续下一级
        if len(segments) > 1:
            chunks: list[str] = []
            for seg in segments:
                chunks.extend(chunk_markdown(seg, encoder, level=1))  # 每个子块重新从 level=1 开始
            return chunks
        else:
            # 未命中该级标题，尝试更深的标题层级
            return chunk_markdown(text, encoder, level=level + 1)

    # ---- 第二优先级：按表格边界切 ----
    # （level > 3 时走到这里：没有更深标题了）
    result: list[str] = []
    for seg, is_table in split_by_tables(text):
        if is_table:
            seg = seg.strip()
            if seg:
                result.append(seg)
            continue

        # 非表格块
        if len(encoder.encode(seg)) <= CHUNK_TOKENS:
            seg = seg.strip()
            if seg:
                result.append(seg)
        else:
            # ---- 第三优先级：按段落边界（空行）切 ----
            paragraphs = re.split(r"\n\n+", seg)
            for para in paragraphs:
                para = para.strip()
                if not para:
                    continue
                if len(encoder.encode(para)) <= CHUNK_TOKENS:
                    result.append(para)
                else:
                    # ---- 第四优先级：硬切 ----
                    result.extend(_hard_cut(para, encoder))

    return result


def _hard_cut(text: str, encoder) -> list[str]:
    """最后手段：无视语义结构，按 token 滑窗硬切。

    Args:
        text: 单段过长文本。
        encoder: tiktoken encoder。

    Returns:
        硬切后的片段列表。
    """
    tokens = encoder.encode(text)
    step = max(1, CHUNK_TOKENS - OVERLAP)
    chunks: list[str] = []
    i = 0
    while i < len(tokens):
        piece = encoder.decode(tokens[i : i + CHUNK_TOKENS]).strip()
        if piece:
            chunks.append(piece)
        i += step
    return chunks


def chunk_text(text: str, encoder) -> list[str]:
    """入口：层级递归分块 + 短块过滤。"""
    chunks = chunk_markdown(text, encoder, level=1)
    return [c for c in chunks if len(c) >= MIN_CHUNK_CHARS]


# ---------- Qdrant collection ----------
def ensure_collection(client, name: str) -> None:
    """确保 collection 存在，缺失时按 Named Vectors + Sparse 结构建。"""
    from qdrant_client import models  # type: ignore

    if client.collection_exists(name):
        logger.info(f"Collection {name} already exists, skip create")
        return

    client.create_collection(
        collection_name=name,
        vectors_config={
            "dense": models.VectorParams(
                size=1024,
                distance=models.Distance.COSINE,
            ),
        },
        sparse_vectors_config={
            "sparse": models.SparseVectorParams(
                index=models.SparseIndexParams(on_disk=False),
            ),
        },
    )
    logger.success(f"Created collection {name}")


def stable_id(source: str, idx: int) -> str:
    """稳定 point id：``md5(source::idx)`` 转 UUID 格式。

    重跑会覆盖同 id，不会产生脏数据。
    """
    h = hashlib.md5(f"{source}::{idx}".encode()).hexdigest()
    return str(uuid.UUID(h))


def _flush(client, collection: str, batch: list[tuple[str, str, dict]]) -> None:
    """把一个 batch 上传到 Qdrant。batch 元素形如 ``(id, text, payload)``。"""
    from qdrant_client import models  # type: ignore

    vecs = encode([b[1] for b in batch])
    points = [
        models.PointStruct(
            id=pid,
            vector={
                "dense": v["dense"],
                "sparse": models.SparseVector(
                    indices=v["sparse"]["indices"],
                    values=v["sparse"]["values"],
                ),
            },
            payload=payload,
        )
        for (pid, _text, payload), v in zip(batch, vecs)
    ]
    client.upsert(collection_name=collection, points=points)
    logger.info(f"Upserted {len(points)} points")


# ---------- 主流程 ----------
def main() -> None:
    ap = argparse.ArgumentParser(description="RAG 一次性灌库脚本")
    ap.add_argument(
        "--data-dir",
        required=True,
        help="包含 .md 的知识库根目录，如 ../高考志愿填报数据库",
    )
    ap.add_argument(
        "--collection",
        default=os.getenv("QDRANT_COLLECTION", "gaokao_knowledge"),
        help="Qdrant collection 名（默认取 .env 中的 QDRANT_COLLECTION）",
    )
    ap.add_argument(
        "--qdrant-url",
        default=os.getenv("QDRANT_URL", "http://localhost:6333"),
        help="Qdrant URL（默认取 .env 中的 QDRANT_URL）",
    )
    args = ap.parse_args()

    try:
        import tiktoken  # type: ignore
        from qdrant_client import QdrantClient  # type: ignore
    except ImportError as e:
        logger.error(f"依赖缺失：{e}。请先 pip install -r requirements.txt")
        sys.exit(1)

    encoder = tiktoken.get_encoding("cl100k_base")

    root = Path(args.data_dir).resolve()
    if not root.exists():
        logger.error(f"data-dir 不存在: {root}")
        sys.exit(1)

    try:
        client = QdrantClient(url=args.qdrant_url, timeout=60)
        ensure_collection(client, args.collection)
    except Exception as e:
        logger.error(f"连接 Qdrant 失败（{args.qdrant_url}）：{e}")
        logger.error("请先 `docker compose up -d qdrant` 并等待就绪")
        sys.exit(1)

    md_files = sorted(root.rglob("*.md"))
    logger.info(f"Found {len(md_files)} md files under {root}")

    batch: list[tuple[str, str, dict]] = []
    total_chunks = 0
    for md in md_files:
        try:
            meta = parse_meta_from_path(md, root)
            text = md.read_text(encoding="utf-8")
        except Exception as e:
            logger.warning(f"Skip {md}: {e}")
            continue

        chunks = chunk_text(text, encoder)
        total_chunks += len(chunks)
        for i, ch in enumerate(chunks):
            province = extract_province(md, ch)
            payload = {**meta, "province": province, "text": ch, "chunk_index": i}
            batch.append((stable_id(meta["source"], i), ch, payload))
            if len(batch) >= BATCH_SIZE:
                _flush(client, args.collection, batch)
                batch = []

    if batch:
        _flush(client, args.collection, batch)

    logger.success(
        f"Done. {len(md_files)} files -> {total_chunks} chunks ingested "
        f"into collection={args.collection}"
    )


if __name__ == "__main__":
    main()
