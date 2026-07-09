#!/usr/bin/env bash
# ============================================================
# 高考志愿填报 · 一键部署脚本
# 用法：bash deploy.sh [production|staging]
# ============================================================
set -euo pipefail

MODE="${1:-production}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

echo "============================================"
echo "  高考志愿填报 · Docker 部署 ($MODE)"
echo "============================================"

# ---- 1. 检查前置条件 ----
if ! command -v docker &>/dev/null; then
  echo "❌ 未安装 Docker，请先安装：https://docs.docker.com/engine/install/"
  exit 1
fi

if ! docker compose version &>/dev/null; then
  echo "❌ 需要 Docker Compose V2 (docker compose)，请升级 Docker"
  exit 1
fi

# ---- 2. 检查 .env 文件 ----
if [ ! -f .env ]; then
  echo "❌ 缺少 .env 文件"
  echo "   请从 .env.docker 复制并填入真实密钥："
  echo "   cp .env.docker .env && vim .env"
  exit 1
fi

# 检查必须的密钥是否已填写
source .env 2>/dev/null || true
MISSING=()
[ -z "${DEEPSEEK_API_KEY:-}" ] || [ "$DEEPSEEK_API_KEY" = "sk-你的deepseek-key" ] && MISSING+=("DEEPSEEK_API_KEY")
[ -z "${JWT_SECRET:-}" ] || [ "$JWT_SECRET" = "请换成随机64位字符串" ] && MISSING+=("JWT_SECRET")
[ -z "${MYSQL_ROOT_PASSWORD:-}" ] || [ "$MYSQL_ROOT_PASSWORD" = "请换成你的 MySQL root 密码" ] && MISSING+=("MYSQL_ROOT_PASSWORD")

if [ ${#MISSING[@]} -gt 0 ]; then
  echo "❌ 以下环境变量未正确设置：${MISSING[*]}"
  echo "   请编辑 .env 文件填入真实值后重试"
  exit 1
fi

# ---- 3. 构建 & 启动 ----
echo ""
echo "📦 构建镜像..."
docker compose build --no-cache

echo ""
echo "🚀 启动服务..."
docker compose up -d

# ---- 4. 等待健康检查 ----
echo ""
echo "⏳ 等待服务就绪..."
for i in $(seq 1 30); do
  if docker compose ps | grep -q "healthy"; then
    echo "✅ 所有服务已就绪！"
    break
  fi
  sleep 2
done

# ---- 5. 显示状态 ----
echo ""
echo "============================================"
echo "  部署完成！服务状态："
echo "============================================"
docker compose ps

echo ""
echo "📋 访问地址："
echo "  前端页面：http://$(hostname -I 2>/dev/null | awk '{print $1}' || echo '服务器IP')"
echo "  后端文档：http://$(hostname -I 2>/dev/null | awk '{print $1}' || echo '服务器IP')/api/v1/health"
echo ""
echo "📊 常用命令："
echo "  查看日志：docker compose logs -f"
echo "  重启服务：docker compose restart"
echo "  停止服务：docker compose down"
echo "  停止并清除数据：docker compose down -v"
