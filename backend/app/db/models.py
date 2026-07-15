"""SQLAlchemy ORM 模型。

用户体系（阶段4）：
- users：用户账号
- verification_codes：邮箱验证码
- user_form_profiles：用户上一次填写的表单（登录后回填）
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Index,
    Integer,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


# ---------- 阶段4：用户体系 ----------
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(
        String(128), nullable=False, default="",
        comment="bcrypt hash；空串=只用验证码登录，尚未设密码",
    )
    nickname: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class VerificationCode(Base):
    """邮箱验证码。每个邮箱最多保留最新一条未使用记录。"""

    __tablename__ = "verification_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(8), nullable=False, comment="6 位数字")
    purpose: Mapped[str] = mapped_column(
        String(16), nullable=False, default="login",
        comment="login / register / reset_password",
    )
    used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.current_timestamp()
    )

    __table_args__ = (
        Index("idx_code_email_purpose", "email", "purpose", "used"),
    )


class UserFormProfile(Base):
    """用户上一次填写的表单快照。一个用户一条记录，UPSERT 更新。"""

    __tablename__ = "user_form_profiles"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    province: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    province_code: Mapped[str] = mapped_column(String(4), nullable=False, default="")
    score: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank_confidence: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    rank_source: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    primary_subject: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    # 数组/对象字段全部用 JSON 列（MySQL 5.7+ 原生 JSON 类型）
    secondary_subjects: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    school_types: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    regions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    excluded_regions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    majors: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    excluded_majors: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    weights: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp(),
    )
