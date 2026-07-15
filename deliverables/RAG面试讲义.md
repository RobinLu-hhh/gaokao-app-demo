# 高考志愿填报项目 RAG 全链路面试讲义

> 面试前速刷版。按能力维度组织，含 ASCII 流程图 + 高频追问答法。

---

## 0. 一句话开场

> 这是一个"结构化档案 + 权威知识库联合驱动"的推荐类 RAG。离线用 BGE-M3 把 219 篇高考知识 Markdown 切成 512 token 的 chunk，同一次前向出 dense+sparse 双向量灌进 Qdrant；在线用户请求进来后，把档案压成一句自然语言 query，走"dense 60 + sparse 60 → Qdrant 服务端 RRF 融合到 40 → BGE-Reranker-v2-m3 精排到 15"三阶段召回，再把 15 条 chunk 拼进 DeepSeek 的 system prompt 顶部，让它在权威语料约束下生成冲/稳/保/垫 20 条推荐。RAG 有 feature toggle，异常时静默回退裸 LLM，方便 AB。

**关键数字锚点**：219 篇 md / 512 tok / 60+60→40→15 / 1024 维 / RRF / MPS fp16。

---

## 1. 项目定位与 RAG 在架构中的位置

这是个高考志愿填报后端，核心 API 只有一个：`POST /api/v1/recommendations`，输入考生档案（省份/分数/位次/选科/意向），输出 20 条冲/稳/保/垫推荐（reach=3, match=8, safety=6, floor=3）。

**为什么需要 RAG？** DeepSeek 这类通用 LLM 没有当年权威分数线/位次表，直接问会一本正经胡编（幻觉在这个业务里致命——错一分坑一个孩子）。所以在 LLM 生成之前先从知识库里捞相关数据段，把"原始事实"塞进 system prompt 顶部，同时用硬约束提示 "不要编造分数和位次"。

### 1.1 整体位置图

```
┌──────────────────────────────────────────────────────────────────┐
│                    在线请求链路（Serving）                        │
└──────────────────────────────────────────────────────────────────┘
Vue 前端
  │  POST /api/v1/recommendations  { province, score, rank, ... }
  ▼
FastAPI  main.py
  │
  ▼
api/recommendations.py       ← HTTP 边界，异常映射 502
  │
  ▼
services/llm_service.py::generate_recommendations
  │
  ├─→ _build_rag_context(req)                  ← RAG 入口（feature toggle）
  │     │
  │     ▼
  │   services/rag_service.py::retrieve        ← RAG 编排层
  │     │
  │     ├─→ embedding_service.encode(query)   ← BGE-M3 双向量
  │     ├─→ QdrantClient.query_points(...)    ← 混合检索 + RRF
  │     └─→ reranker_service.rerank(q, docs)  ← Cross-Encoder 精排
  │
  ├─→ 拼进 system prompt 顶部
  ├─→ httpx.AsyncClient → DeepSeek Chat
  └─→ to_recommendation_items → 20 条 JSON
        │
        ▼
      前端表格

┌──────────────────────────────────────────────────────────────────┐
│                    离线灌库链路（Indexing）                       │
└──────────────────────────────────────────────────────────────────┘
高考志愿填报数据库/**/*.md  (219 份 markdown)
  │
  ▼
scripts/ingest_rag.py
  │  ├─ 元数据抽取（category / year / province / source）
  │  ├─ 层级递归分块（标题→表格→段落→硬切）
  │  ├─ BGE-M3 encode（dense + sparse 一次出）
  │  └─ 稳定 UUID upsert 到 Qdrant
  ▼
Qdrant (collection=gaokao_knowledge)  ← Named Vectors + Sparse
```

### 1.2 模块地图

```
backend/
├── main.py                          FastAPI 入口，挂载 /api/v1
├── app/
│   ├── config.py                    dataclass Settings，读 .env
│   ├── api/
│   │   └── recommendations.py       POST /api/v1/recommendations 唯一 RAG 触发口
│   └── services/
│       ├── llm_service.py           DeepSeek 调用 + RAG 上下文组装 + JSON 解析
│       ├── rag_service.py           检索编排（Qdrant + RRF + Reranker）
│       ├── embedding_service.py     BGE-M3 双向量
│       └── reranker_service.py      BGE-Reranker-v2-m3
├── scripts/ingest_rag.py            一次性离线灌库脚本
└── models/
    ├── bge-m3/                      2.3GB 权重（本地）
    └── bge-reranker-v2-m3/          ~600MB 权重（本地）

高考志愿填报数据库/                     原始 md 知识库（4 大类目录）
qdrant_data/                          Qdrant 持久化目录（docker 挂载）
```

---

## 2. 离线：文档加载与预处理

脚本：`backend/scripts/ingest_rag.py`。一次性跑，也可以增量重跑（因为 ID 稳定，等价 upsert）。

### 2.1 数据源

```
高考志愿填报数据库/
├── 01_各省分数线/          → category="分数线"
├── 02_各省位次表/          → category="位次表"
├── 03_大学招生计划/        → category="招生计划"
├── 04_专业招生详情/        → category="专业详情"
└── README.md
```

用 `Path("...").rglob("*.md")` 递归取全部 219 份 md，逐个处理。UTF-8 直读，异常整篇跳过（`try/except` 加日志）。

### 2.2 元数据抽取（检索侧靠它过滤）

```python
# 只看首段目录名前 2 位数字前缀，不依赖文件名 → 强容错
_CATEGORY_PREFIX_MAP = {"01":"分数线","02":"位次表","03":"招生计划","04":"专业详情"}

meta = {
    "category": ...,   # 走前缀映射
    "year":     ...,   # 路径 parts 中长度=4 的纯数字
    "source":   ...,   # 相对路径（做溯源）
    "province": ...,   # 见下：双重策略
}
```

`province` 用**双重策略**：先扫路径字符串（`for prov in PROVINCES: if prov in path_str`），命中不到再扫 chunk 前 200 字符。**为什么每个 chunk 单独判省**？因为一份 md 里可能横跨多省（比如某年一分一段表汇总），文件级判省会污染。

### 2.3 文本清洗

**几乎没有额外清洗**，只做 `text.strip()`。Markdown 原样进模型是刻意的：

- BGE-M3 对 Markdown 结构化文本适配得不错，`#` 标题、表格行都是有信息量的 token。
- 高考数据本身就是**表格密集**，删掉结构反而丢信号。

### 2.4 分块策略（层级递归，四级 fallback）—— 最容易被追问

**核心思想**：语义边界优先，长度约束兜底。四级 fallback 递归：

```
              ┌────────────────────────┐
              │  chunk_markdown(text)  │
              └────────────┬───────────┘
                           │
      encode(text) ≤ 512 token? ──── yes ──→ 直接返回 [text.strip()]
                           │ no
                           ▼
       ┌─────────────────────────────────────┐
       │ Level 1: 按 # 标题切                │
       │   零宽断言 (?=#{1}\s) → 保留标题行  │
       │   子块递归 chunk_markdown(_, level=1)│  ← 每个子块从 L1 重跑
       └─────────────────┬───────────────────┘
                         │ 只切出 1 块（没命中该级）
                         ▼
       ┌─────────────────────────────────────┐
       │ Level 2: 按 ## 切                    │
       └─────────────────┬───────────────────┘
                         │
                         ▼
       ┌─────────────────────────────────────┐
       │ Level 3: 按 ### 切                   │
       └─────────────────┬───────────────────┘
                         │
                         ▼
       ┌─────────────────────────────────────┐
       │ Level 4a: 按 markdown 表格边界切     │
       │   正则匹配 |---|---| 分隔行         │
       │   ★ 表格整块保留，不再细分 ★         │
       └─────────────────┬───────────────────┘
                         │ 非表格段仍超长
                         ▼
       ┌─────────────────────────────────────┐
       │ Level 4b: 按空行 \n\n+ 切段落        │
       └─────────────────┬───────────────────┘
                         │ 单段仍超长
                         ▼
       ┌─────────────────────────────────────┐
       │ Level 4c: token 硬切（滑窗）         │
       │   step = 512 - 51 = 461            │
       │   overlap = 51 token（≈10%）        │
       └─────────────────────────────────────┘
```

**参数**（全部可 env 覆盖）：

| 参数 | 默认 | 备注 |
|---|---|---|
| `RAG_CHUNK_TOKENS` | 512 | 用 tiktoken `cl100k_base` 编码计数 |
| `RAG_CHUNK_OVERLAP` | 51 (≈10%) | **只在硬切阶段生效** |
| `RAG_MIN_CHUNK_CHARS` | 20 | 过滤过短碎片 |
| `RAG_INGEST_BATCH` | 32 | 灌库 upsert 批大小 |

**追问预案**：

- **Q：为什么表格整块保留？** 表头 + 表体强耦合，切断后"620 分对应位次 3521"变成两条 chunk，语义完全断了，检索也召不到。宁可让 chunk 超 512 tok，也不能切。
- **Q：为什么只在硬切阶段做 overlap？** 前 3 级按语义边界切，边界本身就是自然分割点，加 overlap 反而制造重复内容污染召回。只有硬切是无视语义的暴力切，才需要 overlap 抢救。
- **Q：为什么用 tiktoken 计 token 而不是 BGE tokenizer？** `cl100k_base` 是 GPT-4 编码器，对中英混排稳且启动快；chunk 阈值是给下游 LLM 看的粗控，不追求和嵌入模型 tokenizer 1:1 对齐；BGE-M3 上下文是 8192，512 完全在安全线内。
- **Q：为什么选 512？** BGE-M3 上限 8192 tok，选 512 是经验值——太小上下文不够、太大 dense 向量表达力被稀释。业内 RAG 主流也是 256–1024。

---

## 3. 离线：向量化 & 索引

### 3.1 嵌入模型：为什么选 BGE-M3

对比选项：

| 方案 | 中文能力 | 双向量 | 部署 | 成本 |
|---|---|---|---|---|
| OpenAI text-embedding-3 | 中等 | ❌ | API | 按 token 计费 + 数据出境 |
| bge-large-zh-v1.5 | 优秀 | ❌ dense only | 本地 | 免费 |
| **BGE-M3** | **优秀** | **✅ dense+sparse+colbert** | **本地** | **免费** |

BGE-M3 一次 forward 同时出 **dense**（1024 维语义向量）+ **learned sparse**（BM25 升级版，token_id → weight 字典），刚好为混合检索准备好两路信号。省了跑两个模型。

```python
# backend/app/services/embedding_service.py
@lru_cache(maxsize=1)          # ← 进程级单例，2.3GB 权重只加载一次
def get_model():
    return BGEM3FlagModel(
        "./models/bge-m3",
        use_fp16=True,          # MPS 上更省显存也更快
        device="mps",           # M4 上单条 30-60ms
    )

def encode(texts) -> list[dict]:
    out = model.encode(texts,
        batch_size=8, max_length=8192,
        return_dense=True, return_sparse=True, return_colbert_vecs=False)
    # colbert 太重且检索侧没用到，不返回省算力
    return [
        {"dense":  d.tolist(),
         "sparse": {"indices": [int(k) for k in s.keys()],
                    "values":  [float(v) for v in s.values()]}}
        for d, s in zip(out["dense_vecs"], out["lexical_weights"])
    ]
```

### 3.2 向量库：Qdrant Collection 结构

```
Qdrant Collection: gaokao_knowledge
├── vectors_config
│   └── "dense":  size=1024, distance=COSINE
├── sparse_vectors_config
│   └── "sparse": SparseIndexParams(on_disk=False)   ← 全内存索引，快
└── Points (每个 chunk 一个 point)
    ├── id      : UUID(md5(f"{source}::{chunk_index}"))  ★ 稳定
    ├── vector  : {"dense": [1024 浮点],
    │              "sparse": SparseVector(indices, values)}
    └── payload : {
          "category":     "分数线",
          "year":         2025,
          "province":     "广东",
          "source":       "01_各省分数线/2025/广东.md",
          "text":         "chunk 原文（rerank 时要回捞）",
          "chunk_index":  3
        }
```

**为什么用 Named Vectors 而不是两个 collection？** 同一个 chunk 的 dense/sparse 存一个 point 里，混合检索时可以精确对上；分开存要维护双写一致性，复杂度陡增。

**稳定 ID 设计**：`UUID(md5(f"{source}::{idx}"))`。

- **幂等**：同一 chunk 重跑覆盖原 point，不会翻倍。
- **可追溯**：从 id 反推不到内容，但 payload 里有 source。
- **别用自增 ID**：那样每次重跑都产生新 id，脏数据越堆越多。

### 3.3 批处理

```
BATCH_SIZE = 32   # 每 32 个 chunk 攒一批 encode + upsert
```

**为什么攒批？** encode 是 GPU 密集的，一次 32 条比 32 次单条快 ~5x；upsert 是网络 IO，攒批减少 RTT。

---

## 4. 在线：检索阶段（RAG 的技术核心）

`backend/app/services/rag_service.py::retrieve`。最能被追问的一层。

### 4.1 完整时序图

```
┌──────────┐   query      ┌──────────────┐
│ LLM      │─────────────→│ rag_service  │
│ service  │              │ .retrieve    │
└──────────┘              └──────┬───────┘
                                 │
                                 │  1. encode(query)
                                 ▼
                          ┌──────────────┐
                          │ BGE-M3       │──→ {dense[1024], sparse{i,v}}
                          └──────────────┘

                                 │  2. 一次 query_points（关键！）
                                 ▼
     ┌────────────────────────────────────────────────────────┐
     │                    Qdrant Server                        │
     │                                                         │
     │   prefetch (并行执行)                                    │
     │   ┌──────────────────┐   ┌──────────────────┐          │
     │   │ dense 通道        │   │ sparse 通道       │          │
     │   │ using="dense"    │   │ using="sparse"   │          │
     │   │ limit=60         │   │ limit=60         │          │
     │   │ filter=province  │   │ filter=province  │          │
     │   │  → top 60 dense  │   │  → top 60 sparse │          │
     │   └────────┬─────────┘   └────────┬─────────┘          │
     │            │                      │                     │
     │            └──────────┬───────────┘                     │
     │                       ▼                                 │
     │              ┌────────────────┐                         │
     │              │  RRF 融合       │                         │
     │              │  score_i =     │                         │
     │              │  Σ 1/(k+rank)  │                         │
     │              │  → top 40      │                         │
     │              └────────┬───────┘                         │
     │                       │                                 │
     └───────────────────────┼─────────────────────────────────┘
                             │
                             ▼
                     fused: 40 条 (id, score, payload)

                             │  3. 从 payload 拿回 text
                             ▼
                    ┌──────────────────┐
                    │  BGE-Reranker    │
                    │  v2-m3           │
                    │  Cross-Encoder   │
                    │  (query, doc) → score
                    │  fp16 + MPS      │
                    │  max_length=1024 │
                    └────────┬─────────┘
                             │
                             │  4. sort desc, 取 top 15
                             ▼
                    最终 15 条 chunk
                    {text, score, metadata}
```

### 4.2 为什么要混合检索（dense + sparse）

单一路数各有短板：

| 路数 | 强项 | 短板 |
|---|---|---|
| dense（语义向量） | "查 985 理工院校" 能召回 "清华工科" | 数字/专有名词弱："录取分 620" vs "620 分录取" 相似度可能很低 |
| sparse（learned BM25） | 数字、代码、专业名精准命中 | 换词/近义完全瞎，"物理类" vs "理工类" 打不着 |

高考数据里既有大量精确数字（分数、位次、代码），又有语义描述（"哈工大威海分校区通信工程专业实力"），**必须双通道**。

### 4.3 RRF 融合公式

`RRFscore(d) = Σ_i 1 / (k + rank_i(d))`，k 默认 60。

- 只看**排名**不看**原始分数**——避免 dense 的 cosine 和 sparse 的 BM25 分数量纲不可比问题。
- 交集里排名靠前的 doc 得分自然叠加，两路都排前面的会浮上来。
- Qdrant 1.10+ **在 Server 端实现**，客户端只需指定 `FusionQuery(fusion=Fusion.RRF)`，不用自己合并。

**替代方案对比**：

| 方案 | 优 | 劣 |
|---|---|---|
| RRF | 免归一化、稳、Qdrant 原生 | 丢失分数绝对值 |
| Weighted Sum | 保留分数 | 需先归一化，权重要调 |
| Linear Combination | 简单 | 分数尺度敏感 |
| CombSUM/CombMNZ | 传统 IR 有效 | 依赖分数分布 |

我们选 RRF：MVP 阶段调参预算有限，RRF 免调。

### 4.4 Reranker：为什么召回完还要再精排

召回用的是**双塔模型（bi-encoder）**——query 和 doc **分别**编码成向量再算相似度。快，但 query-doc 之间没有 token 级交互。

Reranker（BGE-Reranker-v2-m3）是**单塔（cross-encoder）**——把 (query, doc) 拼起来一起过 transformer，能做 token 级 cross-attention。精度高得多，但慢——每对都要跑一次 forward，所以只能对小候选集用。

**典型三段式**：召回（快，宽）→ 融合 → 精排（慢，准）。60/60 → 40 → 15 就是这个漏斗。

`max_length=1024` 兜底：表格 chunk 可能长，避免显存爆。`normalize=True` 走 sigmoid 归一化到 (0,1) 概率。

### 4.5 Top-K 参数的取舍

```
RAG_TOP_K_DENSE  = 60   # 每路召回宽一点，给融合留 diversity
RAG_TOP_K_SPARSE = 60
RAG_TOP_K_FUSED  = 40   # 融合后送 rerank 的候选数
RAG_TOP_K_RERANK = 15   # 最终喂给 LLM 的条数
```

- 召回 60 是经验值：太宽 rerank 慢，太窄 recall 掉。
- 融合 40 → rerank 15：漏斗比 ~2.7x，够 rerank 发挥选择余地。
- 最终 15：15 条 × 512 tok ≈ 7.5K token，配 DeepSeek 128K 上下文非常充裕。

### 4.6 元数据过滤

```python
def _build_filter(filters):
    must = [FieldCondition(key=k, match=MatchValue(value=v))
            for k,v in filters.items() if v is not None]
    return Filter(must=must)
```

**下推到 Qdrant** 在 prefetch 时执行，而不是召回后过滤——避免召回 60 条大部分都是别的省的、过滤完只剩 3 条的尴尬。

**当前调用侧只用了 `{"province": req.province}`**，year/category 都没用。这是主动设计：year 过滤会丢趋势信号；category 4 大类信息互补，硬过滤不如让 rerank 权衡。



被问"你项目的元数据过滤是怎么设计的"时可以答：

> "**双层过滤 + 单字段起步 + 可扩展性预留**——
>
> **第一层**：灌库时从路径 + 内容抽 4 个字段（category / year / source / province）存进 Qdrant payload，其中 province 用了'路径匹配 + 内容匹配'双重策略保证覆盖率。
>
> **第二层**：检索时通过 `_build_filter` 把 dict 转成 Qdrant Filter，dense 和 sparse 双路 prefetch **同时**带上过滤，保证融合前的候选池 100% 满足业务约束。
>
> **当前实现**：`llm_service._build_rag_context` 只按 `province` 单字段过滤——因为省份是最硬的业务约束（广东考生不看湖南分数线），也是命中率最均衡的字段。
>
> **未来扩展**：`_build_filter` 已经支持任意 KV 组合，加 `year` `category` 只是调用方多传字段的事；但要真正生效需要在 Qdrant 建 payload index 提升过滤性能——这条我在 README 局限性里明确标注了。"

一句话把"抽取策略、过滤时机、当前范围、扩展方案"全串起来了。

### 4.7 阈值 vs Top-K

代码目前是**硬 top_k=15**，没有分数阈值过滤。理由：

- 高考推荐场景对召回率要求高（缺一条参考数据可能就少推荐一所学校）。
- 阈值调优需要一个标注集，MVP 阶段没建；固定 Top-K 更可预测。
- 后续演进方向就是引入 RAGAS 评估集后再定阈值。

---

## 5. 在线：上下文组装 & LLM 生成

`backend/app/services/llm_service.py`。

### 5.1 组装 query 的策略

```python
query = f"{req.province}{req.primary_subject or ''}类{req.score}分，位次{req.rank}"
if majors_txt:
    query = f"{query}，意向{majors_txt}"
# 示例："广东物理类 615分，位次12000，意向计算机、电子信息"
```

**为什么把结构化档案压成自然语言？** BGE-M3 是在自然语言上训练的，喂 "province=广东 subject=物理" 这种 KV 反而不好召回。

**为什么档案里其他字段（意向地区、排除专业、权重）不进 query？** embedding 对权重、排除项这种"操作语义"理解不好，硬塞进 query 反而干扰召回。这些字段让 LLM 直接读结构化档案自己判断。分工清晰：**检索管"找到相关权威事实"，LLM 管"根据用户偏好组合决策"**。

### 5.2 拼进 Prompt 的位置和方式

```
┌────────────────────────────────────────────────────────┐
│  System Message                                        │
├────────────────────────────────────────────────────────┤
│  以下是从权威高考数据库检索到的相关信息，请严格基于这些   │
│  信息回答，不要编造分数和位次。信息片段之间用 --- 分隔： │  ← 硬约束
│                                                        │
│  [来源: 01_各省分数线/2025/广东.md]                    │
│  <chunk 1 text>                                        │
│  ---                                                   │
│  [来源: 02_各省位次表/2025/广东_物理.md]                │
│  <chunk 2 text>                                        │
│  ---                                                   │
│  ... (共 15 条)                                        │
│                                                        │
│  ====================                                  │  ← 视觉分隔
│                                                        │
│  # Role: 中国高考志愿填报 AI 规划顾问                   │  ← 原有大 prompt
│  ## Profile ...                                        │
│  ## Skills ...                                         │
│  ## Rules（冲稳保垫 3/8/6/3 数量硬约束、               │
│           录取概率区间锁、confidence 枚举）             │
│  ## Output JSON Schema ...                             │
└────────────────────────────────────────────────────────┘
┌────────────────────────────────────────────────────────┐
│  User Message                                          │
├────────────────────────────────────────────────────────┤
│  以下是这位考生的完整档案：                              │
│  【所在省份】广东（省份代码 4400）                       │
│  【高考分数】615 分                                     │
│  【全省位次】12,000                                     │
│  【选科】首选 物理，再选 化学+生物                       │
│  【意向地区】北京、上海、广东                            │
│  【权重】名气 0.50 / 地点 0.30 / 就业 0.20              │
│  请输出 20 条覆盖冲/稳/保/垫四档的推荐清单...           │
└────────────────────────────────────────────────────────┘
```

**为什么放 system 顶部？**

1. system prompt 权重最高，模型对开头段落 attention 更强（Lost-in-the-middle 现象）。
2. 硬约束提示紧跟事实数据，形成 "先给你原料 → 再告诉你规则 → 用户提问" 的清晰结构。

**"不要编造分数和位次"是关键约束句**，直接抑制 LLM 幻觉，是这个项目 RAG 带来的最大业务价值。

### 5.3 生成配置

```python
{
  "model": "deepseek-chat",
  "messages": [system, user],
  "response_format": {"type": "json_object"},   # JSON 模式，减少解析失败
  "temperature": 0.7,                            # 有创造性但不发散
  "max_tokens": 4000,                            # 20 条推荐够用
}
# httpx 异步，超时 60s
```

- `response_format=json_object` 比 prompt 里叮嘱"输出 JSON"稳很多。
- temperature 0.7 权衡：太低（0.1）推荐雷同，太高（1.0）掉字段合规率。

### 5.4 JSON 解析兜底

```
先 json.loads(stripped)
  ↓ 失败
regex 提取 { ... } 首个平衡块 → json.loads
  ↓ 仍失败
raise LLMError
```

### 5.5 结果后处理（`to_recommendation_items`）

模型输出再靠谱也不能盲信，这层做修正：

- `estimatedRank` 保证 `[top, bottom]` 是 2 元素、整数、top ≤ bottom（模型偶尔颠倒）。
- `admissionProbability` 归一化：模型有时给 0.85 有时给 85，统一到 0–100 整数。
- `id / rank / subjectMatch` 缺失字段默认填充。
- 按 tier 排序（reach→match→safety→floor），rank 重编号 1–20。
- 单条解析失败不整体崩溃，跳过继续。

### 5.6 Feature Toggle & 降级

```python
def _rag_enabled():
    return os.getenv("RAG_ENABLED", "false").lower() in ("1","true","yes")

def _build_rag_context(req):
    if not _rag_enabled():
        return ""                      # ① 主动关闭
    try:
        from app.services.rag_service import retrieve
    except Exception:
        return ""                      # ② 依赖缺失（torch/qdrant 未装）
    try:
        chunks = retrieve(query, filters=...)
    except Exception:
        return ""                      # ③ 检索链路异常
    if not chunks:
        return ""                      # ④ 无召回
    return "\n\n---\n\n".join(...)
```

**四道保险都回退到裸 LLM**，函数签名不变、调用方无感。这是"灰度上线 + 优雅降级"的教科书写法，方便 AB 对比 RAG 前后的效果差异。

---

## 6. 端到端时序总览

```
User 提问 (POST /recommendations)
  │
  ▼
FastAPI ──► recommendations.create_recommendations
              │
              ▼
          llm_service.generate_recommendations
              │
              ├──1──► _build_rag_context(req)
              │          │
              │          ▼
              │      rag_service.retrieve(query, filters={"province":...}, top_k=15)
              │          │
              │          ├──1a──► embedding_service.encode([query])
              │          │           BGE-M3 (fp16, MPS) → {dense, sparse}
              │          │           ~30-60ms
              │          │
              │          ├──1b──► QdrantClient.query_points(
              │          │           prefetch=[dense(60), sparse(60)],
              │          │           fusion=RRF, limit=40,
              │          │           filter=province)
              │          │           ~10-30ms
              │          │
              │          ├──1c──► reranker_service.rerank(query, docs[40])
              │          │           BGE-Reranker (fp16, MPS)
              │          │           ~100-300ms
              │          │
              │          └── sort → top 15 chunks
              │
              ├──2──► 拼 system_prompt = 约束 + 15 chunks + "===" + 原 prompt
              │
              ├──3──► httpx.AsyncClient.post(DeepSeek /chat/completions)
              │          model=deepseek-chat, JSON mode, T=0.7, max=4000
              │          ~3-15s（DeepSeek 侧）
              │
              ├──4──► _parse_content_json(content)
              │
              └──5──► to_recommendation_items → 20 条排序好的 RecommendationItem
                       │
                       ▼
                    ApiResponse(data=[...]) → 前端渲染
```

**延迟量级**（M4 本地 dev）：

| 阶段 | 耗时 | 备注 |
|---|---|---|
| Query encode | 30-60 ms | 单条 BGE-M3 |
| Qdrant query_points | 10-30 ms | 本地 docker，含 RRF |
| Rerank 40 条 | 100-300 ms | Cross-Encoder 是大头 |
| DeepSeek 生成 | 3-15 s | 生成 2500-3500 token，是延迟大头 |
| **端到端** | **≈3-16 s** | LLM 生成占 95%+ |

**结论**：RAG 部分总延迟 <500ms，占比 <3%，瓶颈在 LLM 侧。优化方向优先做 DeepSeek 流式返回和 prompt 精简。

---

## 7. 关键配置汇总

全在 `backend/.env`：

```bash
# 总开关
RAG_ENABLED=true

# 模型
EMBEDDING_MODEL_PATH=./models/bge-m3
RERANKER_MODEL_PATH=./models/bge-reranker-v2-m3
DEVICE=mps                          # 生产换 cuda
RAG_EMBED_BATCH_SIZE=8              # M4 24GB 的甜蜜点
RAG_EMBED_MAX_LENGTH=8192           # BGE-M3 上限
RAG_RERANK_MAX_LENGTH=1024          # rerank pair 长度上限，防 OOM

# 向量库
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION=gaokao_knowledge
QDRANT_TIMEOUT=10

# 分块（离线灌库）
RAG_CHUNK_TOKENS=512
RAG_CHUNK_OVERLAP=51                # ≈10%
RAG_MIN_CHUNK_CHARS=20
RAG_INGEST_BATCH=32

# 检索漏斗
RAG_TOP_K_DENSE=60
RAG_TOP_K_SPARSE=60
RAG_TOP_K_FUSED=40
RAG_TOP_K_RERANK=15

# LLM
DEEPSEEK_API_KEY=sk-xxx
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TIMEOUT=60
```

---

## 8. 面试高频追问 & 答法

### 【技术方案设计】

**Q1：为什么选 BGE-M3 + Qdrant + BGE-Reranker 这套组合？**

三点。① 数据合规——教育行业敏感，本地模型不出机器；② 一次前向出双向量——BGE-M3 dense+sparse 天然适配 Qdrant Named Vectors，比"OpenAI embedding + BM25"少一个组件；③ Qdrant server 端 RRF——把融合下沉到向量库，客户端零逻辑。同类替代（Chroma+FAISS 或全走 OpenAI）在多路召回和 payload 过滤上都差一档。

**Q2：为什么要做混合检索，只用 dense 不行吗？**

dense 擅长语义泛化（"985 计算机" ↔ "顶尖大学计科"），但对**精确关键词**（"厦大"、"25000 位次"）不敏感。高考数据里学校名、位次数字都是硬关键词，sparse 分数会显著更高。两路互补 + RRF 融合后 Top-15 命中率比纯 dense 高一档。

**Q3：Rerank 为什么不能直接跳过？**

dense 和 sparse 都是双塔（query 编码一次、doc 编码一次），query-doc 之间没有 attention。Cross-Encoder 是把 query 和 doc 拼一起过一遍模型，能做 token 级 attention，判"广东 vs 广西"、"25000 位次 vs 25 万位次"这种精确差异比双塔准得多。代价是 O(N) 必须逐对算，所以只对 40 条做，不对全库做。

**Q4：为什么用 Qdrant 不用 Milvus/Weaviate/PgVector？**

Qdrant 原生支持 Named Vectors + Sparse Vector + Server 端 RRF 融合，混合检索代码量比其它方案少一半；Rust 写的性能好；单机 docker 就能起，运维成本低。数据规模到千万级再考虑 Milvus。PgVector 简单但 sparse 支持弱，混合检索得自己拼。

**Q5：为什么不用 LangChain / LlamaIndex？**

项目场景简单，需要的能力（分块、双向量、混合检索、rerank、注入 prompt）都是标准组件，直接用 qdrant-client + FlagEmbedding 更薄、可控性强，也不会被框架版本裹挟。生产环境框架依赖是隐藏成本。

**Q6：RRF 里的 k=60 怎么理解？**

`1/(k+rank)`，k 越大排名的差异越被"压平"（前 5 和第 50 的分数差距小），k 越小前几名越 dominant。60 是原论文推荐值，适合大多数场景。特别看重头部精准可以调小到 10-20。

### 【工程落地能力】

**Q7：Ingest 脚本重跑会出问题吗？**

不会，用了稳定 ID：`UUID(md5(source::chunk_index))`。同一文件同一 chunk 每次 id 一样，Qdrant `upsert` 幂等——存在则覆盖、不存在则插入。数据小改后重跑几分钟就重新对齐，不用清库。

**Q8：模型加载慢，每次请求都要重加载吗？**

不会，`@lru_cache(maxsize=1)` 装饰 `get_model()` 和 `get_reranker()`，进程级单例。FastAPI 单 worker 进程内首次调用加载一次（约 5-10s），后续请求直接复用内存里的模型。

**Q9：如果 Qdrant 挂了，服务会怎么样？**

`_build_rag_context` 里 try/except 包了 `retrieve`，检索抛异常时 log warning + 返回空串，system_prompt 自动回退到不含 RAG 的原版，DeepSeek 照常生成推荐。这是 feature toggle 的一部分设计——保证 RAG 是**增强**而不是**依赖**。

**Q10：为什么用 feature toggle？**

三个目的：① 灰度上线，先小流量验；② AB 对比，评估 RAG 到底带来多少收益；③ 事故降级，模型或 Qdrant 出问题时一键关闭。而且函数签名对上层零变化，回滚是改一个 env 变量的事。

**Q11：BGE-M3 vs OpenAI text-embedding-3？**

OpenAI 单条 API 300-800ms（网络），BGE-M3 本地 MPS 30-60ms，快一个量级；成本：OpenAI 灌库一次几美元，BGE 只算电费；合规：教育数据不能出境；能力：M3 中文场景在 CMTEB 上和 3-large 差距不大，且天然出 sparse。综合看本地部署这套完胜。唯一劣势是要维护 GPU/MPS 资源，但 MVP 阶段单机 M4 够用。

### 【业务理解】

**Q12：这个 RAG 解决的是什么业务问题？**

核心是**抑制 LLM 幻觉**。DeepSeek 直接推荐时会自己"编"分数线和位次——比如说"北大 2024 广东物理类录取分 680"，但实际是 693。加了 RAG 之后，权威数据进 system prompt 顶部 + "不要编造分数和位次"硬约束，基本消灭了瞎编。**这是这个 RAG 的最大业务价值，不是"给 LLM 知识"，而是"给 LLM 事实约束"**。

**Q13：为什么不直接把知识库塞进 prompt？**

知识库 219 篇 md，全量塞进去哪怕做无损压缩都超过 DeepSeek 128K 上下文；更重要的是**成本**——每次调用几十万 token，一天下来账单爆炸。RAG 的本质是"按需检索最相关的 15 条"，把上下文控制在 7.5K token 以内。

**Q14：怎么保证检索到的信息真的相关？**

三层保障：① sparse 保关键词精确匹配、dense 保语义、RRF 融合让"两路都靠前"的胜出；② Reranker 做 query-doc token 级 attention 精排；③ metadata 过滤强制 `province=用户省份`。上层 LLM prompt 还有"不要编造"硬约束兜底。

### 【方案设计的取舍】

**Q15：为什么 Top-K 是 15？**

三个约束的平衡。① 上下文长度：15 × 512 tok ≈ 7.5K，system_prompt 也不算长，DeepSeek 128K 完全 hold；② 信息密度：太多条会稀释重点，LLM 抓不住；太少条覆盖不到 4 大类；③ Rerank 分数分布：15 条基本能覆盖 rerank score > 0.5 的候选。这个数不是拍脑袋，是 pilot 阶段调出来的。

**Q16：为什么不做上下文压缩？**

能做但没做，理由是 ROI。当前 7.5K 上下文的 embedding 成本 + LLM 输入成本每次约几分钱，压缩要引入 LLMLingua 之类的额外模型（增加 100-300ms 延迟），性价比不高。如果规模上来到日 10 万次调用，会考虑：① Redis 缓存 (query, filters) → chunks，命中率大约 30%；② 引入 LLMLingua-2 做 2-3× 压缩。

**Q17：检索的 query 组装为什么这么简单？**

是刻意的。用户档案有十几个字段（意向地区、排除专业、权重…），embedding 对"排除"、"权重"这种操作语义理解差，硬塞进 query 反而干扰召回。检索 query 只保留"事实性维度"（省份+科类+分数+位次+意向），操作性字段全部让 LLM 自己在 user prompt 里判断。

**Q18：分块 chunk_size=512 是怎么定的？调过吗？**

起点是经验值，512 是社区共识的中间值。调优应该基于评估集（RAGAS 之类）测 recall/precision，目前 MVP 阶段还没做评估集，是可优化点。BGE-M3 支持到 8192，如果知识库是长文档可以拉到 1024–2048；我们的 md 段落多，512 够用。

### 【压力测试类】

**Q19：这套 RAG 你有没有做过评估？准确率怎么样？**

诚实答：**目前没有搭标注评估集**。评估靠三个信号：① Rerank 分数分布（Top-15 平均 > 0.6 认为召回合理）；② 灌库前后 DeepSeek 输出对比（分数编造率从体感 30% 降到 <5%）；③ 内部试用者反馈。后续演进路径是引入 RAGAS 评估集（context_precision / context_recall / faithfulness / answer_relevancy 四个指标）。

**Q20：如果知识库更新怎么办？**

三个方案递进：① 现在：重跑 `scripts/ingest_rag.py`，稳定 ID 保证幂等，几分钟搞定；② 增量：只跑改动的文件（md5(source::i) 决定 point id，直接 upsert），需要加个文件级 hash 比对；③ 长期：接文件系统 watcher 或 CI 触发的增量 pipeline，甚至用 Qdrant 的 collection 别名做原子切换，实现"零停机重建"。

**Q21：生产上有什么可以加固？**

1. **缓存**：Redis 缓存 (query hash → 检索结果) 和 (text hash → embedding)，同一考生反复请求或热门 query 免跑模型。
2. **模型服务拆分**：BGE-M3 + Reranker 独立部署（Triton / vLLM / TEI），backend 走 gRPC 调用；避免 backend 单体承载 GPU 权重、也方便横向扩容。
3. **异步队列**：灌库脚本改成 Celery/Arq 定时任务，支持增量灌库。
4. **过滤维度扩展**：现在只按 province 过滤，可以加 year（默认最近一年）、category 等。
5. **Query 改写**：用小 LLM 把 query 扩展成 2-3 个变体多路召回再融合（Multi-Query / HyDE）。
6. **评估集 + CI**：把评估集跑进 CI，防止改分块参数或换模型后指标回退没人发现。

---

## 9. 这套设计的亮点 & 短板（诚实版）

### 亮点

- 双向量单模型 + Server 端 RRF，混合检索代码只有一次 `query_points` 调用，工程复杂度极低。
- 分块层级递归，表格整块保留，对高考数据这种"表格重"场景很合适。
- 稳定 ID 保证灌库幂等，重跑无副作用。
- Feature toggle + 四道降级，RAG 出问题绝不影响主链路，可 AB 对比。
- 模型进程级 lru_cache，冷启动 2.3GB 权重只吃一次。

### 短板（主动说，显得清醒）

- 无评估集，参数（分块大小、Top-K、k=60）都是经验值调的，无法量化改进。
- 无缓存，每次请求都跑 embed + rerank，同 query 重复请求浪费 GPU。
- 上下文无去重无压缩，硬编码 15 条，规模上升会有 Lost-in-the-middle 风险。
- 元数据过滤只用了 province，year/category 都白建了。
- 模型和 backend 同容器，扩容耦合、GPU 资源浪费；生产必须拆。
- Query 拼装是模板字符串，没做 query understanding（比如识别 "985 计算机" 应该额外过滤 school_level）。

---

## 10. 面试演讲提纲（最后一分钟速记）

按这个顺序讲：

1. **业务动机**：DeepSeek 会编分数线 → 用 RAG 给它权威事实 + 硬约束。
2. **整体架构图**：离线灌库 vs 在线检索两条路。
3. **离线**：219 md → 层级递归分块 → BGE-M3 双向量 → Qdrant Named Vectors。
4. **在线**：query → encode → dense 60 + sparse 60 → RRF 融合 40 → Rerank 15 → 拼 system prompt → DeepSeek。
5. **关键参数**：512 tok chunk / 60+60→40→15 / k=60 / province filter。
6. **工程亮点**：稳定 ID、lru_cache、feature toggle、四道降级。
7. **主动认短板**：无评估集、无缓存、无上下文压缩。
8. **演进方向**：Redis 缓存、模型服务拆分、RAGAS 评估、Multi-Query。

**开场那段"一句话开场"背下来，剩下的图和参数记住数字就够了。**
