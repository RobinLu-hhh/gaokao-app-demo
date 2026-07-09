"""冲稳保推荐仓储层。

阶段3：按用户 rank 动态划 tier。
- tier 由用户 rank 与 admission_record.estimated_rank 范围的相对位置动态计算
- 每档取 N 条并按分差排序，返回 3(reach)+8(match)+6(safety)+3(floor) = 20 条

术语：rank 数字越小 = 名次越靠前 = 分数越高。
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AdmissionRecord
from app.schemas import RecommendationItem

TIER_QUOTA = {"reach": 3, "match": 8, "safety": 6, "floor": 3}


def _classify(user_rank: int, top: int, bottom: int) -> str | None:
    """
    user_rank 相对 [top, bottom] 的位置决定 tier。

    位次约定：数值小 = 名次靠前 = 分数高。所以「学校比用户强」= bottom < user_rank。

    - 超纲：学校门槛远高于用户能力（bottom < user_rank * 0.15），不推荐
    - reach：能冲一冲（0.15 * user_rank ≤ bottom < 0.7 * user_rank）
    - match：分数带落在用户附近（0.7 * user_rank ≤ bottom ≤ 1.5 * user_rank）
    - safety：学校比用户稳（1.5 * user_rank < bottom ≤ 2.5 * user_rank）
    - floor：远远低于用户档（bottom > 2.5 * user_rank）
    """
    if bottom < user_rank * 0.15:
        return None
    if bottom < user_rank * 0.7:
        return "reach"
    if bottom < user_rank * 1.5:
        return "match"
    if bottom < user_rank * 2.5:
        return "safety"
    return "floor"


def _score_distance(user_rank: int, top: int, bottom: int, tier: str) -> float:
    """同 tier 内排序键：越贴近用户档的越靠前。"""
    mid = (top + bottom) / 2
    if tier == "reach":
        return top / max(user_rank, 1)
    if tier == "match":
        return abs(user_rank - mid) / max(user_rank, 1)
    return user_rank / max(bottom, 1)


async def query_for_user(
    session: AsyncSession,
    province_code: str,
    user_rank: int,
    year: int = 2025,
    limit: int = 20,
) -> list[RecommendationItem]:
    stmt = (
        select(AdmissionRecord)
        .where(
            AdmissionRecord.target_province_code == province_code,
            AdmissionRecord.year == year,
        )
    )
    all_rows = (await session.execute(stmt)).scalars().all()

    buckets: dict[str, list[tuple[float, AdmissionRecord]]] = {
        "reach": [], "match": [], "safety": [], "floor": []
    }
    for r in all_rows:
        tier = _classify(user_rank, r.estimated_rank_top, r.estimated_rank_bottom)
        if tier is None:
            continue
        dist = _score_distance(user_rank, r.estimated_rank_top, r.estimated_rank_bottom, tier)
        buckets[tier].append((dist, r))

    picked: list[tuple[str, AdmissionRecord]] = []
    for tier, quota in TIER_QUOTA.items():
        bucket = sorted(buckets[tier], key=lambda x: x[0])
        for _, r in bucket[:quota]:
            picked.append((tier, r))

    if len(picked) < limit:
        leftover: list[tuple[float, str, AdmissionRecord]] = []
        picked_ids = {r.id for _, r in picked}
        for tier, bucket in buckets.items():
            for dist, r in bucket:
                if r.id not in picked_ids:
                    leftover.append((dist, tier, r))
        leftover.sort(key=lambda x: x[0])
        for dist, tier, r in leftover:
            if len(picked) >= limit:
                break
            picked.append((tier, r))

    tier_order = {"reach": 0, "match": 1, "safety": 2, "floor": 3}
    picked.sort(key=lambda tr: tier_order[tr[0]])

    result: list[RecommendationItem] = []
    for i, (tier, r) in enumerate(picked[:limit], start=1):
        result.append(
            RecommendationItem(
                id=r.id,
                rank=i,
                school_name=r.school_name,
                school_level=r.school_level,
                major_name=r.major_name,
                city=r.city,
                province=r.province,
                tier=tier,
                estimated_rank=(r.estimated_rank_top, r.estimated_rank_bottom),
                admission_probability=_probability_for_tier(tier),
                reference_score=r.reference_score,
                confidence=_confidence_for_tier(tier),
                reason=_reason_for(tier, user_rank, r),
                subject_match=r.subject_match,
            )
        )
    return result


def _probability_for_tier(tier: str) -> float:
    return {"reach": 0.25, "match": 0.65, "safety": 0.88, "floor": 0.97}[tier]


def _confidence_for_tier(tier: str) -> str:
    return {"reach": "orange", "match": "green", "safety": "green", "floor": "yellow"}[tier]


def _reason_for(tier: str, user_rank: int, r: AdmissionRecord) -> str:
    if tier == "reach":
        return f"该校该专业往年录取位次 {r.estimated_rank_top}-{r.estimated_rank_bottom}，你的位次 {user_rank} 略低，属冲刺档"
    if tier == "match":
        return f"该校该专业往年录取位次 {r.estimated_rank_top}-{r.estimated_rank_bottom}，你的位次 {user_rank} 处于合理稳录区间"
    if tier == "safety":
        return f"该校该专业往年录取位次 {r.estimated_rank_top}-{r.estimated_rank_bottom}，你的位次 {user_rank} 明显更靠前，保底稳妥"
    return f"该校该专业往年录取位次 {r.estimated_rank_top}-{r.estimated_rank_bottom}，你的位次 {user_rank} 远高于该校门槛，作为兜底"
