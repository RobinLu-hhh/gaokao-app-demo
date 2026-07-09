"""全局配置：端口、CORS、数据源开关、数据库连接。"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class Settings:
    app_name: str = "高考志愿填报后端服务"
    version: str = "0.2.0-mysql"
    host: str = "0.0.0.0"
    port: int = 8000

    # 数据源开关：mock（阶段1）/ mysql（阶段2）
    data_source: str = os.getenv("DATA_SOURCE", "mock")

    # ---- MySQL 连接（仅 data_source=mysql 时生效）----
    mysql_host: str = os.getenv("MYSQL_HOST", "127.0.0.1")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "gaokao_app")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "gaokao_app_dev_2026")
    mysql_db: str = os.getenv("MYSQL_DB", "gaokao_zhiyuan")
    mysql_echo: bool = os.getenv("MYSQL_ECHO", "").lower() in ("1", "true", "yes")

    # 允许的前端来源
    cors_origins: list[str] = field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "null",
        ]
    )

    @property
    def mysql_async_url(self) -> str:
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}?charset=utf8mb4"
        )


settings = Settings()
