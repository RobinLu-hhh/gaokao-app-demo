"""冲稳保推荐 API —— LLM + RAG 生成。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.schemas import ApiResponse, RecommendationRequest
from app.services.llm_service import LLMError, generate_recommendations

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/recommendations", tags=["recommendations"])


@router.post("")
async def create_recommendations(req: RecommendationRequest) -> ApiResponse:
    try:
        items = await generate_recommendations(req)
        return ApiResponse(
            message="ok",
            data=[i.model_dump(by_alias=True) for i in items],
        )
    except LLMError as e:
        logger.error("LLM 调用失败：%s", e)
        raise HTTPException(status_code=502, detail=f"LLM 生成失败: {e}") from e
