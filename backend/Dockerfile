# ---- 阶段 1：安装依赖 ----
FROM python:3.11-slim AS builder

WORKDIR /app

# 先只拷贝 requirements，利用 Docker 层缓存
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- 阶段 2：运行镜像 ----
FROM python:3.11-slim

WORKDIR /app

# 从 builder 拷贝已安装的包
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# 拷贝应用代码
COPY . .

# 确保 start.sh 可执行
RUN chmod +x /app/start.sh

# 创建非 root 用户运行
RUN groupadd -r appuser && useradd -r -g appuser appuser \
    && chown -R appuser:appuser /app
USER appuser

# 显式标记容器环境（start.sh 据此跳过 venv/lsof/reload；/.dockerenv 兜底）
ENV IN_DOCKER=1 \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# 统一入口：./start.sh llm（LLM 模式，内部按容器环境启动 uvicorn，无 --reload）
CMD ["./start.sh", "llm"]
