"""用户表 + 验证码表的仓储层。"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import desc, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import User, VerificationCode


# ---------- User ----------
async def get_user_by_email(session: AsyncSession, email: str) -> User | None:
    stmt = select(User).where(User.email == email.lower())
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_user_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def create_user(
    session: AsyncSession,
    email: str,
    password_hash: str,
    nickname: str = "",
) -> User:
    user = User(
        email=email.lower(),
        password_hash=password_hash,
        nickname=nickname or email.split("@")[0],
    )
    session.add(user)
    await session.flush()
    await session.commit()
    await session.refresh(user)
    return user


async def touch_last_login(session: AsyncSession, user_id: int) -> None:
    await session.execute(
        update(User).where(User.id == user_id).values(last_login_at=datetime.now(timezone.utc))
    )
    await session.commit()


# ---------- Verification Code ----------
def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _naive_utc(dt: datetime) -> datetime:
    """MySQL DATETIME 不带时区，比较前统一去 tz。"""
    return dt.replace(tzinfo=None) if dt.tzinfo else dt


async def latest_active_code(
    session: AsyncSession, email: str, purpose: str
) -> VerificationCode | None:
    stmt = (
        select(VerificationCode)
        .where(
            VerificationCode.email == email.lower(),
            VerificationCode.purpose == purpose,
            VerificationCode.used == False,  # noqa: E712
        )
        .order_by(desc(VerificationCode.created_at))
        .limit(1)
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def create_code(
    session: AsyncSession, email: str, code: str, purpose: str, ttl_seconds: int
) -> VerificationCode:
    expires_at = _naive_utc(_now_utc() + timedelta(seconds=ttl_seconds))
    record = VerificationCode(
        email=email.lower(),
        code=code,
        purpose=purpose,
        expires_at=expires_at,
        used=False,
    )
    session.add(record)
    await session.commit()
    await session.refresh(record)
    return record


async def consume_code(
    session: AsyncSession, email: str, code: str, purpose: str
) -> tuple[bool, str]:
    """校验验证码：正确且未过期时标记为已用。返回 (ok, reason)。"""
    stmt = (
        select(VerificationCode)
        .where(
            VerificationCode.email == email.lower(),
            VerificationCode.purpose == purpose,
            VerificationCode.used == False,  # noqa: E712
        )
        .order_by(desc(VerificationCode.created_at))
        .limit(1)
    )
    record = (await session.execute(stmt)).scalar_one_or_none()
    if not record:
        return False, "验证码不存在，请先获取"
    now = _naive_utc(_now_utc())
    if record.expires_at < now:
        return False, "验证码已过期，请重新获取"
    if record.code != code:
        return False, "验证码错误"

    record.used = True
    await session.commit()
    return True, "ok"
