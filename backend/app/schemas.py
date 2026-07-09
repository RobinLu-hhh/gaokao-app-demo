"""Pydantic 数据模型 —— 严格对齐 frontend/src/types/index.ts

前后端字段以 camelCase 传输（前端 TS 习惯），后端内部保持 snake_case。
使用 ConfigDict(populate_by_name=True) + alias 实现自动映射。
"""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- 通用枚举 ----------
SubjectMode = Literal[
    "traditional_arts",
    "traditional_science",
    "new_3plus3",
    "new_3plus1plus2",
]
AdmissionMode = Literal[
    "professional_parallel",
    "major_group_parallel",
    "school_parallel",
]
PrimarySubject = Literal["物理", "历史", ""]
SecondarySubject = Literal["化学", "生物", "政治", "地理"]
ConfidenceLevel = Literal["green", "yellow", "orange", "red"]
TierKey = Literal["reach", "match", "safety", "floor"]
SchoolLevel = Literal["985", "211", "双一流", "公办", "民办"]
RankSource = Literal["exact", "interpolated", "extrapolated", "manual"]


class CamelModel(BaseModel):
    """默认允许 camelCase 序列化 / 反序列化。"""

    model_config = ConfigDict(
        populate_by_name=True,
        alias_generator=lambda s: "".join(
            [s.split("_")[0]] + [p.title() for p in s.split("_")[1:]]
        ),
    )


# ---------- 省份元数据 ----------
class ProvinceMeta(CamelModel):
    code: str
    name: str
    subject_mode: SubjectMode
    admission_mode: AdmissionMode
    batch_count: int
    hot: Optional[bool] = None


# ---------- 分数查位次 ----------
class RankLookupRequest(CamelModel):
    province_code: str
    year: int = 2025
    primary_subject: PrimarySubject = ""
    score: int = Field(ge=0, le=750)


class RankLookupResult(CamelModel):
    rank: int
    same_score_count: Optional[int] = None
    confidence: ConfidenceLevel
    error_margin: str
    source: RankSource


# ---------- 冲稳保推荐 ----------
class Weights(CamelModel):
    prestige: float = Field(ge=0, le=1)
    location: float = Field(ge=0, le=1)
    career: float = Field(ge=0, le=1)


class RegionSelection(CamelModel):
    label: str
    type: Literal["province", "city"]


class RecommendationRequest(CamelModel):
    province: str
    province_code: str
    score: int = Field(ge=0, le=750)
    rank: int = Field(ge=1)
    primary_subject: PrimarySubject
    secondary_subjects: list[SecondarySubject] = Field(default_factory=list)
    school_types: list[str] = Field(default_factory=list)
    regions: list[RegionSelection] = Field(default_factory=list)
    excluded_regions: list[str] = Field(default_factory=list)
    majors: list[str] = Field(default_factory=list)
    excluded_majors: list[str] = Field(default_factory=list)
    weights: Weights


class RecommendationItem(CamelModel):
    id: str
    rank: int
    school_name: str
    school_level: SchoolLevel
    major_name: str
    city: str
    province: str
    tier: TierKey
    estimated_rank: tuple[int, int]
    admission_probability: float = Field(ge=0, le=100)
    reference_score: int
    confidence: ConfidenceLevel
    reason: str
    subject_match: bool


# ---------- 通用响应包装 ----------
class ApiResponse(CamelModel):
    code: int = 0  # 0 = 成功；非 0 = 错误码
    message: str = "ok"
    data: object | None = None


# ---------- 阶段4：用户体系 ----------
CodePurpose = Literal["login", "register", "reset_password"]


class SendCodeRequest(CamelModel):
    email: EmailStr
    purpose: CodePurpose = "login"


class RegisterRequest(CamelModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=8)
    password: str = Field(min_length=6, max_length=64)
    nickname: str = ""


class LoginPasswordRequest(CamelModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=64)


class LoginCodeRequest(CamelModel):
    email: EmailStr
    code: str = Field(min_length=4, max_length=8)


class UserPublic(CamelModel):
    id: int
    email: str
    nickname: str = ""


class AuthResult(CamelModel):
    """登录/注册后返回给前端的载荷。"""

    token: str
    user: UserPublic


class FormProfilePayload(CamelModel):
    """与前端 FormState 对齐，除去 currentStep/lastSavedAt。"""

    province: str = ""
    province_code: str = ""
    score: Optional[int] = None
    rank: Optional[int] = None
    rank_confidence: str = ""
    rank_source: str = ""
    primary_subject: str = ""
    secondary_subjects: list[str] = Field(default_factory=list)
    school_types: list[str] = Field(default_factory=list)
    regions: list[dict] = Field(default_factory=list)
    excluded_regions: list[str] = Field(default_factory=list)
    majors: list[str] = Field(default_factory=list)
    excluded_majors: list[str] = Field(default_factory=list)
    weights: dict = Field(default_factory=dict)
