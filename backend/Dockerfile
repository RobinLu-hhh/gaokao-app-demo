# ============================================================
# 高考志愿填报 · 后端镜像（LLM + RAG 版）
# ============================================================
# 说明：
#   - RAG 依赖 torch / transformers / FlagEmbedding，镜像里只装 CPU 轮子；
#     BGE-m3 / BGE-reranker 模型文件不打进镜像（合计 6.4G），
#     由 docker-compose 用 volume 挂进容器 /app/models。
#   - 知识库 markdown 也不打进镜像，同样 volume 挂载，供 ingest_rag.py 灌库。
#   - build 出来的镜像约 4~5 GB（主要是 torch+transformers CPU 轮子）。
# ============================================================

# ---- 阶段 1：安装依赖 ----
FROM python:3.11-slim AS builder

WORKDIR /app

# torch 需要的系统库 + 编译依赖（部分二进制轮子 sanity check）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# 先只拷贝 requirements，利用 Docker 层缓存
COPY requirements.txt .

# 显式指向 CPU-only 的 torch，避免拉 2GB+ CUDA 轮子
RUN pip install --no-cache-dir \
        --index-url https://download.pytorch.org/whl/cpu \
        --extra-index-url https://pypi.org/simple \
        -r requirements.txt

# ---- 阶段 2：运行镜像 ----
FROM python:3.11-slim

WORKDIR /app

# 运行时系统依赖：libgomp 是 torch 的 OpenMP 依赖；curl 供 healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 从 builder 拷贝已安装的包
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# 拷贝应用代码（.dockerignore 已排除 models/ 与本地 venv 等）
COPY . .

# 确保 start.sh 可执行
RUN chmod +x /app/start.sh

# 创建非 root 用户运行；同时确保 /app/models 与 /app/logs 目录可写
RUN groupadd -r appuser && useradd -r -g appuser appuser \
    && mkdir -p /app/models /app/logs \
    && chown -R appuser:appuser /app
USER appuser

# 显式标记容器环境（start.sh 据此跳过 venv/lsof/reload；/.dockerenv 兜底）
# HF_HOME/TRANSFORMERS_CACHE 落到应用目录，避免非 root 用户写 /root
ENV IN_DOCKER=1 \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    TRANSFORMERS_CACHE=/app/.cache/huggingface \
    TOKENIZERS_PARALLELISM=false

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=6 \
    CMD curl -fsS http://127.0.0.1:8000/api/v1/health || exit 1

# 统一入口：./start.sh llm（LLM 模式，内部按容器环境启动 uvicorn，无 --reload）
CMD ["./start.sh", "llm"]
