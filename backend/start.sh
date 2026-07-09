#!/usr/bin/env bash
# ============================================================
#  高考志愿填报 · 后端一键启动脚本
#
#  用法:
#    ./start.sh              # 默认 mysql 模式
#    ./start.sh mock         # 使用写死 mock 数据
#    ./start.sh mysql        # 从 MySQL 读取（阶段2 已初始化后可用）
#    ./start.sh llm          # 走 DeepSeek 大模型生成（需 .env 配 DEEPSEEK_API_KEY）
#    ./start.sh -h           # 查看帮助
#
#  环境变量:
#    PORT=8001 ./start.sh    # 覆盖监听端口，默认 8000
#
#  智能兜底：自动创建 venv / 装依赖 / 启 MySQL / 检查端口与库连通
# ============================================================

set -euo pipefail

# ---------- 颜色 ----------
if [ -t 1 ]; then
  BOLD='\033[1m'; CYAN='\033[36m'; GREEN='\033[32m'
  YELLOW='\033[33m'; RED='\033[31m'; NC='\033[0m'
else
  BOLD=''; CYAN=''; GREEN=''; YELLOW=''; RED=''; NC=''
fi

log()  { printf "${CYAN}▸${NC} %s\n" "$*"; }
ok()   { printf "${GREEN}✓${NC} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠${NC} %s\n" "$*"; }
die()  { printf "${RED}✗${NC} %s\n" "$*" >&2; exit 1; }

# ---------- 参数解析 ----------
MODE="${1:-mysql}"
PORT="${PORT:-8000}"

case "$MODE" in
  mock|mysql|llm) ;;
  -h|--help)
    sed -n '3,14p' "$0" | sed 's/^# \{0,1\}//'
    exit 0
    ;;
  *)
    die "未知参数：${MODE}。用法：./start.sh [mock|mysql|llm]（-h 查看帮助）"
    ;;
esac

# ---------- 定位到脚本所在目录 ----------
cd "$(dirname "$0")"

# ---------- 环境识别：容器 vs 宿主机 ----------
IN_CONTAINER=false
if [ -f "/.dockerenv" ] || [ -n "${IN_DOCKER:-}" ] || [ -n "${KUBERNETES_SERVICE_HOST:-}" ]; then
  IN_CONTAINER=true
fi

printf "\n${BOLD}🚀 启动 高考志愿填报后端${NC}  ${CYAN}mode=%s  port=%s  container=%s${NC}\n\n" "${MODE}" "${PORT}" "${IN_CONTAINER}"

# ---------- 1. Python venv（容器内跳过）----------
if [ "$IN_CONTAINER" = false ]; then
  if [ ! -d ".venv" ]; then
    log "首次运行，创建 Python 虚拟环境（.venv）..."
    command -v python3 >/dev/null 2>&1 || die "未找到 python3，请先安装 Python 3.11+"
    python3 -m venv .venv || die "创建 venv 失败"
  fi
  # shellcheck source=/dev/null
  source .venv/bin/activate
  ok "venv 已激活 ($(python -V 2>&1))"
else
  ok "容器环境：使用系统 Python ($(python -V 2>&1))"
fi

# ---------- 2. Python 依赖（容器内已在 build 时安装，跳过检查）----------
if [ "$IN_CONTAINER" = false ]; then
  NEED_INSTALL=false
  python -c "import fastapi, uvicorn, pydantic" 2>/dev/null || NEED_INSTALL=true
  if [ "$MODE" = "mysql" ]; then
    python -c "import sqlalchemy, aiomysql, cryptography" 2>/dev/null || NEED_INSTALL=true
  fi
  if [ "$MODE" = "llm" ]; then
    python -c "import httpx" 2>/dev/null || NEED_INSTALL=true
  fi

  if [ "$NEED_INSTALL" = true ]; then
    log "安装/更新依赖 (pip install -r requirements.txt) ..."
    pip install -q -r requirements.txt || die "pip install 失败"
  fi
  ok "Python 依赖就绪"
fi

# ---------- 3. MySQL 检查（仅 mysql 模式）----------
if [ "$MODE" = "mysql" ]; then
  # 3.1 服务是否在跑
  if [ "$IN_CONTAINER" = false ]; then
    if ! lsof -nP -iTCP:3306 -sTCP:LISTEN >/dev/null 2>&1; then
      warn "MySQL (3306) 未监听"
      if command -v brew >/dev/null 2>&1; then
        log "尝试通过 brew services 启动 MySQL ..."
        brew services start mysql >/dev/null 2>&1 || true
        for _ in $(seq 1 10); do
          lsof -nP -iTCP:3306 -sTCP:LISTEN >/dev/null 2>&1 && break
          sleep 1
        done
      fi
      lsof -nP -iTCP:3306 -sTCP:LISTEN >/dev/null 2>&1 \
        || die "MySQL 启动失败。请手动执行：brew services start mysql（未装则 brew install mysql）"
    fi
    ok "MySQL 正在运行 (127.0.0.1:3306)"
  else
    # 容器内：轮询 compose 定义的 MYSQL_HOST:MYSQL_PORT，最多等 30 秒
    TARGET_HOST="${MYSQL_HOST:-mysql}"
    TARGET_PORT="${MYSQL_PORT:-3306}"
    log "容器环境：等待 ${TARGET_HOST}:${TARGET_PORT} 就绪 ..."
    for _ in $(seq 1 30); do
      python -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('${TARGET_HOST}', ${TARGET_PORT}))" 2>/dev/null && break
      sleep 1
    done
    python -c "import socket; s=socket.socket(); s.settimeout(1); s.connect(('${TARGET_HOST}', ${TARGET_PORT}))" 2>/dev/null \
      || die "MySQL 在 ${TARGET_HOST}:${TARGET_PORT} 上不可达"
    ok "MySQL 已就绪 (${TARGET_HOST}:${TARGET_PORT})"
  fi

  # 3.2 数据库连通性 & 数据是否已灌
  DB_CHECK_OUTPUT=$(python <<'PY' 2>&1 || true
import asyncio, sys
sys.path.insert(0, ".")
from sqlalchemy import text
from app.db.base import engine

async def main():
    async with engine.begin() as conn:
        # 连得上库？
        await conn.execute(text("SELECT 1"))
        # 表存在吗？
        try:
            r = await conn.execute(text("SELECT COUNT(*) FROM provinces"))
            n = r.scalar_one()
        except Exception as e:
            print(f"NO_TABLE: {e}")
            return
        if n == 0:
            print("EMPTY")
        else:
            print(f"OK: {n}")
    await engine.dispose()

try:
    asyncio.run(main())
except Exception as e:
    print(f"NO_CONN: {e}")
PY
)

  case "$DB_CHECK_OUTPUT" in
    OK:*)
      ok "数据库连通 (provinces ${DB_CHECK_OUTPUT#OK: } 条)"
      ;;
    EMPTY|NO_TABLE:*)
      warn "数据库尚未初始化或表为空。请先执行："
      printf "  ${CYAN}python -m scripts.init_db && python -m scripts.seed${NC}\n"
      die "初始化未完成，无法启动 mysql 模式"
      ;;
    NO_CONN:*)
      printf "${RED}数据库连接失败：${NC}\n"
      echo "  ${DB_CHECK_OUTPUT#NO_CONN: }" | head -3
      printf "\n请检查：\n"
      printf "  1. mysql 服务是否正常：${CYAN}brew services list${NC}\n"
      printf "  2. 应用账号是否已创建（参见 README 第三节）\n"
      die "无法连接 MySQL"
      ;;
    *)
      warn "数据库检查异常：$DB_CHECK_OUTPUT"
      ;;
  esac
fi

# ---------- 3.5 LLM 密钥检查（仅 llm 模式）----------
if [ "$MODE" = "llm" ]; then
  KEY_CHECK=$(python <<'PY' 2>&1 || true
import sys
sys.path.insert(0, ".")
from app.config import settings
k = settings.deepseek_api_key or ""
if not k or k.startswith("sk-your"):
    print("MISSING")
else:
    print(f"OK: {k[:6]}...{k[-4:]}")
PY
)
  case "$KEY_CHECK" in
    OK:*)
      ok "DeepSeek API key 已配置 (${KEY_CHECK#OK: })"
      ;;
    MISSING)
      warn "DEEPSEEK_API_KEY 未配置或仍是默认占位符"
      printf "  请在 ${CYAN}backend/.env${NC} 中填入真实 key\n"
      die "LLM 模式需要有效的 DeepSeek key"
      ;;
    *)
      warn "LLM key 检查异常：$KEY_CHECK"
      ;;
  esac
fi

# ---------- 4. 端口占用检查（容器内跳过）----------
if [ "$IN_CONTAINER" = false ]; then
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    OCCUPIER=$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN | awk 'NR==2 {print $1"(pid "$2")"}')
    die "端口 ${PORT} 已被占用：${OCCUPIER}。可尝试：PORT=8001 $0 ${MODE}"
  fi
fi

# ---------- 5. 启动 ----------
export DATA_SOURCE="$MODE"

printf "\n${BOLD}📡 服务地址${NC}\n"
printf "   • 主站      http://127.0.0.1:%s\n" "$PORT"
printf "   • Swagger   http://127.0.0.1:%s/docs\n" "$PORT"
printf "   • 健康检查  http://127.0.0.1:%s/api/v1/health\n" "$PORT"
printf "\n${BOLD}⏹  停止${NC}      Ctrl+C\n\n"

if [ "$IN_CONTAINER" = true ]; then
  # 容器：生产模式，无 reload，单 worker（LLM 请求 IO-bound，async 足够）
  exec uvicorn main:app --host 0.0.0.0 --port "$PORT" --workers 1
else
  # 本地开发：开启 reload
  exec uvicorn main:app --host 0.0.0.0 --port "$PORT" --reload
fi
