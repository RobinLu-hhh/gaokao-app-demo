"""冲稳保推荐仓储层。

阶段2 简化实现：
- 直接按 target_province_code + year 取全部预标注的 admission_records
- tier 已在 seed 时预标注（reach / match / safety）
- 应用层把 estimated_rank 展平为前端要的 [top, bottom] 元组

阶段3 演进方向：改为按用户 rank 动态计算 tier，并接入概率模型。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AdmissionRecord
from app.schemas import RecommendationItem


async def query_for_user(
    session: AsyncSession,
    province_code: str,
    year: int = 2025,
    limit: int = 20,
) -> list[RecommendationItem]:
    stmt = (
        select(AdmissionRecord)
        .where(
            AdmissionRecord.target_province_code == province_code,
            AdmissionRecord.year == year,
        )
        .order_by(AdmissionRecord.display_order.asc())
        .limit(limit)
    )
    rows = (await session.execute(stmt)).scalars().all()

    return [
        RecommendationItem(
            id=r.id,
            rank=r.display_order,
            school_name=r.school_name,
            school_level=r.school_level,
            major_name=r.major_name,
            city=r.city,
            province=r.province,
            tier=r.tier,
            estimated_rank=(r.estimated_rank_top, r.estimated_rank_bottom),
            admission_probability=r.admission_probability,
            reference_score=r.reference_score,
            confidence=r.confidence,
            reason=r.reason,
            subject_match=r.subject_match,
        )
        for r in rows
    ]
