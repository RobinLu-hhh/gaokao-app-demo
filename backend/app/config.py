"""全局配置：端口、CORS、数据源开关、数据库连接。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:
    from dotenv import load_dotenv

    _ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
    if _ENV_PATH.exists():
        load_dotenv(_ENV_PATH)
except ImportError:
    pass


def _parse_cors_origins() -> list[str]:
    """从环境变量解析 CORS 白名单，支持逗号分隔的多个域名。

    Docker 环境下通过 docker-compose 的 CORS_ORIGINS 变量注入；
    未设置时回退到本地开发默认值。
    """
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if raw:
        return [origin.strip() for origin in raw.split(",") if origin.strip()]
    return [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "null",
    ]


@dataclass
class Settings:
    app_name: str = "高考志愿填报后端服务"
    version: str = "0.3.0-llm"
    host: str = "0.0.0.0"
    port: int = 8000

    # 数据源开关：mock（阶段1）/ mysql（阶段2）/ llm（阶段3）
    data_source: str = os.getenv("DATA_SOURCE", "mock")

    # ---- MySQL 连接（仅 data_source=mysql 时生效）----
    mysql_host: str = os.getenv("MYSQL_HOST", "127.0.0.1")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "gaokao_app")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "gaokao_app_dev_2026")
    mysql_db: str = os.getenv("MYSQL_DB", "gaokao_zhiyuan")
    mysql_echo: bool = os.getenv("MYSQL_ECHO", "").lower() in ("1", "true", "yes")

    # ---- DeepSeek LLM（仅 data_source=llm 时生效）----
    deepseek_api_key: str = os.getenv("DEEPSEEK_API_KEY", "")
    deepseek_base_url: str = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")
    deepseek_model: str = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
    deepseek_timeout: float = float(os.getenv("DEEPSEEK_TIMEOUT", "60"))
    llm_fallback_to_mock: bool = os.getenv("LLM_FALLBACK_TO_MOCK", "true").lower() in ("1", "true", "yes")

    # ---- JWT ----
    jwt_secret: str = os.getenv("JWT_SECRET", "change-me-in-production-please")
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expire_hours: int = int(os.getenv("JWT_EXPIRE_HOURS", "168"))  # 默认 7 天

    # ---- SMTP 邮件（QQ 邮箱：smtp.qq.com:465 SSL）----
    smtp_host: str = os.getenv("SMTP_HOST", "smtp.qq.com")
    smtp_port: int = int(os.getenv("SMTP_PORT", "465"))
    smtp_user: str = os.getenv("SMTP_USER", "")           # 你的完整 QQ 邮箱
    smtp_password: str = os.getenv("SMTP_PASSWORD", "")   # QQ 邮箱授权码（不是 QQ 密码）
    smtp_sender_name: str = os.getenv("SMTP_SENDER_NAME", "高考志愿填报助手")
    smtp_ssl: bool = os.getenv("SMTP_SSL", "true").lower() in ("1", "true", "yes")

    # 验证码策略
    code_ttl_seconds: int = int(os.getenv("CODE_TTL_SECONDS", "600"))   # 10 分钟有效
    code_resend_interval: int = int(os.getenv("CODE_RESEND_INTERVAL", "60"))  # 60s 内不能重发

    # 允许的前端来源
    # 生产环境可通过 CORS_ORIGINS 环境变量覆盖（逗号分隔）
    # 例：CORS_ORIGINS="https://gaokao.example.com,https://www.example.com"
    cors_origins: list[str] = field(
        default_factory=lambda: _parse_cors_origins()
    )

    @property
    def mysql_async_url(self) -> str:
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )


settings = Settings()
