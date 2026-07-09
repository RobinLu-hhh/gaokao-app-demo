"""认证工具：JWT 签发/校验、bcrypt 密码哈希、验证码生成。

无状态设计：所有依赖只需 settings.jwt_secret 一个密钥。
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import settings


# ---------- 密码 ----------
def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(raw: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(raw.encode("utf-8"), hashed.encode("utf-8"))
    except ValueError:
        return False


# ---------- JWT ----------
def create_access_token(user_id: int, email: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=settings.jwt_expire_hours)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    """校验并返回 payload。失败抛 jwt.InvalidTokenError 家族异常。"""
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


# ---------- 验证码 ----------
def generate_code(length: int = 6) -> str:
    return "".join(random.choices("0123456789", k=length))
