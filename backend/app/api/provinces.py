"""省份元数据 API：根据 DATA_SOURCE 切换 mock/mysql。"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import settings
from app.mock_data import PROVINCES
from app.schemas import ApiResponse

router = APIRouter(prefix="/provinces", tags=["provinces"])


@router.get("")
async def list_provinces() -> ApiResponse:
    if settings.data_source == "mysql":
        # 延迟导入，避免 mock 模式下也强制依赖 sqlalchemy/aiomysql
        from app.db.base import SessionLocal
        from app.repositories import province_repo

        async with SessionLocal() as session:
            items = await province_repo.list_all(session)
    else:
        items = PROVINCES

    return ApiResponse(data=[p.model_dump(by_alias=True) for p in items])
