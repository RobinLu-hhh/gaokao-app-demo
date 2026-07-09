"""冲稳保推荐 API：根据 DATA_SOURCE 切换 mock/mysql。"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.mock_data import build_recommendations
from app.schemas import ApiResponse, RecommendationRequest

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("")
async def create_recommendations(req: RecommendationRequest) -> ApiResponse:
    if settings.data_source == "mysql":
        from app.db.base import SessionLocal
        from app.repositories import recommendation_repo

        async with SessionLocal() as session:
            items = await recommendation_repo.query_for_user(
                session, province_code=req.province_code, user_rank=req.rank
            )
    else:
        items = build_recommendations(
            province=req.province, score=req.score, rank=req.rank
        )

    return ApiResponse(data=[i.model_dump(by_alias=True) for i in items])
