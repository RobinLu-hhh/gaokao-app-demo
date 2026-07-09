"""SQLAlchemy ORM 模型。

四张表的最小可用设计：
- provinces：省份元数据
- rank_lookup：一分一段表（省 + 年 + 科目 + 分数 → 累计位次）
- majors：专业主档（60+ 热门专业，前端筛选/展示用）
- admission_records：院校专业录取记录（阶段2 用于冲稳保推荐）

阶段4 用户体系新增：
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
    Float,
    Index,
    Integer,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Province(Base):
    __tablename__ = "provinces"

    code: Mapped[str] = mapped_column(String(4), primary_key=True, comment="省份行政编码")
    name: Mapped[str] = mapped_column(String(32), nullable=False)
    subject_mode: Mapped[str] = mapped_column(String(32), nullable=False, comment="选科模式")
    admission_mode: Mapped[str] = mapped_column(String(32), nullable=False, comment="投档模式")
    batch_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    hot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)


class Major(Base):
    """专业主档 —— 60+ 热门专业，8 大学科门类。playground 用固定短码。"""

    __tablename__ = "majors"

    code: Mapped[str] = mapped_column(String(32), primary_key=True, comment="cs/med/law/econ …")
    name: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    category: Mapped[str] = mapped_column(
        String(16), nullable=False, index=True,
        comment="工/理/医/文/经/管/法/教/农/艺",
    )
    first_level_discipline: Mapped[str] = mapped_column(
        String(64), nullable=False, comment='"计算机类" / "临床医学类" / "工商管理类"'
    )
    hot_score: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=50, comment="热度 0-100，前端 sort 用"
    )
    default_subject_requirement: Mapped[str] = mapped_column(
        String(32), nullable=False, default="不限",
        comment='"物+化" / "物" / "不限"（默认，学校层可 override）',
    )
    score_offset: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0,
        comment="相对学校基准分的偏移（计算机 +25、临床 +18、农林 -15）",
    )


class RankLookup(Base):
    """一分一段表。查询逻辑在 repository 层，用二分 + 线性插值。"""

    __tablename__ = "rank_lookup"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    province_code: Mapped[str] = mapped_column(String(4), nullable=False)
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    primary_subject: Mapped[str] = mapped_column(String(8), nullable=False, comment="物理/历史")
    score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    cumulative_rank: Mapped[int] = mapped_column(Integer, nullable=False, comment="累计位次")

    __table_args__ = (
        UniqueConstraint(
            "province_code", "year", "primary_subject", "score", name="uk_rank_score"
        ),
        Index("idx_rank_lookup", "province_code", "year", "primary_subject"),
    )


class AdmissionRecord(Base):
    """某院校某专业面向某省考生某年的录取记录。

    tier 由业务方预标注（阶段2 简化），阶段3 可改为运行时按用户位次算。
    位次约定：数值小=名次靠前=分数高。
        - estimated_rank_top    = 录取最好学生的位次（数值最小）
        - estimated_rank_bottom = 录取最差学生的位次（数值最大）
    """

    __tablename__ = "admission_records"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, comment="业务 id 如 sjtu-cs-44-2025")
    target_province_code: Mapped[str] = mapped_column(
        String(4), nullable=False, comment="面向哪个省份的考生"
    )
    year: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=2025)

    school_name: Mapped[str] = mapped_column(String(64), nullable=False)
    school_level: Mapped[str] = mapped_column(String(16), nullable=False, comment="985/211/双一流/公办/民办")
    major_name: Mapped[str] = mapped_column(String(64), nullable=False)
    city: Mapped[str] = mapped_column(String(32), nullable=False)
    province: Mapped[str] = mapped_column(String(32), nullable=False, comment="院校所在省")

    tier: Mapped[str] = mapped_column(String(16), nullable=False, comment="reach/match/safety/floor")
    estimated_rank_top: Mapped[int] = mapped_column(Integer, nullable=False)
    estimated_rank_bottom: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_score: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    admission_probability: Mapped[float] = mapped_column(Float, nullable=False)
    confidence: Mapped[str] = mapped_column(String(8), nullable=False, comment="green/yellow/orange/red")
    reason: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    subject_match: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    display_order: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)

    __table_args__ = (
        Index("idx_admission_query", "target_province_code", "year", "tier"),
    )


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
