"""只建用户体系相关的三张表（不影响业务表）。

用法（在 backend/ 目录下）：
    python -m scripts.init_user_tables
"""
from __future__ import annotations

import asyncio
import sys

sys.path.insert(0, ".")

from app.db.base import engine  # noqa: E402
from app.db.models import Base, User, UserFormProfile, VerificationCode  # noqa: E402


async def init() -> None:
    tables = [
        User.__table__,
        VerificationCode.__table__,
        UserFormProfile.__table__,
    ]
    async with engine.begin() as conn:
        print("📐 CREATE USER TABLES ...")
        await conn.run_sync(Base.metadata.create_all, tables=tables)
    await engine.dispose()
    print("✅ 用户体系表建好了")
    for t in tables:
        print(f"   - {t.name}")


if __name__ == "__main__":
    asyncio.run(init())
