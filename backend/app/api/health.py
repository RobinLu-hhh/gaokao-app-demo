"""健康检查 + 版本信息"""
from __future__ import annotations

from fastapi import APIRouter

from app.config import settings
from app.schemas import ApiResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> ApiResponse:
    return ApiResponse(
        data={
            "status": "ok",
            "app": settings.app_name,
            "version": settings.version,
            "dataSource": settings.data_source,
        }
    )
