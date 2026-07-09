"""用户表单快照仓储层。一人一条，upsert 更新。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import UserFormProfile
from app.schemas import FormProfilePayload


async def get_profile(session: AsyncSession, user_id: int) -> UserFormProfile | None:
    return await session.get(UserFormProfile, user_id)


async def upsert_profile(
    session: AsyncSession, user_id: int, payload: FormProfilePayload
) -> UserFormProfile:
    existing = await session.get(UserFormProfile, user_id)
    data = payload.model_dump()
    if existing is None:
        row = UserFormProfile(user_id=user_id, **data)
        session.add(row)
    else:
        for k, v in data.items():
            setattr(existing, k, v)
        row = existing
    await session.commit()
    await session.refresh(row)
    return row


def profile_to_payload(row: UserFormProfile) -> FormProfilePayload:
    return FormProfilePayload(
        province=row.province,
        province_code=row.province_code,
        score=row.score,
        rank=row.rank,
        rank_confidence=row.rank_confidence,
        rank_source=row.rank_source,
        primary_subject=row.primary_subject,
        secondary_subjects=row.secondary_subjects or [],
        school_types=row.school_types or [],
        regions=row.regions or [],
        excluded_regions=row.excluded_regions or [],
        majors=row.majors or [],
        excluded_majors=row.excluded_majors or [],
        weights=row.weights or {},
    )
