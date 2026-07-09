"""FastAPI 主入口：装配路由、CORS、启动 uvicorn。

启动命令（在 backend/ 目录下）：
    uvicorn main:app --reload --host 0.0.0.0 --port 8000

或者直接：
    python main.py
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api import auth, health, profile, provinces, rank, recommendations
from app.config import settings
from app.core.logging_config import request_logging_middleware, setup_logging

setup_logging(level="INFO")

app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="高考志愿填报后端服务 —— 阶段1（mock 通路验证）",
)

app.add_middleware(BaseHTTPMiddleware, dispatch=request_logging_middleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"^(file://.*|null)$",  # 兼容 file:// 打开的本地 HTML
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 统一挂载在 /api/v1 前缀下
API_PREFIX = "/api/v1"
app.include_router(health.router, prefix=API_PREFIX)
app.include_router(provinces.router, prefix=API_PREFIX)
app.include_router(rank.router, prefix=API_PREFIX)
app.include_router(recommendations.router, prefix=API_PREFIX)
app.include_router(auth.router, prefix=API_PREFIX)
app.include_router(profile.router, prefix=API_PREFIX)


@app.get("/", include_in_schema=False)
async def root():
    return {
        "message": settings.app_name,
        "version": settings.version,
        "docs": "/docs",
        "endpoints": [
            f"{API_PREFIX}/health",
            f"{API_PREFIX}/provinces",
            f"{API_PREFIX}/rank/lookup",
            f"{API_PREFIX}/recommendations",
            f"{API_PREFIX}/auth/send-code",
            f"{API_PREFIX}/auth/register",
            f"{API_PREFIX}/auth/login",
            f"{API_PREFIX}/auth/login-code",
            f"{API_PREFIX}/auth/me",
            f"{API_PREFIX}/profile",
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
