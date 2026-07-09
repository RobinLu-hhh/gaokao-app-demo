"""用户认证 API。

- POST /auth/send-code   —— 发送邮箱验证码（登录/注册/找回都走这个）
- POST /auth/register    —— 邮箱+验证码+密码 注册
- POST /auth/login       —— 邮箱+密码 登录
- POST /auth/login-code  —— 邮箱+验证码 登录（不存在时自动注册）
- GET  /auth/me          —— 获取当前登录用户
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.config import settings
from app.db.base import get_session
from app.db.models import User
from app.repositories import user_repo
from app.schemas import (
    ApiResponse,
    AuthResult,
    LoginCodeRequest,
    LoginPasswordRequest,
    RegisterRequest,
    SendCodeRequest,
    UserPublic,
)
from app.services.email_service import EmailError, render_code_email, send_email
from app.services.security import (
    create_access_token,
    generate_code,
    hash_password,
    verify_password,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_result(user: User) -> AuthResult:
    return AuthResult(
        token=create_access_token(user.id, user.email),
        user=UserPublic(id=user.id, email=user.email, nickname=user.nickname),
    )


@router.post("/send-code")
async def send_verification_code(
    req: SendCodeRequest, session: AsyncSession = Depends(get_session)
) -> ApiResponse:
    email = req.email.lower()

    # 频率限制：60s 内不能重发
    last = await user_repo.latest_active_code(session, email, req.purpose)
    if last is not None:
        # last.created_at 是 DB naive datetime（UTC）
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        elapsed = (now - last.created_at).total_seconds()
        if elapsed < settings.code_resend_interval:
            remain = int(settings.code_resend_interval - elapsed)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"请 {remain} 秒后再获取",
            )

    code = generate_code()
    await user_repo.create_code(
        session, email=email, code=code, purpose=req.purpose,
        ttl_seconds=settings.code_ttl_seconds,
    )
    ttl_minutes = max(1, settings.code_ttl_seconds // 60)
    subject, html = render_code_email(code, ttl_minutes)

    try:
        await send_email(email, subject, html)
    except EmailError as e:
        logger.error("邮件发送失败 email=%s: %s", email, e)
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(e)) from e

    return ApiResponse(data={"ttl": settings.code_ttl_seconds})


@router.post("/register")
async def register(
    req: RegisterRequest, session: AsyncSession = Depends(get_session)
) -> ApiResponse:
    email = req.email.lower()

    existing = await user_repo.get_user_by_email(session, email)
    if existing is not None:
        raise HTTPException(status_code=409, detail="该邮箱已注册，请直接登录")

    ok, reason = await user_repo.consume_code(session, email, req.code, "register")
    if not ok:
        raise HTTPException(status_code=400, detail=reason)

    user = await user_repo.create_user(
        session,
        email=email,
        password_hash=hash_password(req.password),
        nickname=req.nickname or email.split("@")[0],
    )
    await user_repo.touch_last_login(session, user.id)
    return ApiResponse(data=_auth_result(user).model_dump(by_alias=True))


@router.post("/login")
async def login_with_password(
    req: LoginPasswordRequest, session: AsyncSession = Depends(get_session)
) -> ApiResponse:
    user = await user_repo.get_user_by_email(session, req.email)
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="邮箱或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")
    await user_repo.touch_last_login(session, user.id)
    return ApiResponse(data=_auth_result(user).model_dump(by_alias=True))


@router.post("/login-code")
async def login_with_code(
    req: LoginCodeRequest, session: AsyncSession = Depends(get_session)
) -> ApiResponse:
    email = req.email.lower()
    ok, reason = await user_repo.consume_code(session, email, req.code, "login")
    if not ok:
        raise HTTPException(status_code=400, detail=reason)

    user = await user_repo.get_user_by_email(session, email)
    if user is None:
        # 首次通过验证码登录，自动注册（密码为空）
        user = await user_repo.create_user(
            session, email=email, password_hash="",
            nickname=email.split("@")[0],
        )
    elif not user.is_active:
        raise HTTPException(status_code=403, detail="账号已停用")

    await user_repo.touch_last_login(session, user.id)
    return ApiResponse(data=_auth_result(user).model_dump(by_alias=True))


@router.get("/me")
async def me(current: User = Depends(get_current_user)) -> ApiResponse:
    return ApiResponse(
        data=UserPublic(id=current.id, email=current.email, nickname=current.nickname).model_dump(by_alias=True)
    )
