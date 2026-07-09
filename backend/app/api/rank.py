"""分数查位次 API：根据 DATA_SOURCE 切换 mock/mysql。"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.mock_data import lookup_rank
from app.schemas import ApiResponse, RankLookupRequest

router = APIRouter(prefix="/rank", tags=["rank"])


@router.post("/lookup")
async def rank_lookup(req: RankLookupRequest) -> ApiResponse:
    if settings.data_source == "mysql":
        from app.db.base import SessionLocal
        from app.repositories import rank_repo

        async with SessionLocal() as session:
            result = await rank_repo.lookup(
                session,
                province_code=req.province_code,
                primary_subject=req.primary_subject,
                score=req.score,
                year=req.year,
            )
    else:
        result = lookup_rank(req.province_code, req.primary_subject, req.score)

    return ApiResponse(data=result.model_dump(by_alias=True))
