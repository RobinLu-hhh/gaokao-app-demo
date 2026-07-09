"""SQLAlchemy 2.0 async 引擎 + Session 工厂。"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


engine = create_async_engine(
    settings.mysql_async_url,
    echo=settings.mysql_echo,
    # 注：不开 pool_pre_ping —— SQLAlchemy 2.0.36 + aiomysql 0.2.0 存在
    # `ping() missing arg 'reconnect'` 兼容 bug；改用 pool_recycle 主动回收。
    pool_recycle=1800,         # 30 分钟回收连接，避开 MySQL 8h wait_timeout
    pool_size=10,
    max_overflow=20,
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_session() -> AsyncSession:
    """FastAPI 依赖注入用。"""
    async with SessionLocal() as session:
        yield session
