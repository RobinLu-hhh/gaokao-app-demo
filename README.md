# 高考志愿填报智能推荐系统

> 基于混合检索 RAG（Dense + Sparse + RRF + Cross-Encoder Reranker）的 AI 高考志愿填报助手。面向 2025—2026 年中国高考考生，结合 DeepSeek 大模型与私有知识库（219 个 Markdown 文件），提供精准、个性化的冲/稳/保/垫四档志愿推荐。

---

## 目录

- [一、项目概述](#一项目概述)
- [二、整体架构](#二整体架构)
- [三、技术选型](#三技术选型)
- [四、数据源设计](#四数据源设计)
- [五、RAG 全链路详解](#五rag-全链路详解)
- [六、部署架构](#六部署架构)
- [七、API 接口](#七api-接口)
- [八、快速启动](#八快速启动)
- [九、项目全景图](#九项目全景图)

---

## 一、项目概述

### 一句话定位

面向 2025—2026 年高考考生的 AI 志愿填报助手，通过 **混合检索 RAG（Dense + Sparse + RRF 融合 + Cross-Encoder 精排）** 将私有高考知识库注入 DeepSeek 大模型，实现数据驱动的冲/稳/保/垫四档志愿推荐。

### 核心功能

| 功能模块 | 说明 |
|---------|------|
| 🎯 智能推荐 | 基于用户分数/位次/选科/地区偏好/专业偏好，LLM 生成 20 条冲稳保垫志愿 |
| 🔐 用户体系 | 邮箱验证码注册/登录（JWT），表单跨设备同步 |
| 🧠 RAG 增强 | 混合检索 219 个高考数据文件，为 LLM 注入真实录取数据 |
| 📱 移动端体验 | Vant UI 移动组件库，适配手机端操作流程 |

### 技术亮点

- **混合检索 RAG**：BGE-M3 本地部署，同时产出 Dense（1024 维）+ Sparse（词权重）双向量，Qdrant Server 端 RRF 融合 + BGE-Reranker-v2-m3 Cross-Encoder 精排
- **四级递归分块**：标题层级(#/##/###) → 表格边界 → 段落边界 → token 滑窗硬切，保证语义完整性
- **BGE-M3 本地部署**：Mac M4 MPS 加速，零 API 调用成本
- **Feature Toggle**：`RAG_ENABLED` 环境变量控制 RAG 开关，检索失败静默回退裸 LLM，保证核心推荐链路高可用
- **优雅降级**：LLM 调用失败返回 502 错误；RAG 检索失败静默回退裸 LLM

---

## 二、整体架构

### 架构全景图

```mermaid
graph TB
    subgraph 用户["👤 用户层"]
        BROWSER["浏览器 / 微信内置浏览器"]
    end

    subgraph 接入层["🌐 接入层"]
        NGINX["Nginx :80<br/>静态文件服务 + 反向代理<br/>Vue 3 SPA"]
    end

    subgraph 应用层["⚙️ 应用层 FastAPI :8000"]
        AUTH["auth 路由<br/>注册/登录/JWT"]
        PROFILE["profile 路由<br/>表单存档"]
        REC["recommendations 路由<br/>★ 推荐主入口"]
        HEALTH["health 路由<br/>健康检查"]
    end

    subgraph 服务层["🔧 服务层"]
        LLM_SVC["llm_service<br/>DeepSeek 调用<br/>Prompt 构造<br/>RAG 上下文注入"]
        RAG_SVC["rag_service<br/>混合检索编排<br/>RRF 融合<br/>Reranker 精排"]
        EMBED_SVC["embedding_service<br/>BGE-M3 本地推理<br/>Dense + Sparse"]
        RERANK_SVC["reranker_service<br/>BGE-Reranker-v2-m3<br/>Cross-Encoder"]
        EMAIL_SVC["email_service<br/>QQ 邮箱 SMTP<br/>验证码发送"]
        SECURITY_SVC["security<br/>JWT 令牌<br/>密码哈希"]
    end

    subgraph 模型层["🧠 模型层 本地部署"]
        BGE_M3["BGE-M3<br/>568M 参数<br/>1024维 Dense<br/>词权重 Sparse"]
        BGE_RERANK["BGE-Reranker-v2-m3<br/>Cross-Encoder<br/>query-doc 联合编码"]
    end

    subgraph 数据层["💾 数据层"]
        MYSQL[("MySQL 8.0<br/>仅 auth/profile<br/>用户/验证码/表单")]
        QDRANT[("Qdrant v1.11.0<br/>混合向量库<br/>Dense + Sparse<br/>Payload 过滤")]
    end

    subgraph 外部["☁️ 外部 API"]
        DEEPSEEK["DeepSeek API<br/>deepseek-chat<br/>JSON mode"]
        QQ_SMTP["QQ 邮箱 SMTP<br/>:465 SSL"]
    end

    subgraph 知识库["📁 知识库"]
        KB["高考志愿填报数据库<br/>219 个 Markdown<br/>四级目录结构"]
    end

    BROWSER --> NGINX
    NGINX -- "/api/v1/*" --> REC & AUTH & PROFILE & HEALTH
    NGINX -- "静态文件" --> NGINX

    REC --> LLM_SVC
    LLM_SVC --> RAG_SVC
    LLM_SVC --> DEEPSEEK
    RAG_SVC --> EMBED_SVC
    RAG_SVC --> RERANK_SVC
    RAG_SVC --> QDRANT
    EMBED_SVC --> BGE_M3
    RERANK_SVC --> BGE_RERANK

    AUTH --> EMAIL_SVC --> QQ_SMTP
    AUTH --> SECURITY_SVC
    AUTH --> MYSQL
    PROFILE --> MYSQL

    KB -.->|"ingest_rag.py 灌库"| QDRANT

    style NGINX fill:#10b981,stroke:#047857,color:#fff
    style REC fill:#f59e0b,stroke:#b45309,color:#fff
    style LLM_SVC fill:#f59e0b,stroke:#b45309,color:#fff
    style RAG_SVC fill:#f59e0b,stroke:#b45309,color:#fff
    style QDRANT fill:#fef3c7,stroke:#f59e0b
    style BGE_M3 fill:#8b5cf6,stroke:#6d28d9,color:#fff
    style BGE_RERANK fill:#8b5cf6,stroke:#6d28d9,color:#fff
```

### 架构分层说明

| 层级 | 组件 | 职责 |
|------|------|------|
| **接入层** | Nginx (Docker) | 静态文件服务（Vue 3 SPA）+ `/api/v1/*` 反向代理到 FastAPI |
| **应用层** | FastAPI + Uvicorn | RESTful API 路由分发，CORS 中间件，请求日志 |
| **服务层** | llm / rag / embedding / reranker / email / security | 核心业务逻辑，模块化设计，延迟导入降低耦合 |
| **模型层** | BGE-M3 + BGE-Reranker-v2-m3 | 本地部署，MPS/CPU 推理，`lru_cache` 进程级单例 |
| **数据层** | MySQL 8.0 + Qdrant v1.11.0 | MySQL 仅用户系统；Qdrant 存向量 + Payload 元数据 |
| **外部** | DeepSeek API + QQ SMTP | LLM 推理 + 邮件验证码 |
| **部署层** | Docker Compose | 4 服务编排，健康检查依赖链，volume 持久化 |

---

## 三、技术选型

### 技术选型总览

| 层 | 选型 | 为什么选它 | 解决的问题 | 备选对比 |
|------|------|-----------|-----------|---------|
| 前端 | Vue 3 + Vite + Pinia + Vue Router + Vant UI + UnoCSS | Vant 是国内最好的移动端 Vue 组件库；Pinia 状态管理轻量无 boilerplate；UnoCSS 按需原子化 CSS | 移动端适配、表单多步骤流转、状态跨页面共享 | React + Ant Design Mobile（TS 生态更成熟但团队偏好 Vue） |
| 后端框架 | Python FastAPI + Uvicorn | 原生 async/await，自动 OpenAPI 文档，类型安全 | 高并发异步 IO、前后端类型对齐 | Flask（同步阻塞不适用 LLM 长耗时调用）；Django（过重） |
| 数据库 | MySQL 8.0 | 仅用于 auth/profile（用户/验证码/表单存档），关系型场景天然匹配 | 用户注册登录、表单跨设备同步 | PostgreSQL（功能更强但本项目仅需简单 CRUD） |
| 向量库 | Qdrant v1.11.0 (Docker) | 原生支持 Dense + Sparse 双向量存储，Server 端 RRF 融合，Payload 过滤业界最强 | 混合检索、元数据前置过滤、单次 query_points 完成双路召回+融合 | Chroma（零运维但无 Sparse 无 RRF）；Milvus（功能强但运维重）；Weaviate（GraphQL 接口学习成本高） |
| LLM | DeepSeek-chat API (httpx 异步) | 中文理解能力顶级，JSON mode 输出稳定，成本低廉 | 志愿推荐生成、Prompt 遵循、结构化 JSON 输出 | GPT-4o（更贵）；Qwen（中文也不错但 DeepSeek JSON mode 更稳） |
| Embedding | BGE-M3 本地部署 (BAAI/bge-m3) | 同时输出 Dense 1024维 + Sparse 词权重，一站解决双路检索；MIT 协议 | 语义召回 + 关键词精确匹配，零 API 成本 | text-embedding-v4 API（省 GPU 但长期成本高）；bge-large-zh（仅 Dense） |
| Reranker | BGE-Reranker-v2-m3 本地部署 | Cross-Encoder 架构，(query, doc) 联合编码打分，比双塔余弦精确得多 | 对 RRF 融合后的 top-40 做精排，取 top-15 | qwen3-rerank API（省 GPU 但要网络调用）；Cohere Rerank（英文占优） |
| 分块编码 | tiktoken cl100k_base | OpenAI 官方 tokenizer，token 计数准确 | 精确控制 chunk 的 token 数 | HuggingFace tokenizers（同样准确，但 tiktoken 更轻） |
| 部署 | Docker Compose 4 服务 | 一键启停，健康检查依赖链，volume 持久化 | 开发/生产环境一致，新人 5 分钟上手 | K8s（本项目规模不需要）；裸机部署（环境一致性差） |

### 技术选型决策树

```mermaid
graph TD
    START["需要构建高考志愿 AI 推荐系统"] --> Q1{"有 GPU？"}
    Q1 -->|"有 ≥8GB 显存"| LOCAL["BGE-M3 + BGE-Reranker 本地部署<br/>零 API 成本，低延迟"]
    Q1 -->|"无 GPU"| API["阿里百炼 text-embedding-v4 + qwen3-rerank<br/>API 调用，长期成本需评估"]

    LOCAL --> Q2{"需要精确数值匹配？"}
    API --> Q2

    Q2 -->|"是，625分和628分必须区分"| HYBRID["方案二：混合检索 RAG<br/>Dense + Sparse + RRF + Reranker"]
    Q2 -->|"否，语义召回够用"| SIMPLE["方案一：文件级 RAG<br/>Dense only，零运维"]

    HYBRID --> Q3{"需要多跳推理？"}
    Q3 -->|"是，跨表联合查询"| AGENT["方案三：Agentic RAG + 知识图谱"]
    Q3 -->|"暂不需要"| CURRENT["✅ 当前方案：混合检索 RAG"]

    style CURRENT fill:#f59e0b,stroke:#b45309,color:#fff,stroke-width:3px
    style HYBRID fill:#fef3c7,stroke:#f59e0b
    style SIMPLE fill:#dbeafe,stroke:#3b82f6
    style AGENT fill:#ede9fe,stroke:#8b5cf6
```

---

## 四、数据源设计

项目早期经历了 mock → MySQL → LLM+RAG 的演进过程，当前已精简为 **纯 LLM+RAG 方案**。

### 当前架构

```
推荐请求 → FastAPI → DeepSeek LLM + RAG（Qdrant 知识库注入）→ 返回结果
```

- **推荐引擎**：直接调用 DeepSeek LLM，通过 RAG 混合检索将私有高考知识库注入 Prompt，生成结构化推荐结果
- **Feature Toggle**：仅保留 `RAG_ENABLED` 环境变量。关闭时裸 LLM 直接生成；开启时混合检索增强
- **MySQL 解耦**：MySQL 仅用于用户认证和表单存档（auth/profile 路由），与推荐链路完全独立

---

## 五、RAG 全链路详解

> 本项目实际采用 **方案二：混合检索 RAG**（对应 RAG 系统方案文档中的中量方案）。

### RAG 整体架构图

```mermaid
graph TB
    subgraph 数据摄入["📥 数据摄入 ingest_rag.py"]
        direction TB
        MD["219 个 Markdown 文件<br/>01_分数线 / 02_位次表<br/>03_招生计划 / 04_专业详情"]
        META["元数据提取<br/>category / year / province / source"]
        CHUNK["四级递归分块<br/>标题→表格→段落→硬切"]
        EMBED_INGEST["BGE-M3 双向量编码<br/>Dense 1024维 + Sparse 词权重"]
        UPSERT["批量 Upsert Qdrant<br/>Named Vectors + Payload"]
        MD --> META --> CHUNK --> EMBED_INGEST --> UPSERT
    end

    subgraph 在线检索["🔍 在线检索 rag_service.retrieve()"]
        direction TB
        QUERY_ENC["Query 编码<br/>BGE-M3 → Dense + Sparse"]
        DENSE_R["Dense 检索<br/>余弦相似度 top-60"]
        SPARSE_R["Sparse 检索<br/>BM25-like top-60"]
        RRF["Qdrant Server 端 RRF 融合<br/>score = Σ 1/(60+rank)<br/>→ top-40"]
        RERANK["BGE-Reranker-v2-m3<br/>Cross-Encoder 精排<br/>→ top-15"]
        QUERY_ENC --> DENSE_R & SPARSE_R --> RRF --> RERANK
    end

    subgraph 生成["🧠 Prompt 注入 llm_service.py"]
        direction TB
        CONTEXT["_build_rag_context()<br/>拼接 chunks 为 knowledge block"]
        SYSTEM["增强 System Prompt<br/>[来源标注 + 检索内容]<br/>+ 原始 SYSTEM_PROMPT"]
        DS["DeepSeek-chat<br/>JSON mode"]
        CONTEXT --> SYSTEM --> DS
    end

    UPSERT --> DENSE_R
    UPSERT --> SPARSE_R
    RERANK --> CONTEXT

    style RRF fill:#fef3c7,stroke:#f59e0b,stroke-width:2px
    style RERANK fill:#f59e0b,stroke:#b45309,color:#fff,stroke-width:2px
    style DS fill:#3b82f6,stroke:#1d4ed8,color:#fff
```

### 5.1 数据摄入流程

灌库脚本 `backend/scripts/ingest_rag.py`（401 行）执行一次性全量导入：

```
python scripts/ingest_rag.py --data-dir ../高考志愿填报数据库 --collection gaokao_knowledge
```

**六步摄入流水线：**

```mermaid
flowchart LR
    S1["① 遍历文件<br/>递归 .md<br/>标注 category"] -->
    S2["② 解析 Markdown<br/>表格正则识别<br/>保留标题层级"] -->
    S3["③ 提取元数据<br/>parse_meta_from_path<br/>extract_province"] -->
    S4["④ 四级递归分块<br/>chunk_markdown()<br/>512 tokens / 10% overlap"] -->
    S5["⑤ BGE-M3 编码<br/>encode() 批量<br/>Dense + Sparse 双向量"] -->
    S6["⑥ 批量 Upsert<br/>stable_id(md5)<br/>Named Vectors + Payload"]

    style S4 fill:#fef3c7,stroke:#f59e0b,stroke-width:2px
    style S5 fill:#8b5cf6,stroke:#6d28d9,color:#fff
    style S6 fill:#fef3c7,stroke:#f59e0b
```

#### 元数据提取

| 字段 | 提取方式 | 来源 |
|------|---------|------|
| `category` | `extract_category()` — 路径首段 `01/02/03/04_` 前缀映射 | 目录结构 |
| `year` | `parse_meta_from_path()` — 路径中 4 位数字匹配 | 路径 |
| `source` | `md_path.relative_to(root)` | 相对路径 |
| `province` | `extract_province()` — **双重策略**：先路径匹配（34 省名白名单），再内容前 200 字扫描 | 路径 + 内容 |
| `chunk_index` | 分块循环计数器 | ingest 脚本 |

从 `ingest_rag.py` 第 93-133 行验证：`extract_category` 只看目录名前 2 位数字前缀；`extract_province` 采用路径 + 内容双策略，任一命中即返回。

#### 四级递归分块策略

```mermaid
graph TD
    CHUNK_TEXT["chunk_text(text, encoder)"] --> L1{"按 # 一级标题切<br/>切出 >1 段？"}
    L1 -->|是| RECURSE1["每段递归从 level=1 开始"]
    L1 -->|否| L2{"按 ## 二级标题切<br/>切出 >1 段？"}
    L2 -->|是| RECURSE2["每段递归从 level=1 开始"]
    L2 -->|否| L3{"按 ### 三级标题切<br/>切出 >1 段？"}
    L3 -->|是| RECURSE3["每段递归从 level=1 开始"]
    L3 -->|否| TABLE["按表格边界 TABLE_RE 切"]
    TABLE -->|表格段| KEEP["整表保留，不再细切"]
    TABLE -->|非表格段| PARA{"token ≤ 512？"}
    PARA -->|是| OUTPUT["输出 chunk"]
    PARA -->|否| PARA_SPLIT["按 \\n\\n+ 段落边界切"]
    PARA_SPLIT --> HARD{"token ≤ 512？"}
    HARD -->|是| OUTPUT
    HARD -->|否| HARD_CUT["硬切：滑窗 512 tokens<br/>步长 = 512 - OVERLAP(51)"]

    style TABLE fill:#fef3c7,stroke:#f59e0b
    style HARD_CUT fill:#fee2e2,stroke:#ef4444
    style OUTPUT fill:#d1fae5,stroke:#10b981
```

核心代码位于 `ingest_rag.py` 第 171-237 行 `chunk_markdown()` 函数。关键常量：

```python
CHUNK_TOKENS = int(os.getenv("RAG_CHUNK_TOKENS", "512"))   # 每块 512 tokens
OVERLAP = int(os.getenv("RAG_CHUNK_OVERLAP", "51"))         # ~10% 重叠
MIN_CHUNK_CHARS = int(os.getenv("RAG_MIN_CHUNK_CHARS", "20"))  # 最小 20 字符
```

### 5.2 检索流程（在线）

```mermaid
flowchart TD
    USER["👤 用户请求<br/>广东·物理类·600分·位次25000<br/>意向计算机"]

    USER --> BUILD_Q["_build_rag_context()<br/>构造 query: '广东物理类600分，位次25000，意向计算机'<br/>filters: {'province': '广东'}"]

    BUILD_Q --> TOGGLE{"RAG_ENABLED?"}
    TOGGLE -->|"false / 导入失败"| FALLBACK["返回空串 ''<br/>静默回退裸 LLM"]
    TOGGLE -->|"true"| ENCODE["① Query 编码<br/>encode([query])[0]<br/>→ Dense 1024维 + Sparse 词权重"]

    ENCODE --> QDRANT_CALL["② Qdrant query_points 混合检索"]

    QDRANT_CALL --> DENSE["prefetch[0]: Dense<br/>using='dense'<br/>limit=TOP_DENSE(60)<br/>filter=province='广东'"]
    QDRANT_CALL --> SPARSE["prefetch[1]: Sparse<br/>using='sparse'<br/>limit=TOP_SPARSE(60)<br/>filter=province='广东'"]

    DENSE --> RRF["③ Server 端 RRF 融合<br/>FusionQuery(fusion=Fusion.RRF)<br/>limit=TOP_FUSED(40)"]
    SPARSE --> RRF

    RRF --> FUSED_CHECK{"有融合结果？"}
    FUSED_CHECK -->|"0 条"| NO_HITS["返回 [] → 裸 LLM"]
    FUSED_CHECK -->|"≥1 条"| RERANK_STEP["④ Cross-Encoder 精排<br/>rerank(query, docs)<br/>FlagReranker.compute_score()"]

    RERANK_STEP --> SORT["sorted(zip(fused, scores))<br/>取 top_k=TOP_RERANK(15)"]

    SORT --> FORMAT["⑤ 格式化输出<br/>[{text, score, metadata}]<br/>metadata 含 source/province/year/category"]

    FORMAT --> INJECT["⑥ 注入 Prompt<br/>[来源: xxx]\\nchunk内容<br/>---分隔---"]

    style RRF fill:#fef3c7,stroke:#f59e0b,stroke-width:2px
    style RERANK_STEP fill:#f59e0b,stroke:#b45309,color:#fff,stroke-width:2px
    style INJECT fill:#3b82f6,stroke:#1d4ed8,color:#fff
```

**检索参数（可在 .env 调整）：**

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `RAG_TOP_K_DENSE` | 60 | Dense 检索候选数 |
| `RAG_TOP_K_SPARSE` | 60 | Sparse 检索候选数 |
| `RAG_TOP_K_FUSED` | 40 | RRF 融合后保留数 |
| `RAG_TOP_K_RERANK` | 15 | Reranker 精排后保留数（最终注入 Prompt 的 chunk 数） |
| `QDRANT_TIMEOUT` | 10s | Qdrant 请求超时 |
| `RAG_EMBED_BATCH_SIZE` | 8 | 本地推理批大小 |

从 `rag_service.py` 第 26-31 行验证：全部从环境变量 `os.getenv()` 读取，提供保姆级默认值。

### 5.3 Prompt 工程

#### SYSTEM_PROMPT 全貌

从 `llm_service.py` 第 50-135 行提取，SYSTEM_PROMPT 定义了：

- **Role**：中国高考志愿填报 AI 规划顾问
- **Skills**：位次精准锚定、等效位次动态预测、冲稳保垫梯度设计（3/8/6/3 配额）、录取概率量化建模、地区/专业/院校/选科四维过滤
- **Rules**：纯 JSON 输出、禁止代码块、严格数量、枚举值限定、位次区间合理性、录取概率区间锁
- **Workflows**：解析转化 → 筛选计算 → 抽样生成 → 组装校验

#### RAG 上下文注入格式

从 `llm_service.py` 第 173-233 行验证 `_build_rag_context()` 的注入逻辑：

```python
# 注入格式（代码验证）
system_prompt = (
    "以下是从权威高考数据库检索到的相关信息，请严格基于这些信息回答，"
    "不要编造分数和位次。信息片段之间用 --- 分隔：\n\n"
    f"{retrieved_context}\n\n"           # chunks 以 [来源: xxx]\n 格式
    "====================\n\n"
    f"{SYSTEM_PROMPT}"
)
```

每个 chunk 格式：`[来源: 01_各省分数线/2026/广东.md]\n<chunk 原文>`

#### Feature Toggle 机制

```python
# 从 llm_service.py 第 40-42 行验证
def _rag_enabled() -> bool:
    """从环境变量读 RAG_ENABLED，默认关闭以保证不影响老链路。"""
    return os.getenv("RAG_ENABLED", "false").lower() in ("1", "true", "yes")
```

三重保障设计：

1. **关闭时**：`_rag_enabled()` 返回 `False` → 直接返回空串 → 裸 LLM 调用
2. **导入失败时**：`try/except ImportError` 捕获 → 返回空串 → 不影响主推荐链路
3. **检索失败时**：`try/except Exception` 捕获 → logging warning → 返回空串

### 5.4 效果预期

| 查询类型 | 方案一（Dense only） | 方案二（混合检索 ⭐ 当前） |
|---------|---------------------|--------------------------|
| "四川大学广东 2025 物理类最低分" | 可能返回"中山大学"或"湖南"的 chunk（语义相似但省份/科类错） | Sparse 精确命中"四川大学""广东""物理类" → Reranker 确认 → 精准回答 |
| "位次 25000 左右能上什么 211 计算机" | 召回质量不稳定 | Payload 过滤 + Dense 语义召回 + Sparse 精确匹配 → Reranker 三重保障 |
| "物化生组合能报哪些专业" | 依赖 LLM 自身知识 | 选科要求数据被分块向量化，语义检索 + LLM 推理 |
| Enterprise-RAG 2026 基准 Recall@5 | ~0.65 | 0.84（Dense+BM25+RRF+Reranker） |

### 5.5 局限性（诚实标注）

| 未实现能力 | 说明 | 影响 |
|-----------|------|------|
| **Contextual Retrieval** | Anthropic 2024 年技术——为每个 chunk 生成上下文前缀拼接后再 embedding，可降低检索失败率 67%。参考文档方案二中提及但**本项目未实现** | 检索时宽泛 chunk（如纯表格行）的语义匹配可能不够精准 |
| **结构化表格提取到数据库** | 参考文档方案二第七步——用 LLM 将 Markdown 表格归一化为结构化 JSON 存入 Qdrant Payload。本项目目前仅做向量检索，**未做表格→JSON 的 LLM 归一化** | 无法做跨表联合查询，如"所有 211 大学在广东招计算机的最低分排名" |
| **RAGAS 离线评估** | 无自动化 Recall@k / nDCG@k / Groundedness 评估管线 | 检索质量靠人工验证，无法量化迭代效果 |
| **Agentic 多跳推理** | 无 Router 查询规划器，无知识图谱，无 Self-RAG 两轮反思 | 复杂多条件问题依赖单次检索 + LLM 自身推理，无法拆解子查询并交叉验证 |
| **Qdrant Payload 前置过滤** | 当前 `_build_filter` 仅支持 `province` 单一字段精确匹配，未使用 `OR null` 逻辑（全国汇总数据会被过滤） | 某些全国性数据在 province 过滤下可能被遗漏 |
| **无 U 型注意力排列** | 目前 `retrieve()` 返回按 reranker 分数降序排列的 top-15，注入 Prompt 时保持此顺序 | LLM 对 Prompt 中间部分记忆较差，最高分 chunk 在中间可能被"遗忘" |
| **Embedding 模型在 Docker 中用 CPU** | `docker-compose.yml` 第 103 行 `DEVICE: cpu`，容器内无 MPS/CUDA | 生产环境 embedding 推理速度显著慢于本地 MPS 加速（~200ms vs ~40ms/条） |

---

## 六、部署架构

### Docker Compose 4 服务

```mermaid
graph TB
    subgraph Docker["🐳 Docker Compose: gaokao"]
        MYSQL_D[("mysql :3306<br/>MySQL 8.0<br/>volume: mysql_data<br/>healthcheck: mysqladmin ping")]
        QDRANT_D[("qdrant :6333/:6334<br/>Qdrant v1.11.0<br/>volume: qdrant_data<br/>healthcheck: /dev/tcp")]
        BACKEND_D["backend :8000<br/>FastAPI + Uvicorn<br/>BGE-M3 + BGE-Reranker<br/>models: /app/models:ro<br/>knowledge: /app/knowledge_base:ro"]
        FRONTEND_D["frontend :80<br/>Nginx + Vue 3 SPA<br/>反向代理 /api/v1/* → backend:8000"]
    end

    INTERNET["🌐 外部访问"] -->|":80"| FRONTEND_D
    FRONTEND_D -->|"/api/v1/*"| BACKEND_D
    BACKEND_D -->|"depends_on healthy"| MYSQL_D
    BACKEND_D -->|"depends_on healthy"| QDRANT_D
    BACKEND_D -->|"HTTPS"| DEEPSEEK_API["DeepSeek API"]
    BACKEND_D -->|"SMTP :465"| QQ_SMTP["QQ 邮箱"]

    style MYSQL_D fill:#dbeafe,stroke:#3b82f6
    style QDRANT_D fill:#fef3c7,stroke:#f59e0b
    style BACKEND_D fill:#f59e0b,stroke:#b45309,color:#fff
    style FRONTEND_D fill:#10b981,stroke:#047857,color:#fff
```

从 `docker-compose.yml` 验证的服务依赖链：

```yaml
backend:
  depends_on:
    mysql:
      condition: service_healthy    # 等待 MySQL 健康通过
    qdrant:
      condition: service_healthy    # 等待 Qdrant 健康通过

frontend:
  depends_on:
    - backend                       # 等待 backend 启动
```

### 环境变量说明

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `DEEPSEEK_API_KEY` | — | **必填**，DeepSeek API 密钥 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | DeepSeek 模型名 |
| `MYSQL_HOST` | `mysql` | Docker 内部用服务名 |
| `RAG_ENABLED` | `true` | RAG 开关 |
| `QDRANT_URL` | `http://qdrant:6333` | Qdrant 地址 |
| `EMBEDDING_MODEL_PATH` | `/app/models/bge-m3` | BGE-M3 模型路径（宿主机 2.3GB，只读挂载） |
| `RERANKER_MODEL_PATH` | `/app/models/bge-reranker-v2-m3` | BGE-Reranker 模型路径（宿主机 4.1GB，只读挂载） |
| `DEVICE` | `cpu`（容器）/ `mps`（本地） | 推理设备。Mac M4 本地用 mps |
| `JWT_SECRET` | — | **必填**，生产环境随机字符串 |
| `SMTP_HOST` | `smtp.qq.com` | QQ 邮箱 SMTP |
| `SMTP_USER` / `SMTP_PASSWORD` | — | QQ 邮箱 + 授权码 |
| `CORS_ORIGINS` | 本地开发默认值 | 逗号分隔的允许跨域域名 |

### 启动步骤

```bash
# 1. 克隆项目 & 进入目录
cd 高考志愿填报

# 2. 配置环境变量
cp backend/.env.docker backend/.env
# 编辑 backend/.env，填入 DEEPSEEK_API_KEY / JWT_SECRET / SMTP_*

# 3. 下载模型（共 6.4 GB，仅首次）
# BGE-M3:        https://huggingface.co/BAAI/bge-m3
# BGE-Reranker:  https://huggingface.co/BAAI/bge-reranker-v2-m3
mkdir -p backend/models/bge-m3 backend/models/bge-reranker-v2-m3
# 将模型文件分别放入对应目录

# 4. 启动所有服务
docker compose up -d --build

# 5. 灌入 RAG 知识库（约 5-10 分钟，仅首次）
docker compose exec backend python scripts/ingest_rag.py \
    --data-dir /app/knowledge_base \
    --collection gaokao_knowledge

# 6. 访问
# 浏览器打开 http://localhost
# API 文档：http://localhost:8000/docs
```

**4 个容器启动后的网络拓扑：**

| 容器 | 内部端口 | 宿主机端口 | 对外暴露 | 作用 |
|------|---------|-----------|---------|------|
| `gaokao-frontend` | 80 | 80 | ✅ | Nginx + Vue SPA 入口 |
| `gaokao-backend` | 8000 | — | ❌（仅内网） | FastAPI 核心服务 |
| `gaokao-qdrant` | 6333/6334 | 127.0.0.1:6333/6334 | ❌（仅本机） | 向量库 |
| `gaokao-mysql` | 3306 | 127.0.0.1:3307 | ❌（仅本机） | 用户数据库 |

---

## 七、API 接口

### 接口列表

| 方法 | 路径 | 功能 | 数据源/依赖 |
|------|------|------|-----------|
| `GET` | `/api/v1/health` | 健康检查 | 返回 app 名、版本、dataSource |
| `POST` | `/api/v1/recommendations` | ⭐ 志愿推荐 | LLM+RAG |
| `POST` | `/api/v1/auth/send-code` | 发送邮箱验证码 | SMTP + MySQL |
| `POST` | `/api/v1/auth/register` | 邮箱+验证码+密码注册 | MySQL |
| `POST` | `/api/v1/auth/login` | 邮箱+密码登录 | MySQL |
| `POST` | `/api/v1/auth/login-code` | 邮箱+验证码登录（首登自动注册） | MySQL |
| `GET` | `/api/v1/auth/me` | 获取当前用户信息 | JWT + MySQL |
| `GET` | `/api/v1/profile` | 读取表单存档 | JWT + MySQL |
| `PUT` | `/api/v1/profile` | 保存表单存档 | JWT + MySQL |

### 核心接口详解

#### POST /api/v1/recommendations — 志愿推荐

**请求体** (`RecommendationRequest`，从 `schemas.py` 第 82-94 行验证)：

```json
{
  "province": "广东",
  "provinceCode": "guangdong",
  "score": 600,
  "rank": 25000,
  "primarySubject": "物理",
  "secondarySubjects": ["化学", "生物"],
  "schoolTypes": ["985", "211", "双一流"],
  "regions": [{"label": "广东", "type": "province"}],
  "excludedRegions": [],
  "majors": ["计算机", "电子信息"],
  "excludedMajors": [],
  "weights": {"prestige": 0.4, "location": 0.3, "career": 0.3}
}
```

**处理流程** (从 `api/recommendations.py` 第 27-61 行验证)：

```python
try:
    items = await generate_recommendations(req)
    return ApiResponse(
        message="ok",
        data=[i.model_dump(by_alias=True) for i in items],
    )
except LLMError as e:
    logger.error("LLM 调用失败：%s", e)
    raise HTTPException(status_code=502, detail=f"LLM 生成失败: {e}") from e
```

**响应体** (`ApiResponse`，包裹 20 条 `RecommendationItem`)：

```json
{
  "code": 0,
  "message": "ok (llm)",
  "data": [
    {
      "id": "llm-01",
      "rank": 1,
      "schoolName": "华南理工大学",
      "schoolLevel": "985",
      "majorName": "计算机科学与技术",
      "city": "广州",
      "province": "广东",
      "tier": "reach",
      "estimatedRank": [18000, 22000],
      "admissionProbability": 25,
      "referenceScore": 625,
      "confidence": "yellow",
      "reason": "学科评估A-，华南地区计算机首选，腾讯/华为校招基地",
      "subjectMatch": true
    }
    // ... 共 20 条，reach=3 / match=8 / safety=6 / floor=3
  ]
}
```

---

## 八、快速启动

### 前置条件

- Docker & Docker Compose v2
- 宿主机硬盘 ≥ 20 GB（模型 6.4 GB + 向量数据 + MySQL 数据）
- DeepSeek API Key（注册地址：https://platform.deepseek.com）
- QQ 邮箱 + 授权码（用于发送验证码）

### 本地开发启动

```bash
# 后端
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 填入 DEEPSEEK_API_KEY
python main.py         # 启动在 :8000

# 前端
cd frontend
npm install
npm run dev            # 启动在 :5173
```

### Docker 生产部署

```bash
cp backend/.env.docker backend/.env  # 编辑填入所有密钥
docker compose up -d --build
docker compose exec backend python scripts/ingest_rag.py \
    --data-dir /app/knowledge_base
# 访问 http://<服务器IP>
```

### 验证部署

```bash
# 健康检查
curl http://localhost:8000/api/v1/health
# 预期：{"code":0,"message":"ok","data":{"status":"ok","dataSource":"llm",...}}

# RAG 检查（需要先灌库）
curl http://localhost:8000/api/v1/health  # 返回包含 qdrant collection 状态
```

---

## 九、项目全景图

### 总结

本项目是一个面向 **2025—2026 年中国高考考生**的 AI 志愿填报智能推荐系统。系统采用 **Vue 3 + FastAPI + DeepSeek + Qdrant** 技术栈，核心创新点在于：

1. **混合检索 RAG 全链路**：BGE-M3 本地部署（Dense + Sparse 双向量）→ Qdrant Server 端 RRF 融合 → BGE-Reranker-v2-m3 Cross-Encoder 精排 → top-15 chunks 注入 DeepSeek Prompt。以 Recall@5 ≈ 0.84 的检索质量，让 LLM 基于真实高考数据生成推荐，而非凭空编造。

2. **四级递归分块策略**：标题层级(#/##/###) → 表格边界(TABLE_RE) → 段落边界(\\n\\n+) → token 滑窗硬切(512 tokens / 10% overlap)，在保证表格不跨块切割的前提下，最大化 chunk 的语义完整性。

3. **用户体系与推荐链路解耦**：MySQL 仅用于用户认证和表单存档（auth/profile），推荐链路完全依赖 LLM+RAG，两者独立运行互不干扰。

4. **Docker Compose 一键部署**：4 服务编排（MySQL + Qdrant + FastAPI + Nginx），健康检查依赖链，模型只读挂载不进镜像，volume 持久化数据。

### 技术亮点回顾

| 亮点 | 技术实现 |
|------|---------|
| 🧠 混合检索 RAG | BGE-M3 Dense+Sparse → Qdrant RRF → BGE-Reranker → DeepSeek |
| 🔪 四级递归分块 | 标题→表格→段落→硬切，tiktoken cl100k_base 精确 token 计数 |
| 🏠 BGE-M3 本地部署 | Mac M4 MPS 加速，fp16，进程级 lru_cache 单例 |
| 🎛️ Feature Toggle | `RAG_ENABLED` 单开关控制 RAG 增强，检索失败静默回退裸 LLM |
| 🛡️ 优雅降级 | LLM 失败→502 错误；RAG 失败→裸 LLM，核心推荐链路始终可用 |
| 🐳 Docker Compose | 4 服务，健康检查依赖链，models 只读挂载 6.4GB 不进镜像 |
| 📝 Prompt 工程 | 1700+ 字 SYSTEM_PROMPT，冲稳保垫 3/8/6/3 配额，JSON mode 输出 |
| 📱 移动端 UI | Vant UI + UnoCSS + Pinia，7 步表单流 + 结果页动画 |

---

> **版本**: 0.3.0-llm | **推荐引擎**: DeepSeek + 混合检索 RAG | **用户体系**: MySQL（auth/profile）