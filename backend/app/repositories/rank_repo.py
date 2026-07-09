"""位次查询仓储层：一分一段表 → 位次（精确命中或线性插值）。"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RankLookup
from app.schemas import RankLookupResult


async def lookup(
    session: AsyncSession,
    province_code: str,
    primary_subject: str,
    score: int,
    year: int = 2025,
) -> RankLookupResult:
    primary_subject = primary_subject or "物理"

    # 拉出该省该科目该年所有一分一段（按分数升序）
    stmt = (
        select(RankLookup.score, RankLookup.cumulative_rank)
        .where(
            RankLookup.province_code == province_code,
            RankLookup.year == year,
            RankLookup.primary_subject == primary_subject,
        )
        .order_by(RankLookup.score.asc())
    )
    rows = (await session.execute(stmt)).all()

    if not rows:
        # 未采集：回退到规模估算
        est = max(1, (750 - score) * 500)
        return RankLookupResult(
            rank=est,
            confidence="red",
            error_margin="±30%",
            source="manual",
        )

    scores = [r[0] for r in rows]
    ranks = [r[1] for r in rows]

    # 边界外推
    if score >= scores[-1]:
        return RankLookupResult(
            rank=ranks[-1], confidence="orange",
            error_margin="±15%", source="extrapolated",
        )
    if score <= scores[0]:
        return RankLookupResult(
            rank=ranks[0], confidence="orange",
            error_margin="±20%", source="extrapolated",
        )

    # 二分定位（bisect_left）
    lo, hi = 0, len(scores) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if scores[mid] < score:
            lo = mid + 1
        else:
            hi = mid
    idx = lo

    if scores[idx] == score:
        return RankLookupResult(
            rank=ranks[idx], confidence="green",
            error_margin="±0.5%", source="exact",
        )

    # 线性插值
    s_lo, s_hi = scores[idx - 1], scores[idx]
    r_lo, r_hi = ranks[idx - 1], ranks[idx]
    ratio = (score - s_lo) / (s_hi - s_lo)
    interpolated = int(r_lo + (r_hi - r_lo) * ratio)
    return RankLookupResult(
        rank=interpolated, confidence="yellow",
        error_margin="±3%", source="interpolated",
    )
