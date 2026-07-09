"""Loguru 日志配置。

设计目标：
- 控制台实时彩色输出（开发时肉眼看得清）
- 按天 + 按大小滚动写文件，保留 30 天历史，7 天后 zip 压缩归档
- 拦截 uvicorn / SQLAlchemy / httpx 等标准 logging 输出，全部走 loguru
- 请求耗时中间件：每个 API 请求打一行 access log

日志文件位置：backend/logs/{app,error,access}.log
"""
from __future__ import annotations

import logging
import sys
import time
from pathlib import Path
from typing import Callable

from loguru import logger


LOG_DIR = Path(__file__).resolve().parent.parent.parent / "logs"
LOG_DIR.mkdir(exist_ok=True)


class InterceptHandler(logging.Handler):
    """把标准 logging（uvicorn/sqlalchemy/httpx）转发给 loguru。"""

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        # 定位到真正的调用方，跳过 logging 内部帧
        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


CONSOLE_FORMAT = (
    "<green>{time:HH:mm:ss.SSS}</green> "
    "<level>{level: <7}</level> "
    "<cyan>{name}:{function}:{line}</cyan> "
    "- <level>{message}</level>"
)

FILE_FORMAT = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
    "{level: <7} | "
    "{name}:{function}:{line} | "
    "{message}"
)


def setup_logging(level: str = "INFO") -> None:
    """在应用启动时调一次即可。幂等——重复调用不会重叠 handler。"""
    logger.remove()

    # 1) 控制台：彩色，INFO 起
    logger.add(
        sys.stdout,
        level=level,
        format=CONSOLE_FORMAT,
        colorize=True,
        backtrace=True,
        diagnose=True,
        enqueue=True,   # 异步写，避免阻塞事件循环
    )

    # 2) 全量文件：所有 DEBUG+ 都进这个文件
    logger.add(
        LOG_DIR / "app.log",
        level="DEBUG",
        format=FILE_FORMAT,
        rotation="00:00",     # 每天午夜切一个新文件
        retention="30 days",  # 保留 30 天
        compression="zip",    # 7 天后自动 zip
        encoding="utf-8",
        enqueue=True,
    )

    # 3) 错误专属文件：只收 ERROR/CRITICAL，方便快速定位
    logger.add(
        LOG_DIR / "error.log",
        level="ERROR",
        format=FILE_FORMAT,
        rotation="10 MB",
        retention="90 days",
        compression="zip",
        encoding="utf-8",
        backtrace=True,
        diagnose=True,
        enqueue=True,
    )

    # 4) 访问日志：由 request_logging_middleware 打点
    logger.add(
        LOG_DIR / "access.log",
        level="INFO",
        format=FILE_FORMAT,
        rotation="00:00",
        retention="14 days",
        compression="zip",
        encoding="utf-8",
        filter=lambda r: r["extra"].get("access") is True,
        enqueue=True,
    )

    # 5) 拦截标准 logging：uvicorn / sqlalchemy / httpx / fastapi
    logging.basicConfig(handlers=[InterceptHandler()], level=0, force=True)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi",
                 "sqlalchemy.engine", "httpx", "httpcore"):
        logging.getLogger(name).handlers = [InterceptHandler()]
        logging.getLogger(name).propagate = False

    logger.info("📝 日志系统就绪：控制台=INFO 文件={} (app.log/error.log/access.log)", LOG_DIR)


async def request_logging_middleware(request, call_next: Callable):
    """FastAPI middleware：记录每个请求的路径 / 状态码 / 耗时。"""
    start = time.perf_counter()
    method = request.method
    path = request.url.path
    client = request.client.host if request.client else "-"
    try:
        response = await call_next(request)
    except Exception as e:
        elapsed = (time.perf_counter() - start) * 1000
        logger.bind(access=True).error(
            "{client} {method} {path} → EXCEPTION {elapsed:.1f}ms: {err}",
            client=client, method=method, path=path, elapsed=elapsed, err=e,
        )
        raise

    elapsed = (time.perf_counter() - start) * 1000
    status = response.status_code
    level = "WARNING" if status >= 400 else "INFO"
    logger.bind(access=True).log(
        level,
        "{client} {method} {path} → {status} {elapsed:.1f}ms",
        client=client, method=method, path=path, status=status, elapsed=elapsed,
    )
    return response
