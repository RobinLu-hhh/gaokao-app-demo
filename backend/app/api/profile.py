"""用户表单档案 API。

- GET /profile  —— 读回上一次保存的表单
- PUT /profile  —— 保存当前表单（登录后随时提交）
"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.base import get_session
from app.db.models import User
from app.repositories import profile_repo
from app.schemas import ApiResponse, FormProfilePayload

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
async def read_profile(
    current: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ApiResponse:
    row = await profile_repo.get_profile(session, current.id)
    if row is None:
        # 从未保存过，返回空 payload
        return ApiResponse(data=FormProfilePayload().model_dump(by_alias=True))
    payload = profile_repo.profile_to_payload(row)
    return ApiResponse(data=payload.model_dump(by_alias=True))


@router.put("")
async def write_profile(
    payload: FormProfilePayload,
    current: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> ApiResponse:
    await profile_repo.upsert_profile(session, current.id, payload)
    return ApiResponse(message="saved")
