"""RAG 命令行检索测试脚本。

用法::

    cd backend
    python scripts/query_rag_test.py '广东物理类 600 分能上什么 985'
    python scripts/query_rag_test.py '广东物理类600分' --province 广东 --year 2025 --top-k 10

用于快速验证 ingest 后检索链路是否通、召回质量是否达标。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 允许直接以 `python scripts/query_rag_test.py` 运行
_THIS = Path(__file__).resolve()
_BACKEND_ROOT = _THIS.parent.parent
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

# 提前加载 backend/.env，让 rag_service 等模块在 import 时读到用户配置
try:
    from dotenv import load_dotenv  # type: ignore

    _ENV_PATH = _BACKEND_ROOT / ".env"
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH)
except ImportError:
    pass

from loguru import logger  # noqa: E402

from app.services.rag_service import retrieve  # noqa: E402


def _parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description="RAG 检索 CLI 测试")
    ap.add_argument(
        "query",
        nargs="?",
        default="广东物理类600分能上什么985",
        help="query 文本，默认给一个演示 query",
    )
    ap.add_argument("--province", default=None, help="过滤：省份")
    ap.add_argument("--year", type=int, default=None, help="过滤：年份")
    ap.add_argument("--category", default=None, help="过滤：category")
    ap.add_argument("--top-k", type=int, default=10, help="返回条数")
    ap.add_argument(
        "--preview",
        type=int,
        default=300,
        help="每条 chunk 预览字符数（0 = 全量）",
    )
    return ap.parse_args()


def main() -> None:
    args = _parse_args()
    filters = {
        "province": args.province,
        "year": args.year,
        "category": args.category,
    }
    # 剔除 None 值，让 rag_service 判定是否加过滤
    filters = {k: v for k, v in filters.items() if v is not None}

    logger.info(f"Query: {args.query!r}")
    logger.info(f"Filters: {filters}")

    try:
        results = retrieve(args.query, filters=filters or None, top_k=args.top_k)
    except Exception as e:
        logger.error(f"检索失败：{e}")
        sys.exit(1)

    if not results:
        print("\n[无命中] 请确认 Qdrant 中已灌库（scripts/ingest_rag.py）。")
        return

    for i, r in enumerate(results, 1):
        text = r["text"]
        if args.preview and len(text) > args.preview:
            text = text[: args.preview] + " ..."
        print(f"\n--- #{i}  score={r['score']:.4f} ---")
        print(f"[{r['metadata'].get('source', '?')}]  "
              f"category={r['metadata'].get('category', '?')} "
              f"year={r['metadata'].get('year', '?')} "
              f"province={r['metadata'].get('province', '?')}")
        print(text)


if __name__ == "__main__":
    main()
