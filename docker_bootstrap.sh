#!/usr/bin/env bash
# ============================================================
#  高考志愿填报 · Docker 一键部署（LLM + RAG 版）
#
#  用法：
#    ./docker_bootstrap.sh              # 完整流程：build → up → 灌 RAG 库
#    ./docker_bootstrap.sh up           # 只启服务（跳过灌库）
#    ./docker_bootstrap.sh ingest       # 只跑 RAG 灌库
#    ./docker_bootstrap.sh down         # 停止全部服务
#    ./docker_bootstrap.sh logs         # 跟 backend 日志
# ============================================================

set -euo pipefail

cd "$(dirname "$0")"

CYAN='\033[36m'; GREEN='\033[32m'; YELLOW='\033[33m'; RED='\033[31m'; NC='\033[0m'
log()  { printf "${CYAN}▸${NC} %s\n" "$*"; }
ok()   { printf "${GREEN}✓${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠${NC} %s\n" "$*"; }
die()  { printf "${RED}✗${NC} %s\n" "$*" >&2; exit 1; }

# ---------- 前置检查 ----------
command -v docker >/dev/null 2>&1 || die "未找到 docker，请先安装 Docker Desktop"
docker compose version >/dev/null 2>&1 || die "当前 docker 不支持 compose v2，请升级 Docker Desktop"

[ -f ".env" ] || {
    warn ".env 不存在，从 .env.docker 复制模板"
    cp .env.docker .env
    die "请编辑 .env 填入真实的 DEEPSEEK_API_KEY / JWT_SECRET / SMTP_* / MYSQL_ROOT_PASSWORD 后重试"
}

[ -d "backend/models/bge-m3" ] || die "缺少 backend/models/bge-m3（约 4.3 GB），请先下载 BGE-m3 权重"
[ -d "backend/models/bge-reranker-v2-m3" ] || die "缺少 backend/models/bge-reranker-v2-m3（约 2.1 GB），请先下载 Reranker 权重"
[ -d "高考志愿填报数据库" ] || die "缺少「高考志愿填报数据库」目录，无法灌 RAG 库"

ACTION="${1:-all}"

case "$ACTION" in
  up|all)
    log "构建镜像 & 启动服务 ..."
    docker compose up -d --build
    ok "服务已启动"
    ;;
  down)
    log "停止全部服务 ..."
    docker compose down
    ok "已停止"
    exit 0
    ;;
  logs)
    docker compose logs -f backend
    exit 0
    ;;
  ingest)
    ;;
  *)
    die "未知操作：$ACTION（支持：all/up/ingest/down/logs）"
    ;;
esac

# ---------- 等 backend healthy ----------
if [ "$ACTION" != "ingest" ]; then
    log "等待 backend 健康 ..."
    for i in $(seq 1 60); do
        state=$(docker inspect -f '{{.State.Health.Status}}' gaokao-backend 2>/dev/null || echo "starting")
        [ "$state" = "healthy" ] && { ok "backend 健康"; break; }
        sleep 2
        [ "$i" -eq 60 ] && die "backend 60 秒内未 healthy，请查看日志：docker compose logs backend"
    done
fi

# ---------- RAG 灌库（只需一次；重跑不会重复）----------
if [ "$ACTION" = "all" ] || [ "$ACTION" = "ingest" ]; then
    log "开始 RAG 灌库（CPU 推理，首次约 5–15 分钟）..."
    docker compose exec -T backend python scripts/ingest_rag.py \
        --data-dir /app/knowledge_base \
        --qdrant-url http://qdrant:6333 \
        --collection "${QDRANT_COLLECTION:-gaokao_knowledge}"
    ok "RAG 灌库完成"
fi

# ---------- 结束提示 ----------
printf "\n${GREEN}🎉 部署完成${NC}\n"
printf "  • 前端        http://127.0.0.1\n"
printf "  • 后端 API    http://127.0.0.1/api/v1/health\n"
printf "  • Qdrant UI   http://127.0.0.1:6333/dashboard\n"
printf "\n查看日志：${CYAN}./docker_bootstrap.sh logs${NC}\n"
printf "停止服务：${CYAN}./docker_bootstrap.sh down${NC}\n\n"
