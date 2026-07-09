# 高考志愿填报 · 后端服务

> ✅ 阶段1：通路验证（mock 数据）——已完成
> ✅ 阶段2：MySQL 落地（brew 原生装 + SQLAlchemy async）——已完成
> ⏳ 阶段3：Redis 缓存 / 限流 / AI 辅导——未启动

**当前默认数据源**：`DATA_SOURCE` 环境变量决定，未设置时=`mock`；设为 `mysql` 走 MySQL。

---

## 一、技术选型

| 组件 | 选型 | 说明 |
|---|---|---|
| 语言 | Python 3.11+ | 与前期 CSCI599 项目一致 |
| Web 框架 | FastAPI 0.115 | 异步、自带 OpenAPI 文档 |
| 数据校验 | Pydantic 2.10 | 严格对齐前端 `types/index.ts` |
| Server | uvicorn | 本地一键启动 |
| 数据库 | **MySQL 9.7.1**（brew 安装）+ SQLAlchemy 2.0 async + aiomysql 0.2 | brew 装出来的是 9.x，非 8.0 |
| MySQL 认证 | caching_sha2_password（默认）+ cryptography | aiomysql 依赖 |
| 缓存（阶段3可选） | Redis | 应对高频查询 |
| 端口 | `8000` | 前端 Vite 用 `5173` |

---

## 二、目录结构

```
backend/
├── main.py                        FastAPI 入口
├── requirements.txt               分阶段依赖（阶段1/2 分组注释）
├── .env.example                   环境变量样板（DATA_SOURCE/MYSQL_*）
├── README.md                      本文件
├── test_client.html               独立浏览器验证页（无需前端也能测）
├── scripts/
│   ├── init_db.py                 建表：python -m scripts.init_db [--drop]
│   └── seed.py                    灌种子：python -m scripts.seed
└── app/
    ├── config.py                  端口/CORS/data_source 开关/MySQL 连接
    ├── schemas.py                 Pydantic 模型（对齐前端 types）
    ├── mock_data.py               阶段1 mock 数据（阶段2 转为回归 fixtures）
    ├── db/
    │   ├── base.py                async engine + SessionLocal
    │   └── models.py              ORM: Province / RankLookup / AdmissionRecord
    ├── repositories/              数据访问层（MySQL 时走这里）
    │   ├── province_repo.py
    │   ├── rank_repo.py           一分一段表二分 + 线性插值
    │   └── recommendation_repo.py
    └── api/
        ├── health.py              GET  /api/v1/health
        ├── provinces.py           GET  /api/v1/provinces
        ├── rank.py                POST /api/v1/rank/lookup
        └── recommendations.py     POST /api/v1/recommendations
```

**每个 API 文件都有 `if settings.data_source == "mysql"` 分支**：mock 走 `app.mock_data`，mysql 走 `app.repositories`。切换零代码改动，只需环境变量。

---

## 三、初始化步骤（首次）

### 1. Python 依赖

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. MySQL（原生 brew 安装）

```bash
brew install mysql              # 首次
brew services start mysql       # 启动（开机自启）
# 或临时启动：/opt/homebrew/opt/mysql/bin/mysqld_safe --datadir=/opt/homebrew/var/mysql
```

**建库 + 建应用账号**（首次执行一次即可）：

```bash
mysql -u root <<'SQL'
CREATE DATABASE IF NOT EXISTS gaokao_zhiyuan
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'gaokao_app'@'localhost'  IDENTIFIED BY 'gaokao_app_dev_2026';
CREATE USER IF NOT EXISTS 'gaokao_app'@'127.0.0.1'  IDENTIFIED BY 'gaokao_app_dev_2026';
GRANT ALL PRIVILEGES ON gaokao_zhiyuan.* TO 'gaokao_app'@'localhost';
GRANT ALL PRIVILEGES ON gaokao_zhiyuan.* TO 'gaokao_app'@'127.0.0.1';
FLUSH PRIVILEGES;
SQL
```

> ⚠️ 密码 `gaokao_app_dev_2026` **仅本地开发用**，不要复用到生产。

### 3. 建表 + 灌种子

```bash
python -m scripts.init_db        # 建表（已存在则跳过）
python -m scripts.init_db --drop # 或先 drop 再建（重置数据）
python -m scripts.seed           # 5 省份 + 60 条一分一段 + 6 条录取记录
```

---

## 四、启动服务

### 方式 A（推荐）：一键脚本 [start.sh](start.sh)

```bash
./start.sh              # 默认 mysql 模式
./start.sh mock         # 走 mock 数据（无需 MySQL）
./start.sh mysql        # 显式指定
PORT=8001 ./start.sh    # 换端口
./start.sh -h           # 帮助
```

脚本会自动完成：
1. 创建/激活 `.venv`，缺依赖自动 `pip install`
2. mysql 模式下：检查 3306 端口，未监听则 `brew services start mysql`
3. 连通性探测：连不上 / 表未建 / 表为空 都会给出明确修复命令
4. 端口占用检查（默认 8000）
5. 前台启动 `uvicorn --reload`，`Ctrl+C` 停止

### 方式 B：手动命令

```bash
# mock
python main.py

# mysql
DATA_SOURCE=mysql python main.py
# 或 cp .env.example .env 后启动
```

启动成功后：

- 服务地址：http://127.0.0.1:8000
- Swagger UI：http://127.0.0.1:8000/docs
- 健康检查：<http://127.0.0.1:8000/api/v1/health>（响应体的 `dataSource` 字段能确认走 mock 还是 mysql）

---

## 五、通路验证（三选一）

### 方式 A：浏览器验证页（推荐）

Finder 里**双击** [backend/test_client.html](test_client.html)，页面会自动请求 `/health`；点击每张卡片的按钮可逐个验证四个接口。

### 方式 B：Swagger UI

<http://127.0.0.1:8000/docs>

### 方式 C：curl

```bash
# 健康检查（观察 dataSource）
curl http://127.0.0.1:8000/api/v1/health

# 分数查位次（广东物理 620 分 → 位次 8200，exact 命中）
curl -X POST http://127.0.0.1:8000/api/v1/rank/lookup \
  -H "Content-Type: application/json" \
  -d '{"provinceCode":"44","primarySubject":"物理","score":620,"year":2025}'

# 冲稳保推荐
curl -X POST http://127.0.0.1:8000/api/v1/recommendations \
  -H "Content-Type: application/json" \
  -d '{
    "province":"广东","provinceCode":"44",
    "score":620,"rank":8200,
    "primarySubject":"物理","secondarySubjects":["化学","生物"],
    "schoolTypes":["985","211"],
    "regions":[],"excludedRegions":[],"majors":[],"excludedMajors":[],
    "weights":{"prestige":0.5,"location":0.3,"career":0.2}
  }'
```

---

## 六、接口约定

所有接口统一返回：

```json
{ "code": 0, "message": "ok", "data": <业务数据> }
```

字段命名：**传输层 camelCase**，**Python 内部 snake_case**，`schemas.py` 的 `CamelModel` 自动映射。

| 方法 | 路径 | 请求 | 响应 data | 前端 TS 类型 |
|---|---|---|---|---|
| GET | `/api/v1/health` | — | `{status, app, version, dataSource}` | — |
| GET | `/api/v1/provinces` | — | `ProvinceMeta[]` | `ProvinceMeta[]` |
| POST | `/api/v1/rank/lookup` | `{provinceCode, primarySubject, score, year}` | `RankLookupResult` | `RankLookupResult` |
| POST | `/api/v1/recommendations` | `FormState` 子集 | `RecommendationItem[]` | `RecommendationItem[]` |

---

## 七、数据库表结构

### `provinces` — 省份元数据
| 列 | 类型 | 说明 |
|---|---|---|
| code (PK) | VARCHAR(4) | 省份行政编码 |
| name | VARCHAR(32) | |
| subject_mode | VARCHAR(32) | `new_3plus3` / `new_3plus1plus2` / … |
| admission_mode | VARCHAR(32) | `professional_parallel` / `major_group_parallel` / `school_parallel` |
| batch_count | TINYINT | 批次数 |
| hot | BOOLEAN | 热门省份，前端标记 🔥（索引） |

### `rank_lookup` — 一分一段表
| 列 | 类型 | 说明 |
|---|---|---|
| id (PK) | INT AI | |
| province_code | VARCHAR(4) | |
| year | SMALLINT | |
| primary_subject | VARCHAR(8) | 物理 / 历史 |
| score | SMALLINT | |
| cumulative_rank | INT | 累计位次 |
| UK (province_code, year, primary_subject, score) | | 幂等去重 |
| IDX idx_rank_lookup (province_code, year, primary_subject) | | 加速查询 |

查询算法（[app/repositories/rank_repo.py](app/repositories/rank_repo.py)）：**二分定位 → 精确命中 / 线性插值 / 边界外推**。

### `admission_records` — 院校专业录取记录
| 列 | 类型 | 说明 |
|---|---|---|
| id (PK) | VARCHAR(64) | 业务 id 如 `sjtu-cs-44-2025` |
| target_province_code | VARCHAR(4) | 面向哪个省份的考生 |
| year | SMALLINT | |
| school_name / school_level / major_name / city / province | | 展示字段 |
| tier | VARCHAR(16) | reach / match / safety / floor（阶段2 预标注） |
| estimated_rank_top | INT | 录取最好学生的位次（数值小） |
| estimated_rank_bottom | INT | 录取最差学生的位次（数值大） |
| reference_score | SMALLINT | |
| admission_probability | FLOAT | |
| confidence | VARCHAR(8) | green / yellow / orange / red |
| reason | VARCHAR(500) | |
| subject_match | BOOLEAN | |
| display_order | SMALLINT | 前端展示序号 |
| IDX idx_admission_query (target_province_code, year, tier) | | |

---

## 八、常见问题

**Q：MySQL 起不来？**
```bash
brew services list                  # 看 mysql 状态
brew services restart mysql         # 重启
tail -f /opt/homebrew/var/mysql/*.err   # 看日志
```

**Q：`Access denied for user 'gaokao_app'`？**
授权只对 `localhost` / `127.0.0.1` 生效，不要用 `0.0.0.0` 或机器 IP 去连。

**Q：`sqlalchemy` 报 `ping() missing arg 'reconnect'`？**
已在 [app/db/base.py](app/db/base.py) 关掉 `pool_pre_ping`（SQLAlchemy 2.0.36 + aiomysql 0.2 已知兼容 bug）。用 `pool_recycle=1800` 替代保活。

**Q：脚本结束时 `Event loop is closed` 警告？**
aiomysql 的 GC 时序问题，不影响功能。已在 `init_db.py`/`seed.py` 末尾加 `await engine.dispose()` 尽量抑制。

**Q：想切回 mock？**
`unset DATA_SOURCE` 或 `DATA_SOURCE=mock` 启动即可，mock_data.py 保留可用。

---

## 九、阶段路线图

- ✅ **阶段 1**：mock 通路 —— 4 个接口，前端接入无阻塞
- ✅ **阶段 2**：MySQL 落地 —— 3 张表、seed 脚本、Repository 层、数据源开关
- ⏳ **阶段 3**（待触发）：
  - **Redis 缓存**：`/provinces` 全量缓存、`/rank/lookup` 按 key 缓存
  - **限流**：网关级 + 用户级（应对出分日洪峰）
  - **完整 ETL**：从 `高考志愿填报数据库/*.md` 抽取到 MySQL（现在只有种子数据）
  - **AI 辅导接口**：SSE 流式响应 + 提示词缓存
  - **可观测**：Prometheus + 结构化日志

---

## 十、变更记录（Changelog）

| 日期 | 版本 | 变更 | 说明 |
|---|---|---|---|
| 2026-07-08 | v0.1.0-mock | 初始化 backend 项目，实现 4 个 mock 接口 | 阶段1通路验证 |
| 2026-07-08 | v0.2.0-mysql | 接入 MySQL 9.7 (brew) + SQLAlchemy 2.0 async + Repository 层 + seed 脚本；`DATA_SOURCE` 开关 mock/mysql 一键切换 | 阶段2完成。踩坑：SQLAlchemy `pool_pre_ping` 与 aiomysql 不兼容，改用 `pool_recycle` 替代 |
| 2026-07-08 | v0.2.1 | 新增 [start.sh](start.sh) 一键启动脚本 | 覆盖 venv 创建 / 依赖安装 / MySQL 自启 / 连通性探测 / 端口检查；支持 `./start.sh [mock\|mysql]` 与 `PORT=` 环境变量 |
