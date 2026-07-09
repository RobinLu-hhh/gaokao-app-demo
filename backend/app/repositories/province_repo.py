"""省份仓储层：从 MySQL 读取省份元数据。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Province
from app.schemas import ProvinceMeta


async def list_all(session: AsyncSession) -> list[ProvinceMeta]:
    stmt = select(Province).order_by(
        Province.hot.desc(), Province.code.asc()
    )
    rows = (await session.execute(stmt)).scalars().all()
    return [
        ProvinceMeta(
            code=r.code,
            name=r.name,
            subject_mode=r.subject_mode,
            admission_mode=r.admission_mode,
            batch_count=r.batch_count,
            hot=r.hot or None,   # False 时前端习惯拿 undefined
        )
        for r in rows
    ]
