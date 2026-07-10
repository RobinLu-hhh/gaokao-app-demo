# PRD · 高考志愿填报 RAG 检索增强接入方案（研发实施版）

**日期**：2026-07-10
**类型**：PRD / 研发实施文档
**版本**：v1.0（面向研发团队交付，可直接照做）
**参与成员**：主理人独立产出（团队协作通道故障，见附录 A）

---

## 📌 TL;DR

- **目标**：把 `高考志愿填报数据库/`（219 个 markdown 文件 / 838 KB / 25.6k 行）接入现有 FastAPI 后端，让 DeepSeek 生成 20 条冲稳保推荐时**先检索真实数据、再落笔**，消除位次/招生人数/扩招数据幻觉。
- **接入点唯一**：只改 `backend/app/services/llm_service.py::generate_recommendations`，在 `call_deepseek` 之前追加检索并把结果注入 `SYSTEM_PROMPT`。前端契约（`RecommendationRequest`/`RecommendationItem`）零改动。
- **技术栈完全沿用现有**：Python 3.11 + FastAPI + MySQL + httpx + loguru；不引入 LangChain / LlamaIndex 等框架。RAG 三件套自己实现：Chroma（嵌入式向量库）+ bge-m3（Embedding）+ jieba+rank_bm25（BM25）+ bge-reranker-v2-m3（可选 Reranker）。
- **数据入 repo**：从 L3 目录一次性拷贝到 `backend/data/gaokao_db/` 纳入 git，靠 `scripts/rag/build_index.py` 一键建索引到 `backend/data/rag_store/`。
- **交付路径**：分 3 个 PR 上线——PR1（索引 pipeline）→ PR2（检索模块 + 注入 LLM）→ PR3（评测集 + 灰度开关）。总工作量 8 人天。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 推荐方案 | Hybrid Retrieval（BM25 + 向量）+ Metadata 硬过滤 + 可选 Rerank → 结果注入 DeepSeek SYSTEM_PROMPT |
| 优先级 | P0 |
| 预期影响 | 20 条推荐中涉及的招生人数/位次/扩招引用真实数据；LLM 输出可追溯到 md 原文；后续可扩展问答场景 |
| 资源需求 | 后端 1 人 3 周（P0 8 人天 + P1 4 人天缓冲）；无需 GPU；Docker 镜像 +2.3G（bge-m3 模型层） |
| 风险等级 | 中（数据 2025/2026 混杂 → metadata `year` 硬过滤；模型体积 → 备选 bge-small-zh-v1.5 0.1G） |

---

## 0. 上下文与既有代码路径

### 0.1 现有推荐链路（本次改造的锚点）

```
前端 POST /api/v1/recommendations
    ↓
backend/app/api/recommendations.py::create_recommendations
    ↓ settings.data_source == "llm"
backend/app/services/llm_service.py::generate_recommendations(req)   ← 【本次唯一改造点】
    ↓
call_deepseek(req)  →  DeepSeek Chat Completions (JSON mode)
    ↓
to_recommendation_items(payload)  →  list[RecommendationItem]
    ↓
前端渲染 20 条冲稳保清单
```

### 0.2 现有 SYSTEM_PROMPT 已具备的约束

`llm_service.py` 的 `SYSTEM_PROMPT` 已经强约束了：
- 输出严格 JSON、`items` 数量恰好 20 条（reach=3 / match=8 / safety=6 / floor=3）
- `estimatedRank` 区间、`admissionProbability` 分档、`confidence` 四色
- `reason` 20-50 字，需体现学科评估/王牌/深造/就业

**问题**：LLM 生成 `reason` 时的"该校该专业具体优势"缺乏事实支撑，会自由发挥。RAG 就是补这块。

### 0.3 数据资产实测（Bash 统计）

| 目录 | 文件数 | 字节 | 说明 |
|------|-------|-----|------|
| `01_各省分数线/` | 2 | 19 KB | 31 省 2025/2026 分数线汇总 |
| `02_各省位次表/` | 4 | 30 KB | 一分一段表索引、位次对照 |
| `03_大学招生计划/` | 39 | 164 KB | 分省招生计划 + 985/211/双一流位次速查 |
| `04_专业招生详情/` | 173 | 615 KB | 985(39校) / 211(76校) / 双一流(22校) 每校 1 个 md |
| **合计** | **219** | **838 KB** | 25,629 行 |

结论：**数据量极小**，向量库嵌入式够，全量入内存也没问题。杀鸡不用牛刀是首要设计原则。

---

## 1. 产品目标（3 个正交目标）

1. **G1 · 事实锚定**：LLM 生成的每条推荐涉及的「招生人数、位次、分数线、扩招/缩招」必须能追溯到 md 原文段落。
2. **G2 · 契约稳定**：`/api/v1/recommendations` 请求响应结构（`RecommendationRequest` / `RecommendationItem`）**不改动**，RAG 是后端内部增强，前端 & 移动端零改动。
3. **G3 · 可运维**：一条命令重建索引；灰度开关可秒级回退（`RAG_ENABLED=false` 立即退化到当前 LLM 行为）；日志能看到"命中 N 条 chunks / 命中源文件列表"。

---

## 2. 用户故事（5 个场景）

| # | 用户 | 场景 | RAG 命中的数据源 | 效果 |
|---|------|------|----------------|------|
| U1 | 河北物理 620 分 / 3.2 万位次考生 | 生成 20 条推荐 | `河北_2026招生计划.md` + `2025年全国985各省录取位次速查表.md` | 冲的 3 条 985 引用真实录取位次区间 |
| U2 | 广东历史 590 分考生（意向经济类） | 生成 20 条推荐 | `广东_2026招生计划.md` + `中山大学_各专业招生人数.md` + `上海财经大学_各专业招生人数.md` | reason 里引用"中山大学 2026 扩招 XX 人" |
| U3 | 陕西物化生学生（意向电子信息） | 生成 20 条推荐 | `陕西_2026招生计划.md`（理扩文缩）+ `西安电子科技大学_各专业招生人数.md` | 稳的 8 条里出现西电，理由引用"5 院士班+扩招 400" |
| U4 | 河南物理 660 分（意向 985 冲刺） | 生成 20 条推荐 | `河南_2026招生计划.md` + `2025年985录取位次速查表.md` | 冲刺档不会给出根本够不到的清北，因为位次数据被喂给了 LLM |
| U5 | 江苏历史类 610 分（意向法学） | 生成 20 条推荐 | `江苏_2026招生计划.md` + `中国政法大学_各专业招生人数.md` + `东南大学_各专业招生人数.md` | 稳档命中华政/中政大等，reason 引用"法学全国第一" |

---

## 3. 用户研究洞察（简版）

> 团队 user-researcher 因框架错误未产出，此处为主理人常识推断，后续可回补真实调研。

- 用户对招生人数/录取位次这类硬数字容忍度极低，"编得像"比"编错"更糟。
- reason 里如果能出现「XX 大学 XX 专业 XXX 人」这类具体数字，信任感立刻上升。
- 用户不会审 200 字长回答，20-50 字 reason 里塞 1 个硬数据 + 1 个学科亮点是最佳配比。

## 4. 竞品对比（简版）

| 产品 | RAG 策略要点 | 借鉴 / 规避 |
|------|-------------|------------|
| 夸克高考、百度高考 | 大量结构化 SQL + LLM 摘要，几乎不用向量检索 | 数字类严格走 SQL，向量只做兜底描述类查询 |
| 掌上高考 / 圆梦志愿 | 规则引擎为主，LLM 加轻润色 | 冲稳保梯度不能全放给 LLM，需 rule + retrieval 兜底 |
| Dify / FastGPT | Hybrid 检索模板（BM25+向量+rerank） | 检索管道结构可复用 |
| LangChain-Chatchat | Chroma + bge-m3 本地私有部署 | 技术栈直接可参考 |
| 阿里百炼 RAG | 智能切分 + v4 embed + qwen3-rerank + 阈值 0.42 | Rerank 阈值和 chunk 粒度经验值可借鉴 |

**关键启示**：小体量结构化数据（本项目 <1MB），核心投入不在向量库选型，而在 **metadata schema + query 拆解**。

---

## 5. 数据依据（已实测）

### 5.1 数据切分策略（Chunking）

| 文件类型 | 切分方式 | 单 chunk 目标 | 特殊处理 |
|---------|---------|-------------|---------|
| 分省招生计划（39 份） | 按 `## H2` 章节切 | 400-1000 字符 | H2 上下文（学校名/省份）保留到 chunk 头 |
| 单校专业招生（173 份） | 按 `## H2`（各专业分组、各省分配） | 400-1200 字符 | 学校名前缀强制注入每 chunk |
| 分数线/位次汇总（6 份） | 表格保留整表 | 600-2000 字符 | Markdown 表格禁止拆行 |

**核心规则**：**Markdown 表格永远不切**——先用正则把表格块替换成占位符 → 按 header 切 → 恢复占位符。

### 5.2 Metadata Schema（每个 chunk 挂）

```python
{
  "source": "04_专业招生详情/2026/985高校各专业招生人数/中山大学_各专业招生人数.md",
  "year": 2026,                    # 硬过滤字段
  "province": "广东",               # 分省文件必填；跨省文件 None
  "school_name": "中山大学",         # 单校文件必填
  "school_tier": "985",            # 985/211/双一流/双非
  "doc_type": "专业详情",           # 分数线/位次表/招生计划/专业详情/选科要求/强基计划
  "subject_type": "物理",           # 物理/历史，从内容前 500 字启发式提取
  "heading_path": "## 一、总体数据 > ### 广东省内招生",
  "chunk_id": "sha256[:16]"        # 内容哈希，用于去重和增量
}
```

### 5.3 数据质量已知风险

1. **2025 vs 2026 混杂**：`03_大学招生计划/2025_实际录取/` 和 `03_大学招生计划/2026_招生计划/` 同时存在 → 检索时 `year=2026` 硬过滤，2025 只作为"历史参考"降权召回
2. **README 已标"待补充"**：部分省份位次数据 2025 参考值 → prompt 里明确"若数据陈旧，需在 reason 里注明"
3. **口径不一致**：有的 md 写"本科批"有的写"本科批+专项计划" → chunk 原文保留不做归一化，让 LLM 自己判断

---

## 6. 需求池（P0/P1/P2）

| 编号 | 需求 | 优先级 | 验收标准 | 工作量 |
|------|------|--------|---------|-------|
| R1 | md 数据同步进 repo：`backend/data/gaokao_db/`，nginx/git 追踪 | P0 | `ls` 能看到 219 个 md | 0.5 天 |
| R2 | `app/rag/` 模块骨架：`loader / splitter / metadata_extractor / embedder / vector_store / bm25_store / retriever / config` | P0 | 单测每个模块可独立跑通 | 3 天 |
| R3 | `scripts/rag/build_index.py`：全量索引一键跑 | P0 | `python -m scripts.rag.build_index` 输出 `chunks=800±, took=Xs`；`backend/data/rag_store/` 落盘 | 1 天 |
| R4 | `llm_service.generate_recommendations` 注入 RAG context | P0 | 前端契约不变；日志出现 `[rag] retrieved N chunks: [...]` | 1 天 |
| R5 | Query 构造模板 + prompt 引用规则 | P0 | LLM 输出 reason 中出现 `[1]` 编号；出处日志可对齐 | 0.5 天 |
| R6 | 灰度开关 `RAG_ENABLED` + 降级路径 | P0 | RAG 失败自动 fallback 到原 SYSTEM_PROMPT，不影响可用性 | 0.5 天 |
| R7 | 索引单测 + 端到端 smoke test | P0 | pytest 3 个 case 全绿 | 1 天 |
| R8 | 评测集 50 条 golden set + `scripts/rag/eval.py` | P1 | Recall@10、Faithfulness 报告可导出 | 2 天 |
| R9 | 可选 Reranker（bge-reranker-v2-m3） | P1 | 开关 `RAG_RERANK_ENABLED`；对比开关前后 Recall@5 | 1 天 |
| R10 | 增量索引：单 md 变更 → 单文件重索引 | P2 | `python -m scripts.rag.build_index --file xxx.md` | 1 天 |

**P0 合计**：**8 人天**（1.5 周单人开发）
**P1**：3 人天  |  **P2**：1 人天

---

## 7. 系统架构与关键流程

### 7.1 架构总览（本次改造只涉及 backend）

```
┌─────────────────────────────────────────────────────────────────┐
│                        Vue Frontend (unchanged)                  │
└────────────────────────────┬────────────────────────────────────┘
                             │ POST /api/v1/recommendations
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│  FastAPI Backend                                                 │
│                                                                  │
│  app/api/recommendations.py         (unchanged)                  │
│         │                                                        │
│         ▼                                                        │
│  app/services/llm_service.py        (改造点)                     │
│         │                                                        │
│         │  ┌────────────────────────────────┐                    │
│         ├─▶│  build_rag_queries(req)        │  RAG 分支          │
│         │  │  (3 条子查询)                   │  RAG_ENABLED=true │
│         │  └────────────┬───────────────────┘                    │
│         │               ▼                                        │
│         │  ┌────────────────────────────────┐                    │
│         │  │  app/rag/retriever.py          │                    │
│         │  │  hybrid_retrieve(query, filter)│                    │
│         │  └──────┬────────────┬────────────┘                    │
│         │         │            │                                 │
│         │         ▼            ▼                                 │
│         │  ┌───────────┐ ┌──────────────┐                        │
│         │  │ vector_   │ │ bm25_        │                        │
│         │  │  store    │ │  store       │                        │
│         │  │ (Chroma)  │ │ (rank_bm25)  │                        │
│         │  └─────┬─────┘ └──────┬───────┘                        │
│         │        └──────┬───────┘                                │
│         │               ▼                                        │
│         │  ┌────────────────────────────────┐                    │
│         │  │  RRF fusion → (optional rerank)│                    │
│         │  └────────────┬───────────────────┘                    │
│         │               ▼                                        │
│         │  ┌────────────────────────────────┐                    │
│         │  │  context_builder → 拼装 markdown │                    │
│         │  └────────────┬───────────────────┘                    │
│         │               │                                        │
│         ▼               ▼                                        │
│  call_deepseek(sys=SYSTEM_PROMPT+context, user=user_prompt)      │
│         │                                                        │
│         ▼                                                        │
│  DeepSeek JSON mode → to_recommendation_items → 20 条            │
└─────────────────────────────────────────────────────────────────┘

              Offline Indexing:
              scripts/rag/build_index.py
                     │
                     ▼
              backend/data/gaokao_db/ (219 md) → chunks
                     │
                     ├─▶ Chroma (backend/data/rag_store/chroma/)
                     └─▶ BM25 pickle (backend/data/rag_store/bm25.pkl)
```

### 7.2 关键流程：请求处理时序

```
1. POST /recommendations {province:河北, score:620, rank:32000, primary:物理, majors:[电子信息], ...}
2. llm_service.generate_recommendations(req)
     │
3.   if RAG_ENABLED:
       queries = build_rag_queries(req)
         ├─ Q1: "河北 2026 招生计划 分数线 位次"
         ├─ Q2: "电子信息 985 211 优势院校 王牌专业"
         └─ Q3: "物理 化学 电子信息 选科要求"
     │
4.   for q in queries:
       chunks = await hybrid_retrieve(q, filters={"year": 2026}, k_final=4)
     │
5.   merged = dedupe_by_chunk_id(all_chunks)[:10]      # 全局去重+截断
6.   context_md = build_context_block(merged)          # 拼成 markdown 参考资料
7.   system_prompt = SYSTEM_PROMPT + "\n\n" + context_md
     │
8.   call_deepseek(system=system_prompt, user=build_user_prompt(req))
9.   → 解析 JSON → 20 条 RecommendationItem
10.  返回前端（契约完全一致）
```

**降级路径**：任何 RAG 环节抛异常 → `logger.warning("[rag] degraded: %s", e)` → 直接用原 `SYSTEM_PROMPT` 走 `call_deepseek`，与当前生产行为完全一致。

---

## 8. 详细实现（研发照做即可）

### 8.1 目录树（新增/改造）

```
backend/
├── app/
│   ├── rag/                              # 【新增】RAG 全部逻辑
│   │   ├── __init__.py
│   │   ├── config.py                     # RAG 配置（模型、路径、K 值）
│   │   ├── loader.py                     # md 遍历加载
│   │   ├── metadata_extractor.py         # 从路径/文件名/正文抽 metadata
│   │   ├── splitter.py                   # Markdown 切分（保护表格）
│   │   ├── embedder.py                   # sentence-transformers bge-m3 封装
│   │   ├── vector_store.py               # Chroma 客户端
│   │   ├── bm25_store.py                 # rank_bm25 + jieba
│   │   ├── reranker.py                   # bge-reranker-v2-m3（P1 可选）
│   │   ├── retriever.py                  # hybrid_retrieve 主入口
│   │   ├── context_builder.py            # 拼装给 LLM 的 markdown 参考资料
│   │   └── query_builder.py              # 从 RecommendationRequest 生成 3 条 query
│   ├── services/
│   │   └── llm_service.py                # 【改造】注入 RAG context
│   └── config.py                         # 【改造】增加 RAG_ENABLED 等字段
├── data/                                 # 【新增】不提交向量索引，只提交 md
│   ├── gaokao_db/                        # 【新增·纳入 git】从 L3 拷贝
│   │   ├── README.md
│   │   ├── 01_各省分数线/
│   │   ├── 02_各省位次表/
│   │   ├── 03_大学招生计划/
│   │   └── 04_专业招生详情/
│   └── rag_store/                        # 【新增·加入 .gitignore】索引产物
│       ├── chroma/                       # Chroma persist 目录
│       └── bm25.pkl                      # BM25 序列化
├── scripts/
│   └── rag/                              # 【新增】
│       ├── __init__.py
│       ├── build_index.py                # 全量索引 CLI
│       ├── query_debug.py                # 交互式检索调试
│       └── eval.py                       # 评测集运行器（P1）
├── tests/
│   └── rag/                              # 【新增】
│       ├── test_metadata.py
│       ├── test_splitter.py
│       └── test_retriever_smoke.py
├── requirements.txt                      # 【改造】追加 RAG 依赖
├── .env.example                          # 【改造】新增 RAG_* 配置项
├── Dockerfile                            # 【改造】预下载模型
└── main.py                               # 无改动
```

`.gitignore` 追加：
```
backend/data/rag_store/
```

### 8.2 依赖增量（`backend/requirements.txt` 追加）

```txt
# === 阶段5: RAG 检索 ===
chromadb==0.5.20                 # 嵌入式向量库，纯 python，无独立服务
sentence-transformers==3.3.1     # bge-m3 embedding
FlagEmbedding==1.3.3             # bge-reranker-v2-m3（P1 可选）
rank-bm25==0.2.2                 # BM25 稀疏检索
jieba==0.42.1                    # 中文分词
```

**不引入 LangChain / LlamaIndex**——三件事都可以自己写，避免依赖膨胀和版本坑。

### 8.3 环境变量增量（`backend/.env.example` 追加）

```dotenv
# ---- RAG 配置 ----
RAG_ENABLED=true                                       # 总开关（false 时完全走原逻辑）
RAG_SOURCE_DIR=./data/gaokao_db                        # md 源目录（相对 backend/）
RAG_STORE_DIR=./data/rag_store                         # 索引持久化目录
RAG_EMBEDDING_MODEL=BAAI/bge-m3                        # 或 BAAI/bge-small-zh-v1.5（体积小）
RAG_EMBEDDING_DEVICE=cpu                               # cpu / cuda
RAG_RERANK_ENABLED=false                               # P1 才开
RAG_RERANKER_MODEL=BAAI/bge-reranker-v2-m3
RAG_TOP_K_RECALL=30                                    # 初步召回
RAG_TOP_K_CONTEXT=8                                    # 送给 LLM 的最终 chunk 数
RAG_MIN_SCORE=0.25                                     # 相关度阈值（RRF 分数）
RAG_MAX_CONTEXT_CHARS=6000                             # context 字符预算（约 3k tokens）
```

### 8.4 `backend/app/config.py` 改造

```python
# 在 Settings dataclass 追加：
    # ---- RAG 配置 ----
    rag_enabled: bool = os.getenv("RAG_ENABLED", "false").lower() in ("1", "true", "yes")
    rag_source_dir: str = os.getenv("RAG_SOURCE_DIR", "./data/gaokao_db")
    rag_store_dir: str = os.getenv("RAG_STORE_DIR", "./data/rag_store")
    rag_embedding_model: str = os.getenv("RAG_EMBEDDING_MODEL", "BAAI/bge-m3")
    rag_embedding_device: str = os.getenv("RAG_EMBEDDING_DEVICE", "cpu")
    rag_rerank_enabled: bool = os.getenv("RAG_RERANK_ENABLED", "false").lower() in ("1", "true", "yes")
    rag_reranker_model: str = os.getenv("RAG_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
    rag_top_k_recall: int = int(os.getenv("RAG_TOP_K_RECALL", "30"))
    rag_top_k_context: int = int(os.getenv("RAG_TOP_K_CONTEXT", "8"))
    rag_min_score: float = float(os.getenv("RAG_MIN_SCORE", "0.25"))
    rag_max_context_chars: int = int(os.getenv("RAG_MAX_CONTEXT_CHARS", "6000"))
```

### 8.5 `app/rag/config.py`

```python
"""RAG 子模块的配置聚合（从全局 settings 派生，方便单测 mock）"""
from __future__ import annotations
from pathlib import Path
from app.config import settings

class RagConfig:
    enabled = settings.rag_enabled
    source_dir = Path(settings.rag_source_dir)
    store_dir = Path(settings.rag_store_dir)
    chroma_dir = store_dir / "chroma"
    bm25_path = store_dir / "bm25.pkl"

    embedding_model = settings.rag_embedding_model
    embedding_device = settings.rag_embedding_device
    rerank_enabled = settings.rag_rerank_enabled
    reranker_model = settings.rag_reranker_model

    top_k_recall = settings.rag_top_k_recall
    top_k_context = settings.rag_top_k_context
    min_score = settings.rag_min_score
    max_context_chars = settings.rag_max_context_chars

    collection_name = "gaokao_docs"

rag_cfg = RagConfig()
```

### 8.6 `app/rag/loader.py`

```python
"""遍历源目录 → 生成 (raw_text, initial_metadata) 迭代器"""
from __future__ import annotations
from pathlib import Path
from typing import Iterator
from app.rag.metadata_extractor import extract_metadata

def iter_markdown_files(root: Path) -> Iterator[tuple[str, dict]]:
    if not root.exists():
        raise FileNotFoundError(f"RAG 源目录不存在: {root}")
    for md in sorted(root.rglob("*.md")):
        # 跳过隐藏文件、README（作为总索引不入 RAG）
        if md.name.startswith(".") or md.name == "README.md":
            continue
        text = md.read_text(encoding="utf-8")
        meta = extract_metadata(md, text, root)
        yield text, meta
```

### 8.7 `app/rag/metadata_extractor.py`（关键，决定过滤精度）

```python
"""从路径/文件名/正文头部提取 metadata。原则：宁缺勿滥。"""
from __future__ import annotations
import re
from pathlib import Path

PROVINCES = [
    "北京","天津","上海","重庆","河北","河南","山东","山西","陕西","甘肃",
    "青海","宁夏","新疆","西藏","内蒙古","辽宁","吉林","黑龙江","江苏",
    "浙江","安徽","福建","江西","湖北","湖南","广东","广西","海南","四川",
    "贵州","云南",
]

DIR_DOC_TYPE = {
    "01_各省分数线": "分数线",
    "02_各省位次表": "位次表",
    "03_大学招生计划": "招生计划",
    "04_专业招生详情": "专业详情",
}

TIER_PATTERNS = [
    ("985", "985"),
    ("211", "211"),
    ("双一流", "双一流"),
    ("双非", "双非"),
]

def extract_metadata(path: Path, text: str, root: Path) -> dict:
    rel = path.relative_to(root)
    meta: dict = {
        "source": str(rel),
        "year": None,
        "province": None,
        "school_name": None,
        "school_tier": None,
        "doc_type": None,
        "subject_type": None,
    }

    # ---- doc_type：靠一级目录 ----
    for seg in rel.parts:
        if seg in DIR_DOC_TYPE:
            meta["doc_type"] = DIR_DOC_TYPE[seg]
            break

    # ---- year：路径任意段含 2025/2026 ----
    m = re.search(r"(2025|2026)", str(rel))
    if m:
        meta["year"] = int(m.group(1))

    # ---- school_tier：路径段包含关键字 ----
    for seg in rel.parts:
        for kw, tier in TIER_PATTERNS:
            if kw in seg:
                meta["school_tier"] = tier
                break
        if meta["school_tier"]:
            break

    # ---- province：文件名前缀 ----
    fname = path.stem
    for p in PROVINCES:
        if fname.startswith(p + "_") or fname.startswith(p + "2"):
            meta["province"] = p
            break

    # ---- school_name：常见后缀 ----
    if "_各专业招生人数" in fname:
        meta["school_name"] = fname.replace("_各专业招生人数", "")
    elif fname.endswith("_招生计划") and not meta["province"]:
        meta["school_name"] = fname.replace("_招生计划", "")

    # ---- subject_type：正文前 500 字启发式 ----
    head = text[:500]
    if "物理类" in head or "物理组" in head:
        meta["subject_type"] = "物理"
    elif "历史类" in head or "历史组" in head:
        meta["subject_type"] = "历史"

    return meta
```

### 8.8 `app/rag/splitter.py`（表格保护是关键）

```python
"""Markdown 切分：H2/H3 分块，表格永不拆分。"""
from __future__ import annotations
import hashlib
import re
from dataclasses import dataclass

MIN_CHARS = 200
MAX_CHARS = 1200
TARGET_CHARS = 800

# 匹配连续的 markdown 表格块（含表头分隔 |---|）
_TABLE_RE = re.compile(
    r"(^\|[^\n]+\|\n\|[\-\:\| ]+\|\n(?:\|[^\n]+\|\n?)+)",
    re.MULTILINE,
)
_H2_RE = re.compile(r"^(##[^#].*)$", re.MULTILINE)
_H3_RE = re.compile(r"^(###[^#].*)$", re.MULTILINE)

@dataclass
class Chunk:
    content: str
    metadata: dict

def split_markdown(text: str, base_meta: dict) -> list[Chunk]:
    # 1. 暂存表格块（用占位符）
    tables: list[str] = []
    def _stash(m):
        tables.append(m.group(1))
        return f"\n<<<TBL_{len(tables)-1}>>>\n"
    stashed = _TABLE_RE.sub(_stash, text)

    # 2. 按 H2 主切分
    sections = _split_by_pattern(stashed, _H2_RE)
    chunks: list[Chunk] = []
    for sec_title, sec_body in sections:
        combined = f"{sec_title}\n{sec_body}".strip()
        # 3. 恢复表格
        for i, tbl in enumerate(tables):
            combined = combined.replace(f"<<<TBL_{i}>>>", tbl)

        # 4. 超长再按 H3 切
        if len(combined) <= MAX_CHARS:
            chunks.append(_mk_chunk(combined, base_meta, sec_title))
        else:
            sub_sections = _split_by_pattern(combined, _H3_RE)
            buf = ""
            for h3_title, h3_body in sub_sections:
                piece = f"{h3_title}\n{h3_body}".strip() if h3_title else h3_body
                if len(buf) + len(piece) > TARGET_CHARS and len(buf) >= MIN_CHARS:
                    chunks.append(_mk_chunk(buf, base_meta, sec_title))
                    buf = piece
                else:
                    buf = f"{buf}\n\n{piece}".strip() if buf else piece
            if buf:
                chunks.append(_mk_chunk(buf, base_meta, sec_title))
    return chunks


def _split_by_pattern(text: str, pattern: re.Pattern) -> list[tuple[str, str]]:
    """按标题正则切，返回 [(title, body), ...]，body 不含 title 自身。"""
    matches = list(pattern.finditer(text))
    if not matches:
        return [("", text)]
    out = []
    # 首段（无标题）
    if matches[0].start() > 0:
        first_body = text[:matches[0].start()].strip()
        if first_body:
            out.append(("", first_body))
    for i, m in enumerate(matches):
        title = m.group(1)
        body_start = m.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[body_start:body_end].strip()
        out.append((title, body))
    return out


def _mk_chunk(content: str, base_meta: dict, heading: str) -> Chunk:
    meta = {**base_meta, "heading_path": heading[:120]}
    meta["chunk_id"] = hashlib.sha256(
        f"{base_meta.get('source','')}|{heading}|{content[:200]}".encode()
    ).hexdigest()[:16]
    return Chunk(content=content, metadata=meta)
```

### 8.9 `app/rag/embedder.py`

```python
"""bge-m3 embedding 封装，单例 + 归一化。"""
from __future__ import annotations
from functools import lru_cache
from sentence_transformers import SentenceTransformer
from app.rag.config import rag_cfg

@lru_cache(maxsize=1)
def get_embedder() -> SentenceTransformer:
    return SentenceTransformer(
        rag_cfg.embedding_model,
        device=rag_cfg.embedding_device,
        trust_remote_code=True,
    )

def embed_documents(texts: list[str], batch_size: int = 32) -> list[list[float]]:
    m = get_embedder()
    vecs = m.encode(
        texts, batch_size=batch_size,
        normalize_embeddings=True, show_progress_bar=False,
    )
    return vecs.tolist()

def embed_query(text: str) -> list[float]:
    return embed_documents([text])[0]
```

### 8.10 `app/rag/vector_store.py`

```python
"""Chroma 嵌入式向量库封装。"""
from __future__ import annotations
from functools import lru_cache
import chromadb
from chromadb.config import Settings
from app.rag.config import rag_cfg
from app.rag.splitter import Chunk

@lru_cache(maxsize=1)
def _client():
    rag_cfg.chroma_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(
        path=str(rag_cfg.chroma_dir),
        settings=Settings(anonymized_telemetry=False),
    )

def get_collection():
    return _client().get_or_create_collection(
        name=rag_cfg.collection_name,
        metadata={"hnsw:space": "cosine"},
    )

def _flatten_meta(m: dict) -> dict:
    """Chroma metadata 不支持 None/list，扁平化。"""
    out = {}
    for k, v in m.items():
        if v is None:
            continue
        if isinstance(v, list):
            out[k] = "|".join(map(str, v))
        else:
            out[k] = v
    return out

def upsert_chunks(chunks: list[Chunk], embeddings: list[list[float]]):
    col = get_collection()
    col.upsert(
        ids=[c.metadata["chunk_id"] for c in chunks],
        embeddings=embeddings,
        documents=[c.content for c in chunks],
        metadatas=[_flatten_meta(c.metadata) for c in chunks],
    )

def query(query_emb: list[float], k: int, where: dict | None = None):
    col = get_collection()
    # Chroma where 语法：{"year": 2026} 或 {"$and": [...]}
    res = col.query(
        query_embeddings=[query_emb],
        n_results=k,
        where=_normalize_where(where),
    )
    hits = []
    for i in range(len(res["ids"][0])):
        hits.append({
            "chunk_id": res["ids"][0][i],
            "content": res["documents"][0][i],
            "metadata": res["metadatas"][0][i],
            "distance": res["distances"][0][i],
        })
    return hits

def _normalize_where(where: dict | None) -> dict | None:
    if not where:
        return None
    where = {k: v for k, v in where.items() if v is not None}
    if not where:
        return None
    if len(where) == 1:
        return where
    return {"$and": [{k: v} for k, v in where.items()]}
```

### 8.11 `app/rag/bm25_store.py`

```python
"""jieba 分词 + rank_bm25 稀疏检索。"""
from __future__ import annotations
import pickle
from pathlib import Path
import jieba
from rank_bm25 import BM25Okapi
from app.rag.config import rag_cfg
from app.rag.splitter import Chunk

def _tokenize(text: str) -> list[str]:
    return [t for t in jieba.lcut(text) if t.strip()]

class BM25Store:
    def __init__(self):
        self.bm25: BM25Okapi | None = None
        self.chunks: list[Chunk] = []

    def build(self, chunks: list[Chunk]):
        tokenized = [_tokenize(c.content) for c in chunks]
        self.bm25 = BM25Okapi(tokenized)
        self.chunks = chunks

    def save(self, path: Path = None):
        path = path or rag_cfg.bm25_path
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({"bm25": self.bm25, "chunks": self.chunks}, f)

    @classmethod
    def load(cls, path: Path = None) -> "BM25Store":
        path = path or rag_cfg.bm25_path
        with open(path, "rb") as f:
            data = pickle.load(f)
        s = cls()
        s.bm25 = data["bm25"]
        s.chunks = data["chunks"]
        return s

    def query(self, q: str, k: int, where: dict | None = None) -> list[dict]:
        scores = self.bm25.get_scores(_tokenize(q))
        idxs = sorted(range(len(scores)), key=lambda i: -scores[i])
        out = []
        for i in idxs:
            if scores[i] <= 0:
                break
            c = self.chunks[i]
            if where and not _match_where(c.metadata, where):
                continue
            out.append({
                "chunk_id": c.metadata["chunk_id"],
                "content": c.content,
                "metadata": c.metadata,
                "score": float(scores[i]),
            })
            if len(out) >= k:
                break
        return out

def _match_where(meta: dict, where: dict) -> bool:
    for k, v in where.items():
        if v is None:
            continue
        if meta.get(k) != v:
            return False
    return True

# 单例
_store: BM25Store | None = None

def get_store() -> BM25Store:
    global _store
    if _store is None:
        _store = BM25Store.load()
    return _store
```

### 8.12 `app/rag/retriever.py`（核心：Hybrid + RRF）

```python
"""Hybrid Retrieval：向量+BM25 → RRF 融合 → (可选) rerank → 阈值过滤"""
from __future__ import annotations
import logging
from dataclasses import dataclass
from app.rag.config import rag_cfg
from app.rag.embedder import embed_query
from app.rag import vector_store, bm25_store

logger = logging.getLogger(__name__)

@dataclass
class RetrievedChunk:
    chunk_id: str
    content: str
    metadata: dict
    score: float           # RRF 融合分数

def hybrid_retrieve(
    query: str,
    filters: dict | None = None,
    k_recall: int | None = None,
    k_final: int | None = None,
) -> list[RetrievedChunk]:
    k_recall = k_recall or rag_cfg.top_k_recall
    k_final = k_final or rag_cfg.top_k_context

    # 1) 向量召回
    try:
        q_emb = embed_query(query)
        vec_hits = vector_store.query(q_emb, k=k_recall, where=filters)
    except Exception as e:
        logger.warning("[rag] vector query failed: %s", e)
        vec_hits = []

    # 2) BM25 召回
    try:
        bm25_hits = bm25_store.get_store().query(query, k=k_recall, where=filters)
    except Exception as e:
        logger.warning("[rag] bm25 query failed: %s", e)
        bm25_hits = []

    # 3) RRF 融合（k=60 经验值）
    merged = _rrf_fuse(vec_hits, bm25_hits, k=60)

    # 4) 可选 rerank
    if rag_cfg.rerank_enabled and merged:
        from app.rag.reranker import rerank
        merged = rerank(query, merged[:k_recall])

    # 5) 阈值过滤 + 截断
    results = [c for c in merged if c.score >= rag_cfg.min_score][:k_final]
    logger.info("[rag] query=%r vec=%d bm25=%d final=%d sources=%s",
                query, len(vec_hits), len(bm25_hits), len(results),
                [c.metadata.get("source") for c in results])
    return results


def _rrf_fuse(vec_hits: list[dict], bm25_hits: list[dict], k: int) -> list[RetrievedChunk]:
    """Reciprocal Rank Fusion: score = sum(1/(k+rank_i))"""
    payloads: dict[str, dict] = {}
    scores: dict[str, float] = {}

    for rank, h in enumerate(vec_hits):
        cid = h["chunk_id"]
        scores[cid] = scores.get(cid, 0) + 1.0 / (k + rank + 1)
        payloads[cid] = h

    for rank, h in enumerate(bm25_hits):
        cid = h["chunk_id"]
        scores[cid] = scores.get(cid, 0) + 1.0 / (k + rank + 1)
        payloads.setdefault(cid, h)

    out = [
        RetrievedChunk(
            chunk_id=cid,
            content=payloads[cid]["content"],
            metadata=payloads[cid]["metadata"],
            score=s,
        )
        for cid, s in scores.items()
    ]
    out.sort(key=lambda x: -x.score)
    return out
```

### 8.13 `app/rag/query_builder.py`（从表单生成 3 条 query）

```python
"""从 RecommendationRequest 生成 3 条覆盖不同维度的检索 query。"""
from __future__ import annotations
from app.schemas import RecommendationRequest

def build_rag_queries(req: RecommendationRequest) -> list[tuple[str, dict]]:
    """返回 [(query_text, filters), ...] —— filters 会作为 metadata 硬过滤。"""
    queries: list[tuple[str, dict]] = []

    # Q1：省份维度招生计划（分数线/位次/扩招）
    q1 = f"{req.province} 2026 招生计划 分数线 位次 扩招"
    queries.append((q1, {"year": 2026, "province": req.province}))

    # Q2：目标专业 × 学校层次的院校对比
    majors_txt = " ".join(req.majors[:3]) if req.majors else "热门专业"
    tier_txt = " ".join(req.school_types[:2]) if req.school_types else "985 211"
    q2 = f"{majors_txt} {tier_txt} 优势院校 王牌专业 学科评估"
    queries.append((q2, {"year": 2026}))

    # Q3：选科组合 × 目标专业
    secondary = " ".join(req.secondary_subjects) if req.secondary_subjects else ""
    q3 = f"选科 {req.primary_subject} {secondary} {majors_txt} 专业要求"
    queries.append((q3, {"year": 2026}))

    return queries
```

### 8.14 `app/rag/context_builder.py`

```python
"""把检索到的 chunks 拼成给 LLM 的 markdown 参考资料段。"""
from __future__ import annotations
from app.rag.config import rag_cfg
from app.rag.retriever import RetrievedChunk

_HEADER = """## 参考资料（严格遵守，不得编造未出现在下方的数据）

以下是从高考数据库中检索到的与本次推荐相关的原文段落。生成 20 条推荐时：
- reason 中涉及的招生人数、位次、扩招/缩招、王牌专业等硬信息，必须来自下方 [N] 编号的资料
- 若某个候选学校/专业在下方资料中未出现，允许基于通用常识生成 reason，但不得虚构具体数字
- 每条 reason 若引用了下方资料，请在句尾追加 `[N]` 编号（N 为下方资料编号）
"""

def build_context(chunks: list[RetrievedChunk], budget: int | None = None) -> str:
    """拼成 markdown。返回空串代表检索为空/被跳过。"""
    if not chunks:
        return ""
    budget = budget or rag_cfg.max_context_chars
    blocks = [_HEADER, ""]
    used = len(_HEADER)
    for i, c in enumerate(chunks, 1):
        m = c.metadata
        head = (
            f"### [{i}] 出处：{m.get('source','?')} "
            f"(year={m.get('year','?')}, tier={m.get('school_tier','-')}, "
            f"province={m.get('province','-')})"
        )
        body = c.content.strip()
        est = len(head) + len(body) + 4
        if used + est > budget:
            break
        blocks.append(head)
        blocks.append(body)
        blocks.append("")
        used += est
    return "\n".join(blocks)


def build_source_index(chunks: list[RetrievedChunk]) -> list[dict]:
    """给日志/调试用：返回带编号的来源清单。"""
    return [
        {"index": i, "source": c.metadata.get("source"),
         "chunk_id": c.chunk_id, "score": round(c.score, 4)}
        for i, c in enumerate(chunks, 1)
    ]
```

### 8.15 `app/services/llm_service.py` 改造点

**核心 diff**（在 `generate_recommendations` 内、`call_deepseek` 之前）：

```python
# 新增 import
from app.config import settings
from app.rag.query_builder import build_rag_queries
from app.rag.retriever import hybrid_retrieve, RetrievedChunk
from app.rag.context_builder import build_context, build_source_index

async def generate_recommendations(req: RecommendationRequest) -> list[RecommendationItem]:
    # ---- 【新增】RAG 检索 ----
    rag_context = ""
    if settings.rag_enabled:
        try:
            all_chunks: list[RetrievedChunk] = []
            for q, filters in build_rag_queries(req):
                all_chunks.extend(hybrid_retrieve(q, filters=filters, k_final=4))
            # 全局按 chunk_id 去重，保留首个出现
            seen: set[str] = set()
            uniq: list[RetrievedChunk] = []
            for c in all_chunks:
                if c.chunk_id in seen:
                    continue
                seen.add(c.chunk_id)
                uniq.append(c)
            # 按 score 降序取 top_k_context
            uniq.sort(key=lambda x: -x.score)
            uniq = uniq[: settings.rag_top_k_context]
            rag_context = build_context(uniq)
            logger.info("[rag] context built: %d chunks, sources=%s",
                        len(uniq), build_source_index(uniq))
        except Exception as e:
            logger.warning("[rag] retrieve failed, degrade to no-RAG: %s", e)
            rag_context = ""

    # ---- 调 LLM（把 rag_context 追加进 system）----
    payload = await call_deepseek(req, extra_system=rag_context)
    return to_recommendation_items(payload)


# call_deepseek 签名微调，接受一个可选的追加 system
async def call_deepseek(req: RecommendationRequest, extra_system: str = "") -> dict:
    ...
    system = SYSTEM_PROMPT + (("\n\n" + extra_system) if extra_system else "")
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": build_user_prompt(req)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
        "max_tokens": 4000,
    }
    ...
```

### 8.16 `scripts/rag/build_index.py`（一键全量索引）

```python
"""全量重建 RAG 索引。
用法（在 backend/ 下）：
    python -m scripts.rag.build_index
    python -m scripts.rag.build_index --source ./data/gaokao_db --clean
"""
from __future__ import annotations
import argparse
import shutil
import time
from pathlib import Path

from app.rag.config import rag_cfg
from app.rag.loader import iter_markdown_files
from app.rag.splitter import split_markdown, Chunk
from app.rag.embedder import embed_documents
from app.rag.vector_store import upsert_chunks, get_collection
from app.rag.bm25_store import BM25Store

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=str(rag_cfg.source_dir))
    ap.add_argument("--clean", action="store_true", help="重建前清空索引目录")
    ap.add_argument("--batch", type=int, default=32, help="向量化 batch size")
    args = ap.parse_args()

    src = Path(args.source)
    t0 = time.time()

    if args.clean and rag_cfg.store_dir.exists():
        print(f"[clean] removing {rag_cfg.store_dir}")
        shutil.rmtree(rag_cfg.store_dir)

    # 1. Load + Split
    print(f"[load] scanning {src}")
    all_chunks: list[Chunk] = []
    file_count = 0
    for text, meta in iter_markdown_files(src):
        file_count += 1
        all_chunks.extend(split_markdown(text, meta))
    print(f"[split] files={file_count} chunks={len(all_chunks)}")

    if not all_chunks:
        raise RuntimeError("no chunks produced; check source directory")

    # 2. Embed + upsert to Chroma
    print(f"[embed] model={rag_cfg.embedding_model} device={rag_cfg.embedding_device}")
    for i in range(0, len(all_chunks), args.batch):
        batch = all_chunks[i:i + args.batch]
        embs = embed_documents([c.content for c in batch])
        upsert_chunks(batch, embs)
        print(f"  vector upsert {i + len(batch)}/{len(all_chunks)}")

    # 3. BM25
    print("[bm25] building index")
    bm25 = BM25Store()
    bm25.build(all_chunks)
    bm25.save()

    # 4. 校验
    col = get_collection()
    print(f"[done] chroma_count={col.count()} bm25_chunks={len(bm25.chunks)} took={time.time()-t0:.1f}s")

if __name__ == "__main__":
    main()
```

### 8.17 `scripts/rag/query_debug.py`（研发本地调试用）

```python
"""交互式检索测试。用法：python -m scripts.rag.query_debug"""
from app.rag.retriever import hybrid_retrieve

def main():
    print("输入检索 query，Ctrl-C 退出")
    while True:
        try:
            q = input("\n> ").strip()
            if not q:
                continue
            hits = hybrid_retrieve(q, filters={"year": 2026}, k_final=5)
            for i, c in enumerate(hits, 1):
                print(f"\n[{i}] score={c.score:.4f} src={c.metadata.get('source')}")
                print(c.content[:300].replace("\n", " "))
        except KeyboardInterrupt:
            break

if __name__ == "__main__":
    main()
```

### 8.18 Dockerfile 改造（预下载模型到镜像层）

在现有 `backend/Dockerfile` 里追加：

```dockerfile
# 在 pip install requirements 之后
RUN python -c "\
from sentence_transformers import SentenceTransformer; \
SentenceTransformer('BAAI/bge-m3', trust_remote_code=True); \
import jieba; jieba.initialize(); \
print('models pre-downloaded')"

# 【首次构建】索引数据：从 build context 拷入 md，构建索引落入镜像
COPY data/gaokao_db /app/data/gaokao_db
RUN python -m scripts.rag.build_index --clean || echo "index build skipped"
```

> ⚠️ 首次镜像构建约 15-30 分钟（含模型下载 2.3G）。建议 CI 用带缓存的 base image。

### 8.19 docker-compose.yml 追加

```yaml
backend:
  # ... 现有 environment 追加：
  environment:
    RAG_ENABLED: ${RAG_ENABLED:-true}
    RAG_SOURCE_DIR: /app/data/gaokao_db
    RAG_STORE_DIR: /app/data/rag_store
    RAG_EMBEDDING_MODEL: ${RAG_EMBEDDING_MODEL:-BAAI/bge-m3}
    RAG_EMBEDDING_DEVICE: cpu
    RAG_TOP_K_CONTEXT: ${RAG_TOP_K_CONTEXT:-8}
  volumes:
    - rag_store:/app/data/rag_store    # 持久化索引，避免重启重建

volumes:
  mysql_data:
    driver: local
  rag_store:                            # 【新增】
    driver: local
```

---

## 9. 关键流程图（供架构评审 & 面试讲解）

### 9.1 Chunking 保护表格的核心逻辑

```
原始 md：
  ## 一、总体数据
  广东 2026 招生 XX 万...
  | 学校 | 人数 |
  |------|-----|
  | 中大 | 7945 |
  | 华工 | 6600 |
  更多描述文字...

  ↓ Step 1: 表格 stash
  ## 一、总体数据
  广东 2026 招生 XX 万...
  <<<TBL_0>>>
  更多描述文字...

  ↓ Step 2: 按 H2 切
  section = ("## 一、总体数据", "广东 2026...\n<<<TBL_0>>>\n更多描述文字...")

  ↓ Step 3: 表格 restore
  ## 一、总体数据
  广东 2026 招生 XX 万...
  | 学校 | 人数 |
  |------|-----|
  | 中大 | 7945 |
  | 华工 | 6600 |
  更多描述文字...

  ↓ 若 >MAX_CHARS 则按 H3 二次切；表格永远整体
```

### 9.2 RRF 融合示意

```
向量召回 Top-30       BM25 召回 Top-30
─────────────────    ─────────────────
1. chunk_A (0.92) ─┐  1. chunk_C (12.4) ─┐
2. chunk_B (0.88)  │  2. chunk_A (10.1)  │
3. chunk_C (0.85)  │  3. chunk_D (8.7)   │
4. chunk_D (0.80)  │  4. chunk_F (7.2)   │
...                │  ...                │
                   │                     │
                   ▼                     ▼
              RRF Fusion (k=60)
              score = Σ 1/(60+rank_i)
                   │
                   ▼
         chunk_A: 1/61 + 1/62 = 0.0326 ★
         chunk_C: 1/63 + 1/61 = 0.0323
         chunk_B: 1/62       = 0.0161
         chunk_D: 1/63 + 1/63 = 0.0317
         ...
                   │
                   ▼
        (optional) bge-reranker Top-8
                   │
                   ▼
              min_score 过滤
                   │
                   ▼
            Top-K context chunks
```

### 9.3 Prompt 拼装示意（发给 DeepSeek 的最终 system）

```
[原有 SYSTEM_PROMPT，含冲稳保数量、JSON 约束、字段规范...]

## 参考资料（严格遵守，不得编造未出现在下方的数据）

以下是从高考数据库中检索到的与本次推荐相关的原文段落。生成 20 条推荐时：
- reason 中涉及的招生人数、位次、扩招/缩招、王牌专业等硬信息，必须来自下方 [N] 编号的资料
- 若某个候选学校/专业在下方资料中未出现，允许基于通用常识生成 reason，但不得虚构具体数字
- 每条 reason 若引用了下方资料，请在句尾追加 [N] 编号

### [1] 出处：04_专业招生详情/2026/985高校各专业招生人数/中山大学_各专业招生人数.md (year=2026, tier=985, province=广东)
## 一、总体数据
中山大学 2026 年计划招生 7945 人，其中广东省内 XXX 人...
| 专业 | 招生人数 |
| ---- | ---- |
| 临床医学 | XXX |
| 计算机 | XXX |
...

### [2] 出处：03_大学招生计划/2026_招生计划/广东_2026招生计划.md (year=2026, ...)
广东 2026 本科招生 31.9 万，其中物理类扩招 X%，历史类缩招 X%...

### [3] ...
```

---

## 10. 测试与评测

### 10.1 单元测试 `tests/rag/`

**test_metadata.py**（3 个 case）
```python
from pathlib import Path
from app.rag.metadata_extractor import extract_metadata

def test_extract_school_and_tier(tmp_path):
    root = tmp_path
    p = root / "04_专业招生详情/2026/985高校各专业招生人数/中山大学_各专业招生人数.md"
    p.parent.mkdir(parents=True); p.write_text("## 一、总体数据\n物理类招生...")
    meta = extract_metadata(p, p.read_text(), root)
    assert meta["school_name"] == "中山大学"
    assert meta["school_tier"] == "985"
    assert meta["year"] == 2026
    assert meta["doc_type"] == "专业详情"
    assert meta["subject_type"] == "物理"

def test_extract_province_file(tmp_path):
    root = tmp_path
    p = root / "03_大学招生计划/2026_招生计划/广东_2026招生计划.md"
    p.parent.mkdir(parents=True); p.write_text("...")
    meta = extract_metadata(p, "", root)
    assert meta["province"] == "广东"
    assert meta["school_name"] is None

def test_extract_score_line(tmp_path):
    root = tmp_path
    p = root / "01_各省分数线/2026/2026年全国各省高考分数线汇总.md"
    p.parent.mkdir(parents=True); p.write_text("...")
    meta = extract_metadata(p, "", root)
    assert meta["year"] == 2026
    assert meta["doc_type"] == "分数线"
```

**test_splitter.py**（重点：表格不被拆）
```python
from app.rag.splitter import split_markdown

def test_table_not_split():
    md = """## 一、总体数据

广东 2026 招生 XX 万。

| 学校 | 人数 |
|------|-----|
| 中大 | 7945 |
| 华工 | 6600 |
| 暨大 | 5260 |

## 二、扩招分析
..."""
    chunks = split_markdown(md, {"source": "test.md"})
    # 表格所在的 chunk 必须完整含 |---|
    table_chunk = next(c for c in chunks if "中大" in c.content)
    assert "|------|" in table_chunk.content
    assert "华工" in table_chunk.content
    assert "暨大" in table_chunk.content

def test_chunk_id_stable():
    md = "## H1\ncontent"
    c1 = split_markdown(md, {"source": "a.md"})
    c2 = split_markdown(md, {"source": "a.md"})
    assert c1[0].metadata["chunk_id"] == c2[0].metadata["chunk_id"]
```

**test_retriever_smoke.py**（端到端，跑一次真实检索）
```python
import pytest
from app.rag.retriever import hybrid_retrieve

@pytest.mark.integration
def test_retrieve_zhongshan():
    hits = hybrid_retrieve("中山大学 2026 招生人数", filters={"year": 2026}, k_final=5)
    assert len(hits) > 0
    sources = [h.metadata.get("source") for h in hits]
    assert any("中山大学" in s for s in sources)
```

### 10.2 离线评测集 `tests/rag/eval_set.jsonl`（P1）

50 条 golden set，格式：

```jsonl
{"query":"中山大学 2026 在广东招多少人","expected_source_contains":["中山大学"],"expected_answer_contains":["7945"]}
{"query":"陕西 2026 理扩文缩","expected_source_contains":["陕西_2026"],"expected_answer_contains":["物理","历史"]}
{"query":"985 电子信息 王牌院校","expected_source_contains":["电子科技大学"],"expected_answer_contains":["电子"]}
...
```

`scripts/rag/eval.py` 产出：
- **Recall@10**：expected_source_contains 中的关键字命中率
- **Faithfulness**：调 DeepSeek 判定"答案是否只用 context 里的数据"，得分 0/0.5/1
- **Latency P50/P95**

### 10.3 上线前 smoke checklist

```bash
# 1. 索引产出
cd backend && python -m scripts.rag.build_index --clean
# 期望：chunks 数在 500-1500 之间

# 2. 交互式测试
python -m scripts.rag.query_debug
> 中山大学 广东 招生
（应命中 中山大学_各专业招生人数.md）

# 3. 单测
pytest tests/rag/ -v

# 4. 端到端
curl -X POST http://localhost:8000/api/v1/recommendations \
  -H "Content-Type: application/json" \
  -d @tests/fixtures/req_hebei_physics_620.json
# 期望日志出现：[rag] context built: N chunks, sources=[...]
# 期望响应中 reason 出现 [1]/[2] 等编号
```

---

## 11. 灰度与降级策略

| 场景 | 行为 |
|------|------|
| `RAG_ENABLED=false` | 完全走原逻辑，等同于当前生产版本 |
| RAG 检索抛异常 | `try/except` 捕获，`rag_context=""`，走原 SYSTEM_PROMPT |
| Chroma 目录不存在 | `hybrid_retrieve` 内部 try/except，返回 [] |
| bge-m3 加载失败（内存/磁盘不足） | embedder 抛异常 → 降级 |
| Context 超预算 | `build_context` 内 `budget` 截断 |
| DeepSeek 400/500 | 沿用现有 `LLMError` + `LLM_FALLBACK_TO_MOCK` |

**灰度节奏建议**：
1. Day 1-3：内部环境 `RAG_ENABLED=true`，观察日志
2. Day 4-5：预发布环境，对比 A/B（10 条同 req 生成 20 条推荐，人工审 reason 质量）
3. Day 6+：生产 100% 开启

---

## 12. Non-goals（明确不做）

- ❌ **不做前端问答框**：本次只增强 20 条推荐；聊天式问答留到后续版本
- ❌ **不引入 LangChain / LlamaIndex**：三件套自己实现，避免依赖膨胀
- ❌ **不上独立向量服务**（Milvus/Weaviate/Qdrant）：数据 <1MB，Chroma 嵌入式够用
- ❌ **不做 GraphRAG**：数据规模不匹配
- ❌ **不做 Embedding 微调**：bge-m3 中文效果够，追效果先加数据不改模型
- ❌ **不做多轮对话记忆**：`/recommendations` 是无状态一次性调用
- ❌ **不做数据爬虫更新**：md 由数据侧维护，RAG 忠实反映
- ❌ **不做 Text2SQL**：结构化字段先不入 MySQL，全部走 RAG；等真的证明数字类精度不够再加

---

## 13. 时间线 & 里程碑（3 个 PR）

| PR | 内容 | 交付物 | 工作量 |
|----|------|-------|-------|
| **PR1** · 索引 pipeline | R1 + R2（loader/splitter/metadata/embedder/vector_store/bm25_store）+ R3（build_index.py） | `python -m scripts.rag.build_index` 一键跑通，输出 chunks 数量、索引落盘；`tests/rag/test_metadata.py` + `test_splitter.py` 全绿 | 4 天 |
| **PR2** · 检索 + LLM 注入 | R2（retriever/context_builder/query_builder）+ R4 + R5 + R6（灰度开关） | curl `/api/v1/recommendations` 返回带 `[N]` 编号的 reason，日志出现 `[rag] context built: N chunks` | 2.5 天 |
| **PR3** · 评测 + 上线 | R7（smoke test）+ R8（eval set） | `scripts/rag/eval.py` 输出 Recall@10 / Faithfulness 报告；灰度开关生产上线 | 1.5 天 |

**总计**：8 人天（PR1-3 串行，或 PR1 完成后 PR2/PR3 部分并行）。

---

## ✅ 行动清单（Top 5）

| # | 行动 | 负责方 | 时间窗 |
|---|------|-------|-------|
| 1 | 从 L3 路径 `cp -r` md 数据到 `backend/data/gaokao_db/`，git add & commit | Robin | Day 1（0.5h） |
| 2 | 起 PR1：`app/rag/` 骨架 + `requirements.txt` + `build_index.py`，本地跑通索引 | 后端 | Day 1-4 |
| 3 | 起 PR2：`retriever` + `llm_service` 改造 + `.env.example` + 灰度开关 | 后端 | Day 5-7 |
| 4 | 起 PR3：50 条 golden set 编写 + `eval.py` 跑基线 + 灰度上线 | Robin + 后端 | Day 8 |
| 5 | 生产观察 3 天，收集 reason 中 `[N]` 引用比例、hallucination 案例 | Robin | Day 9-11 |

---

## ⚠️ 待确认 / 假设 / Non-goals

**待确认（研发开工前需 Robin 拍板）**：
1. **bge-m3 vs bge-small-zh-v1.5**：前者 2.3G 效果好，后者 100M 效果稍降。服务器磁盘/内存是否够 bge-m3？建议：默认 bge-m3，走 env 可切换。
2. **服务器 CPU 型号**：bge-m3 CPU 推理单 query ~300-500ms，需确认可接受；如不行则强制切 bge-small。
3. **Docker 首次构建时间**：镜像 +2.3G，CI 是否能容忍 15-30 分钟首次构建？
4. **DeepSeek 上下文窗口**：确认当前 `deepseek-chat` 是否 ≥32K，SYSTEM_PROMPT (~2K) + context (~3K) + user (~1K) 都进得去。
5. **数据同步频率**：md 是一次性拷贝还是需要定期从 L3 目录 rsync？

**已知假设**：
- md 数据结构短期不会大改（否则 metadata_extractor 需同步）
- 现有前端 `RecommendationItem.reason` 长度限制能容纳 `[N]` 后缀
- 生产服务器可访问 huggingface.co 下载模型（否则需镜像预打包）

**Non-goals 已列在 §12**

---

## 📚 数据来源 & 成员产出索引

- **主理人（方向明 · Fang）**：全文技术方案、架构、代码骨架、实施步骤
- **user-researcher（瑞思）**：❌ 框架错误未产出，§3 为主理人常识补充
- **competitive-analyst（竞析）**：❌ 框架错误未产出，§4 为主理人常识补充
- **data-analyst（数析）**：❌ 框架错误未产出，§0.3 数据资产实测由主理人 Bash 完成
- **requirement-analyst（析客）**：未调度，§6-§8 PRD 由主理人直接产出
- **roadmap-planner（路径）**：未调度，§13 时间线由主理人给出
- **原始数据**：`/Users/lu/Desktop/ai解决方案工程师/L3阶段/…/高考志愿填报数据库/README.md` + 219 md 文件
- **代码库锚点**：`backend/app/services/llm_service.py`（改造点）、`backend/app/api/recommendations.py`（调用方）、`backend/app/schemas.py`（契约）

---

## 附录 A：本次团队协作故障说明

原按产品战略团队 SOP 编排：user-researcher + competitive-analyst + data-analyst 并行 → requirement-analyst 汇编 PRD → roadmap-planner 排优先级。**三位并行调度均因框架侧错误失败**：

```
400 This model does not support assistant message prefill.
The conversation must end with a user message.
```

3 位成员 duration 分别为 6m50s / 10m4s / 17m26s，均无有效产出。经用户确认改由主理人直接以工程视角完成技术文档，用户/竞品洞察部分从常识补充（§3、§4）。后续团队通道恢复后建议：
- 让 user-researcher 复核 §3 并补真实调研数据
- 让 competitive-analyst 复核 §4 并补细化对比矩阵
- 让 requirement-analyst 复核 §6-§8

---

> 本报告因团队协作通道故障，由主理人独立产出。所有技术方案、代码骨架均可直接照做；重要决策请由产品负责人 Robin 审定。




