"""冲稳保推荐 API：根据 DATA_SOURCE 切换 mock/mysql/llm。

llm 分支流程：
  前端表单 ─POST──▶ 本路由 ─▶ services.llm_service.generate_recommendations
                                    │
                                    ├─ 成功：返回大模型生成的 20 条
                                    └─ 失败 + LLM_FALLBACK_TO_MOCK=true：
                                        降级到 mock_data.build_recommendations
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.config import settings
from app.mock_data import build_recommendations
from app.schemas import ApiResponse, RecommendationRequest
from app.services.llm_service import LLMError, generate_recommendations

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("")
async def create_recommendations(req: RecommendationRequest) -> ApiResponse:
    if settings.data_source == "llm":
        try:
            items = await generate_recommendations(req)
            return ApiResponse(
                message="ok (llm)",
                data=[i.model_dump(by_alias=True) for i in items],
            )
        except LLMError as e:
            logger.warning("LLM 调用失败：%s", e)
            if not settings.llm_fallback_to_mock:
                raise HTTPException(status_code=502, detail=f"LLM 生成失败: {e}") from e
            items = build_recommendations(
                province=req.province, score=req.score, rank=req.rank
            )
            return ApiResponse(
                code=0,
                message=f"ok (fallback mock, llm error: {e})",
                data=[i.model_dump(by_alias=True) for i in items],
            )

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
