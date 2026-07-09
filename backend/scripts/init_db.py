"""建表脚本：连接 MySQL 并创建/重建所有表。

用法（在 backend/ 目录下）：
    python -m scripts.init_db          # 建表（已存在则跳过）
    python -m scripts.init_db --drop   # 先 drop 再建（危险，仅开发用）
"""
from __future__ import annotations

import argparse
import asyncio
import sys

# 允许 `python scripts/init_db.py` 与 `python -m scripts.init_db` 两种运行方式
sys.path.insert(0, ".")

from app.db.base import engine  # noqa: E402
from app.db.models import Base  # noqa: E402  (import 触发表注册)


async def init(drop_first: bool = False) -> None:
    async with engine.begin() as conn:
        if drop_first:
            print("⚠️  DROP ALL TABLES ...")
            await conn.run_sync(Base.metadata.drop_all)
        print("📐 CREATE TABLES ...")
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("✅ 建表完成")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--drop", action="store_true", help="先 drop 再建")
    args = parser.parse_args()
    asyncio.run(init(drop_first=args.drop))
