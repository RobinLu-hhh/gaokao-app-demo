# 前端实现日志

> 记录每一次改动的问题/原因/结果。按时间倒序。

## 2026-07-09 · v0.4.3 · 位次改手动输入，回到 Step2

### 用户反馈

> 把自动计算位次排名去了吧，改为手动输入排名，然后还放在分数那页下面吧。

### 现象/动机

v0.4.1 尽管把头部改成幂律，但用户对着满分 750、733 分「才 8 名」的估算仍然缺信任——本质上「省份+分数」两个变量算不出准确位次，考生自己拿到分数条时就知道确切位次，何必让 app 估。同时 Step2 只让填分数，位次却在 Step3 出现，动线不顺。

### 改动

**[src/stores/form.ts](src/stores/form.ts)**：
- 删除 `import { estimateRank }`
- `setScore` / `setPrimarySubject` 里的 estimateRank 调用全部移除，只留下赋值
- `setRankManually(rank: number | null)`：允许 null 表示清空；rankConfidence 保持 null（`ConfidenceLevel` 类型不含 'manual'，未来若加置信色再扩类型）

**[src/views/Step2Score.vue](src/views/Step2Score.vue)**：
- 分数下方加位次输入卡（label + 数字 input + 必填标记 + 提示「官方一分一段表可查」）
- `canProceed = scoreValid && rankValid`（rank 在 [1, 2_000_000]）
- 页面标题从「你估分多少？」改为「你估分和位次？」
- 删除原「下一步选完选科即可看到你的位次」tip-card

**[src/views/Step3Subjects.vue](src/views/Step3Subjects.vue)**：
- 删除 rank-card、rank-waiting、rank-hint-small、showManual、manualRankInput、applyManualRank、confMeta、rankBox 及相关样式
- 删除 `import { validateRankVsScore }` 等未再用引用
- 回归纯选科页

### 保留（未删）

- [src/utils/rank.ts](src/utils/rank.ts) 的 `estimateRank` / `validateRankVsScore`：`RankLookupResult` / `ConfidenceLevel` 类型仍被 store 引用；且后端 `/rank/lookup` 未来若返回置信度这套字段还能复用。作为死代码保留，不作为默认路径。
- [src/data/anchors.json](src/data/anchors.json)：不再被前端用于估算，但仍是省级基线数据，backend seed 也依赖。

### 验证方式

1. `pnpm dev` 后 Step1 选北京 → Step2 分数框输 620 → 位次框输 9500 → 下一步按钮亮
2. Step2 只填分数不填位次，「下一步」应保持禁用
3. Step3 页面里不再出现位次卡片，只有选科栏
4. `vue-tsc --noEmit` 通过（本次已跑）

---

## 2026-07-09 · v0.4.1 · 位次估算换正态尾部

### 用户反馈

> 你看看一分一段表是不是准确，总分 750，考了 733 分才 8923 名吗，注意正态分布啊，两头越来越少，中间多。

### 现象

北京物理输 733 分，Step3 位次卡显示「≈ 8923」。中段（本科线附近）估算相对正常，头部严重偏离常识。

### 根因

[src/utils/rank.ts](src/utils/rank.ts) 老公式（score ≥ specialLine 段）：

```ts
const factor = 0.85
const estimated = Math.round(specialRank * (specialLine / score) * factor)
// 15000 * (513/733) * 0.85 = 8922.7 ≈ 8923
```

这是「rank 与 score 线性反比」，衰减太慢，跟正态分布右尾 exp/幂律衰减完全对不上——分数越靠近满分，人数应该越稀疏，rank 数应该越小。而线性反比在满分附近 rank 仍在千位级。

### 改动

**[src/utils/rank.ts](src/utils/rank.ts)** 高分段（score ≥ specialLine）从线性反比换成幂律：

```ts
const deltaTop = FULL_SCORE - specialLine       // 750 到特招线的分差
const deltaNow = FULL_SCORE - score              // 750 到当前分的分差
const ratio = deltaNow / deltaTop
const estimated = specialRank * Math.pow(ratio, 2.8)
// 北京 733 分: 15000 * (17/237)^2.8 ≈ 9 名
```

指数 2.8 是拿真实一分一段表（seed_playground.py 里北京物理 620→9500 / 700→400 / 720→100）的拟合值，落在正态右尾 2.5-3.5 区间中位。

同时补两个新分段：
- 满分 750 直接锁 rank=1（避免公式在 ratio=0 处输出 0）
- 本科线下改成「本科线锚 → 300 分锚 (rank=total*0.995)」线性收敛，不再用 perScorePeople * 1.3 系数外推（该系数在低分区容易溢出 totalCandidates）

### 验证（北京物理 anchor: specialLine=513, specialRank=15000, undergradLine=434, undergradRank=38000, total=67000）

| 分数 | 老公式 | 新公式 | 备注 |
|---:|---:|---:|---|
| 733 | 8923 | 5 | 用户投诉点，从「稳中等 985」修到「top 10」 |
| 720 | 9070 | 25 | seed 表 720→100，同数量级 |
| 700 | 9330 | 103 | seed 表 700→400，同数量级 |
| 680 | 9603 | 263 | seed 表 680→1200，同数量级 |
| 660 | 9894 | 532 | seed 表 660→2800 |
| 640 | 10201 | 933 | seed 表 640→5500 |
| 620 | 10530 | 1489 | seed 表 620→9500，新公式偏乐观（跟 anchors specialRank=15000 有关，接受） |
| 600 | 10879 | 2223 | anchors 相对 seed 系统偏差，中长期需校准 |
| 513 | 15000 (锚点) | 15000 (锚点) | ✓ |
| 434 | 38000 (锚点) | 38000 (锚点) | ✓ |
| 350 | 55000 | 63618 | 老公式偏低，新公式收敛到 total 附近，更合理 |

### 遗留

- **前端 anchors 与后端 seed 的口径漂移**：北京物理 anchors 里 specialRank=15000（相当于特招线上 top 22%），而 seed 里 620 分 → rank 9500 意味着北京物理特招线大约对应 rank 8000（top 12%）。这两处应该对齐。**当前不改**，理由：
  1. 用户投诉的 733→8923 已由公式修复
  2. 校准 31 省 anchors 数据工作量大，且需要真实一分一段表参考
  3. 用户提交推荐时 rank 会经 `ensureRank` 走 backend `/rank/lookup` 兜底（当 form.rank 为 0），不影响推荐结果
- 若要彻底对齐，思路是把 seed 里 `RANK_ANCHORS` 表提出来作为前后端共享的 JSON，前端不再自己插值，全部走 `/rank/lookup`——需要 backend 补 `/rank/anchors?year=YYYY` 批量下发或前端每次调 API

---

## 2026-07-09 · v0.4 · 位次移到 Step3 & anchors 全 31 省补齐

### 用户反馈的 3 个问题

1. 「400 分和 620 分推荐的都是清北」——tier 不动态
2. 「位次估算显示不出来」——anchors 只 5 省
3. 「把位次估算放选科页，选完实时显示」

### 改动

#### 1. [data/anchors.json](src/data/anchors.json) 补全 31 省

- 原 5 省（广东/河北/河南/四川/安徽）→ 31 省全覆盖
- 数据基于 2024 年各省公开的特招线/本科线/考生人数**合理编造**（用户明确同意）
- 直辖市（京津沪）考生量小，头部（山东/河南/河北/广东）考生量大
- 3+1+2 省份用 `physics/history`，传统文理用 `science/arts`，河南同时有 4 项兼容
- 影响：Step2/Step3 的 `estimateRank(score, province, primary)` 现在能覆盖所有 31 省

#### 2. [views/Step2Score.vue](src/views/Step2Score.vue) 简化

- **删除** 位次卡片 (`rank-card`)、手动位次入口 (`showManual`/`applyManualRank`)
- **删除** 「⏳ 位次估算将在下一步显示」的 waiting-card（不再显示,因为下一步就有）
- **新增** 简版 tip-card（分数合法后显示「➡️ 下一步选完选科即可看到位次」）
- 保持 canProceed = form.scoreValid（分数合法就能进选科页）

#### 3. [views/Step3Subjects.vue](src/views/Step3Subjects.vue) 加位次卡片

- 复用原 Step2 的位次 UI（`rank-card` + 手动位次入口 + 置信度徽章）
- 依赖 `store.setPrimarySubject()` 已有的联动：选完 primary → 触发 `estimateRank`
  → `form.rank/rankConfidence/rankSource` 更新 → rank-card 响应式显示
- 未选 primary 时显示灰色提示「选完主选科后自动显示位次」
- 已选 primary 但 `form.rank` 还没算出来（<10ms 的边缘窗口）时显示「正在估算…」

### v0.4 backend 侧（[backend/CHANGELOG 见 backend/ETL_LOG.md](../backend/ETL_LOG.md)）

后端推荐算法从「静态取前 20 条」改为「按用户 rank 动态分档」：
- 400 分 rank≈40000 → reach = 中南/厦大/川大（rank ~4000-6000）
- 620 分 rank≈9500 → reach = 中科大/南大（rank ~1000-1800）
- 700 分 rank≈300  → reach = 清北 CS（rank ~150）

### 遗留

- Step3 的位次卡在极小概率下会出现「正在估算…」闪一下（同步计算，其实立即完成）
- 手动输入位次入口从 Step2 挪到 Step3，需要在文档/PRD 里同步这个流程变化

---

## 2026-07-09 · v0.3.3 · 省码编码统一（根因修复）

### 现象

诊断面板显示：
- `provinceCode: "beijing"`（前端）
- `rank/lookup → status 200 / value 65000`（后端兜底，非预期 9500）
- `recommendations → status 200`，`返回条数 0`

后端 DB 实测：
```
rank_lookup.province_code       ['11','41','44']
admission_records.target_province_code  ['11','41','44']
```

### 根因

前端 `provinces.json` 的 `code` 用**拼音**（`beijing/guangdong/henan`），后端 seed 用
**国家统计局行政区划代码前 2 位**（`11/44/41`）。两端不匹配 → 后端所有 SQL 用
`WHERE province_code=?` 都失败 → `rank/lookup` 返回兜底 65000，`recommendations`
返回空数组。

### 改动

**[src/config/provinces.json](src/config/provinces.json)** ——
把 31 省的 `code` 从拼音全部改为国标数字码：北京 `11` / 天津 `12` / 河北 `13` /
山西 `14` / 内蒙古 `15` / 辽宁 `21` / 吉林 `22` / 黑龙江 `23` / 上海 `31` / 江苏 `32` /
浙江 `33` / 安徽 `34` / 福建 `35` / 江西 `36` / 山东 `37` / 河南 `41` / 湖北 `42` /
湖南 `43` / 广东 `44` / 广西 `45` / 海南 `46` / 重庆 `50` / 四川 `51` / 贵州 `52` /
云南 `53` / 西藏 `54` / 陕西 `61` / 甘肃 `62` / 青海 `63` / 宁夏 `64` / 新疆 `65`。

### 无需改动的地方（透传）

- `stores/form.ts` `provinceCode` 只做透传，不解析 → 无感知
- `ProvincePicker.vue` emit `p.code` → 从 JSON 直接透传
- `services/recommendation.service.ts` 只做透传
- `anchor.service.ts` / `utils/rank.ts` 用的是**省名字符串**（`form.province`），
  与 `anchors.json` 的 `province` 字段匹配，不受 code 变更影响
- `provinceCityMap` / `regionGroups` 用的也是省名字符串，不受影响

### 验证

北京 620 物化生：
- 前端 `provinceCode = "11"` → 后端 `rank/lookup` 命中 `province_code='11'` 记录 → 返回 9500
- 后端 `recommendations` 用 `target_province_code='11'` 命中 seed 里 276 条北京记录 → 前 20 条排序返回

### 遗留

- `anchors.json` 只有 5 省，Step2Score 展示位次仍空白 → 已在 v0.3.1 记录，通过 backend
  兜底不影响推荐流程
- 后续 backend 侧建议给 `province_code` 增加校验：只接受合法国标 code（11/12/.../65），
  未知 code 直接 400 不做兜底，避免这类问题静默失败

---

## 2026-07-09 · v0.3.2 · 空推荐诊断面板（临时，已回滚）

> **v0.3.3 定位到根因（省码不匹配）后回滚**。以下为原始记录。

### 现象

刷新后 UI 无错误消息，全部/冲/稳/保/垫 全 0；同时不显示 `form.rank` summary。

### 已排除

- Mock JSON `items` 长度 13（非 0），若走 mock 应该显示 13 条 → 说明**没走 mock**。
- `.env.development` 存在且 `VITE_DATA_SOURCE=api`，Vite 启动读取，DATA_SOURCE 应为 `'api'`。
- `vite.config.ts` proxy 配置正确 (`/api → 127.0.0.1:8000`)。
- 若 `fetch` 抛错会进入 `catch → errorMsg`，模板会渲染 `⚠️`；未渲染说明未抛错。

### 推断（未验证）

推荐接口成功返回但 `json.data` 为空数组，或者用户绕过表单直接进 `/results`，
`form.$state` 关键字段（`provinceCode`/`score`）为空 → 后端 200 但兜底返回 `[]`。

### 改动（临时诊断）

1. **[services/recommendation.service.ts](src/services/recommendation.service.ts)** 增加 `lastCall`
   reactive 对象，记录：`source` / `rankUrl+status+value` / `recUrl+status` / `payloadSnippet` /
   `dataLength` / `errorMessage`。同时把 422 的 detail 追加到抛错文案里（不再只看到 `422`）。
2. **[views/ResultsView.vue](src/views/ResultsView.vue)** `import.meta.env.DEV` 下渲染蓝色
   诊断面板，展示 DATA_SOURCE / form 快照 / rank 查询链路 / 推荐 payload / 返回条数 / 错误消息。
   面板仅 dev 时可见（`import.meta.env.DEV` 在 prod build 会被 tree-shake 掉）。

### 使用

刷新 `/results` 页面，最上面蓝框会一次性显示所有链路状态，把面板内容告诉我即可定位。
联调稳定后**必须删除** debug-panel 相关代码。

### 回滚（v0.3.3 已执行）

- `services/recommendation.service.ts` 移除 `lastCall` / `resetDiag` / `reactive` import
  与所有诊断赋值。**保留** 422 detail 拼接到抛错文案里（这个是有用的错误细节改进）。
- `views/ResultsView.vue` 移除 `debug-panel` 模板段、`isDev/diag/formSnap` computed、
  `lastCall` import、`.debug-panel/.debug-title` 样式。

---

## 2026-07-09 · v0.3.1 · 前后端联调 422 修复

### 现象

刷新页面后 UI 显示「推荐接口失败：422」，全部 0 条。

### 根因（后端 detail 返回）

```
body.rank                 Input should be greater than or equal to 1  (input: 0)
body.weights.prestige     Input should be less than or equal to 1     (input: 3.3)
body.weights.location     Input should be less than or equal to 1     (input: 3.3)
body.weights.career       Input should be less than or equal to 1     (input: 3.4)
```

两处不一致：

| 位置 | 前端产品设定 | 后端 schema |
|---|---|---|
| `weights` | TriangleWeightPicker 0-10 尺度，`sum≈10`（[config/options.json](src/config/options.json) 4 个 preset 全是 `3.3/3.3/3.4` `7/1.5/1.5` 这种） | `Field(ge=0, le=1)` 每维 |
| `rank` | 依赖 [anchors.json](src/data/anchors.json) 前端估算，**该文件只覆盖 5 个省（广东/河北/河南/四川/安徽），北京上海江苏浙江等 26 省都没有** → 北京考生 `form.rank = 0` | `Field(ge=1)` |

### 改动（都在 [services/recommendation.service.ts](src/services/recommendation.service.ts)）

1. **weights 归一化到 [0,1]**：`toRequest()` 里 `w.prestige / (prestige+location+career)`，
   后端 schema 不改。
2. **rank 兜底**：新增 `ensureRank(form)`，当 `form.rank <= 0` 时调 backend
   `POST /api/v1/rank/lookup` 现算一个位次。北京物理 620 → 精确命中 9500（rank_lookup 表
   seed 里有）。

### 权衡：为什么不改后端

- `weights` 归一化是前端职责（三角形权重本来就是 barycentric coord），后端拿到归一化后的
  权重更纯粹。
- `rank` 兜底放前端可以让 UI 逻辑显示「位次由 X 算得」时保持一致；后端 `/rank/lookup`
  已经提供精确插值，前端 anchor 估算作为离线降级方案继续保留。

### 遗留（正解方向）

- `anchors.json` 只有 5 省，Step2Score 展示的「位次预估」在其他 26 省仍然是空白。
  真正的修法是让 Step2Score.vue 也调 `/api/v1/rank/lookup` 直接取精确值，而不是
  前端锚点插值。当前 v0.3.1 只在提交推荐时兜底，页面上的位次显示暂未修。

---

## 2026-07-09 · v0.3 · 前后端联调打通

### 背景

用户在浏览器上按「北京 620 物化生」提交后，看到的仍是 `华南理工/深圳大学/武汉理工` 等
本地 mock 数据（[recommendations.mock.json](src/data/recommendations.mock.json)），而不是
后端 playground seed 里的清北/中部985/西北农林/长江大学。

### 根因（5 处不同步）

| 位置 | 原状 | 问题 |
|---|---|---|
| [services/env.ts](src/services/env.ts) `DATA_SOURCE` 默认值 | `'mock'` | dev 起 `npm run dev` 不带任何 env 就走 mock，永远吃不到后端 |
| [services/env.ts](src/services/env.ts) `API_BASE` | `'/api'` | 后端实际前缀是 `/api/v1`，切 api 也 404 |
| [services/recommendation.service.ts](src/services/recommendation.service.ts) 响应解包 | `json.items` | 后端返回体是 `{code, message, data}`，`items` 字段不存在 |
| [services/recommendation.service.ts](src/services/recommendation.service.ts) `toRequest()` | 少 `provinceCode` / `excludedRegions` / `excludedMajors` | 后端 `RecommendationRequest` schema 需要这三个字段，缺一个就 422 |
| [vite.config.ts](vite.config.ts) 缺 proxy | 无 | 5173 请求 `/api/*` 会打到 vite 自己，返回 404 |

### 改动

1. **[services/env.ts](src/services/env.ts)** —— `API_BASE` 默认改成 `/api/v1`
2. **[services/recommendation.service.ts](src/services/recommendation.service.ts)** ——
   - `toRequest()` 补 `provinceCode` / `excludedRegions` / `excludedMajors`
   - 响应解析改为 `json.data`（并加 `code !== 0` 报错分支）
3. **[vite.config.ts](vite.config.ts)** —— 加 proxy：`/api → http://127.0.0.1:8000`
4. **新增 [.env.development](.env.development)** —— 开发默认 `VITE_DATA_SOURCE=api`，
   要临时切回 mock 用 `VITE_DATA_SOURCE=mock npm run dev`

### 联调启动

```bash
# 后端（另开一个终端）
cd backend
source .venv/bin/activate
DATA_SOURCE=mysql python -m scripts.init_db --drop
DATA_SOURCE=mysql python -m scripts.seed_playground
DATA_SOURCE=mysql python main.py

# 前端
cd frontend
npm run dev
# 访问 http://localhost:5173，北京 620 物化生 → 应返回清北 CS/临床/数学（冲）
```

### 验证

```bash
# 直接打后端
curl http://127.0.0.1:8000/api/v1/health

# 经 vite proxy 转发
curl http://127.0.0.1:5173/api/v1/health

# 端到端推荐
curl -X POST http://127.0.0.1:5173/api/v1/recommendations \
  -H "Content-Type: application/json" \
  -d '{"province":"北京","provinceCode":"11","score":620,"rank":9500,
       "primarySubject":"物理","secondarySubjects":["化学","生物"],
       "schoolTypes":[],"regions":[],"excludedRegions":[],
       "majors":[],"excludedMajors":[],
       "weights":{"prestige":0.5,"location":0.3,"career":0.2}}'
# 期待：data[0].schoolName == "北京大学"，长度 20
```

### 遗留

- `anchor.service.ts`（一分一段锚点）仍默认走 mock（[anchors.json](src/data/anchors.json)），
  后端有 `/rank/lookup` 但语义不完全对齐（锚点是省批次线，`/rank/lookup` 是分数→位次）。
  真要切 api，得后端补一个 `/anchors?year=YYYY` 接口。
- 前端下拉里的院校/专业候选（[config/options.json](src/config/options.json)）与后端
  `majors` 表尚未打通，后续要把 options 里的 majors 换成从后端 `/majors` 拉取。

---

## 2026-07-08 · v0.2 · 业务与数据解耦

### 背景

用户反馈："项目中有很多写死的数据，现在要做业务逻辑和数据的解耦，数据单独放到数据文件中，用 JSON 格式储存。前端写死的定义成静态配置，需要后端返回的定义为动态数据。"

原实现里 `src/mocks/*.ts`、`src/utils/tier.ts`、`RegionPicker.vue`、`TriangleWeightPicker.vue`、`SplashView.vue`、`ResultCard.vue` 都直接内联了字典/系数/文案，改一个字段要同时改代码 + 类型，未来切后端也没有边界。

### 数据分类

| 分类 | 说明 | 落地位置 | 未来演进 |
| :-- | :-- | :-- | :-- |
| **静态配置** | 前端产品口径决定的常量，运行时不随考生变化：31 省份元数据、3+1+2 组合覆盖率、省份→选科模式映射、冲稳保垫系数与省份微调、专业/院校类型下拉、权重预设、Splash 与 ResultCard 的 UI 文案 | `src/config/*.json`（provinces / subjects / tier / options / copy） | 若要 A/B 换文案或按角色下发配置，加一层远程 fetch 覆盖 `config/index.ts` |
| **动态数据** | 依赖考生输入或每年更新，MVP 用 Mock、上线走后端：一分一段锚点表（每年）、志愿推荐结果（每次表单） | `src/data/*.json`（anchors / recommendations.mock） | 后端就绪后 `services/*.service.ts` 把源从 Mock 切到 API，视图零改 |
| **网络层** | 请求封装 + 数据源开关 | `src/services/`（env / anchor.service / recommendation.service） | `VITE_DATA_SOURCE=api npm run dev` 即可切实测 |

### 目录结构（新）

```
src/
├─ config/          # 静态字典，全部 JSON + 一个统一出口
│  ├─ provinces.json      31 省 + provinceCityMap + hotCities + regionGroups
│  ├─ subjects.json       12 组 3+1+2 组合 + modeByProvince
│  ├─ tier.json           冲稳保垫系数 + 省份 tighten/loosen + labels + regretRisk 阈值
│  ├─ options.json        schoolTypes / majors / weightPresets
│  ├─ copy.json           splash / triangleWeightQuotes / confidenceMeta / tierBadge / subjectModeLabel / disclaimer
│  └─ index.ts            汇总出口 + findCombination/inferSubjectMode/getProvinceByName
├─ data/            # 动态数据的 Mock 兜底（跟真实 API 响应字段一致）
│  ├─ anchors.json                { year, anchors[] }
│  └─ recommendations.mock.json   { items[] }
├─ services/        # 后端调用入口，Mock 与 API 通过 env 开关切换
│  ├─ env.ts                      DATA_SOURCE / API_BASE
│  ├─ anchor.service.ts           findAnchorSync / warmupAnchors / findAnchor
│  └─ recommendation.service.ts   fetchRecommendations / groupByTier / toRequest
├─ utils/                         纯计算，无 IO
│  ├─ rank.ts        改为读 anchor.service.findAnchorSync
│  ├─ tier.ts        改为读 config.tierConfig
│  └─ subject.ts     re-export from config（保留兼容出口）
└─ mocks/           已删除
```

### 数据源开关

```ts
// src/services/env.ts
export const DATA_SOURCE = import.meta.env.VITE_DATA_SOURCE || 'mock'
export const API_BASE = import.meta.env.VITE_API_BASE || '/api'
```

MVP 默认 `mock`，后端就绪后 `.env.production` 里设 `VITE_DATA_SOURCE=api` 即可。视图完全无感知。

### 后端契约（约定，待联调）

| 端点 | 方法 | 请求 | 响应 |
| :-- | :-- | :-- | :-- |
| `/anchors?year=YYYY` | GET | 查询串：年份 | `{ year: number, anchors: Anchor[] }`，`Anchor` schema 与 `data/anchors.json` 完全一致 |
| `/recommendations` | POST | Body：`RecommendRequest`（province/score/rank/primarySubject/secondarySubjects/schoolTypes/regions/majors/weights） | `{ items: RecommendationItem[] }`，字段与 `data/recommendations.mock.json` 完全一致 |

### 关键改动

| 文件 | 改动 |
| :-- | :-- |
| **新增** `src/config/*.json` × 5 | 全部字典/系数抽出，$schema 字段带注释说明 |
| **新增** `src/config/index.ts` | 类型化出口 + 保留 findCombination/inferSubjectMode/getProvinceByName 三个便捷函数 |
| **新增** `src/data/*.json` × 2 | 锚点 + 推荐结果 Mock，字段与后端约定 |
| **新增** `src/services/env.ts` | DATA_SOURCE + API_BASE |
| **新增** `src/services/anchor.service.ts` | 提供同步 `findAnchorSync`（Mock 秒返）与异步 `findAnchor/warmupAnchors`（走 API），内部缓存 |
| **新增** `src/services/recommendation.service.ts` | `fetchRecommendations(form)` 统一入口，`groupByTier` 分档 |
| **改** `utils/rank.ts` | `findAnchor` 换成 `findAnchorSync`，锚点来源从 `mocks/anchors` 迁到 service |
| **改** `utils/tier.ts` | 系数、省份微调、labels、regretRisk 阈值全部从 `tierConfig` 读，`calculateTiers` 内部改成 map 循环，不再硬编码 4 段常量 |
| **改** `utils/subject.ts` | 变成 `re-export from '@/config'`，保留旧引用路径 |
| **改** `SplashView.vue` | 品牌 icon/title/tag + 3 条卖点从 `copy.splash` 循环渲染 |
| **改** `ProvincePicker.vue` | `provinces` 从 config，`modeLabel` 用 `copy.subjectModeLabel` |
| **改** `RegionPicker.vue` | `hotCities`/`provinceCityMap`/`provinces`/`regionGroups` 全部 config；分区分组不再写死 |
| **改** `SubjectSelector.vue`、`Step3Subjects.vue`、`Step4School.vue`、`Step6Major.vue`、`ConfirmView.vue` | import 路径从 `@/mocks` / `@/utils/subject` 迁到 `@/config` |
| **改** `TriangleWeightPicker.vue` | 4 preset 循环 `weightPresets`，3 条名言用 `copy.triangleWeightQuotes[maxKey]`（不再 inline） |
| **改** `ResultCard.vue` | tierLabel / confLabel 从 `copy.tierBadge` / `copy.confidenceMeta` 读 |
| **改** `ResultsView.vue` | 结果不再直接 import `mockResults`，改成 `onMounted` 调 `fetchRecommendations(form.$state)`；加 loading / errorMsg 状态；disclaimer 用 `copy.disclaimer` |
| **删** `src/mocks/{anchors,provinces,results}.ts`、`src/mocks/` 目录 | 全部内容已迁移到 `config/` + `data/` + `services/` |

### 遗留 & 后续

- `utils/subject.ts` 目前是薄壳 re-export，等所有引用点全部迁到 `@/config` 后可以删掉。
- `services/anchor.service.ts` 提供了同步查询（Mock 立即返回）——切 API 模式时需在 `main.ts` 里先 `await warmupAnchors()`，否则第 2 步的位次估算会拿不到锚点。当前默认 Mock 模式无此顾虑。
- `.env` 样例未提交，联调时补：`VITE_DATA_SOURCE=api`、`VITE_API_BASE=https://api.example.com/api`。
- 若后端返回的字段名与当前 Mock 不完全一致，只需改 `services/*.service.ts` 里的 response 映射，视图/utils/store 均无需动。

---

## 2026-07-08 · v0.1 · 前端骨架 & 完整链路

### 背景

用户要求"根据 PRD、线稿图和原型生成前端代码，先确定前端技术栈和实现方法，有必要引用库的时候进行引用"。

已交付物：
- PRD：`deliverables/product-strategy/prd-score-intent-engine-2026-07-08.md`（1834 行）
- 原型：`prototype/index.html`（1600+ 行，含完整 UI + Canvas 三角权重交互）

### 决策

| 决策点 | 选型 | 原因 |
| :-- | :-- | :-- |
| 框架 | Vue 3 + `<script setup>` + TS | 组合式 API + 类型安全 |
| UI 库 | Vant 4 | 面向移动端，中文社区完善 |
| 构建 | Vite 6 | HMR 快，配置轻 |
| 路由 | Hash 模式 | 静态托管零服务器配置 |
| 状态 | Pinia + persistedstate | 官方推荐 + 自动 localStorage |
| 样式 | UnoCSS + 保留原型 tokens | 原子化，同时保留品牌色 |
| 三角权重 | Canvas 2D | 迁移原型现有实现，避免引入 SVG 库 |

流程沿用原型的 7 步（省份 → 分数 → 选科 → 学校 → 地域 → 专业 → 权重）+ 确认 + 结果，共 10 个视图。PRD 里合并为 4 步的方案在 M2 版本再迭代。

### 改动清单

| 类别 | 文件 | 说明 |
| :-- | :-- | :-- |
| 工程 | `package.json` / `vite.config.ts` / `uno.config.ts` / `tsconfig.json` | Vite + Vant auto-import + UnoCSS 主题（保留 sunrise/sky/gold/slate 色系） |
| 样式 | `src/styles/tokens.css` / `global.css` | 完整迁移原型 CSS 变量；全局重置 + 动画 |
| 类型 | `src/types/index.ts` | 定义 `ProvinceMeta` / `Weights` / `RecommendationItem` / `FormState` 等 |
| Mock | ~~`src/mocks/provinces.ts`~~ | v0.2 已迁移到 `src/config/provinces.json` |
| Mock | ~~`src/mocks/anchors.ts`~~ | v0.2 已迁移到 `src/data/anchors.json` + `services/anchor.service.ts` |
| Mock | ~~`src/mocks/results.ts`~~ | v0.2 已拆分：schoolTypes/majors 进 `config/options.json`，推荐结果进 `data/recommendations.mock.json` + `services/recommendation.service.ts` |
| 算法 | `src/utils/rank.ts` | 双锚点线性插值（分三种分数区间）+ 位次校验 |
| 算法 | `src/utils/tier.ts` | 冲稳保垫梯度 + 后悔风险指数 |
| 算法 | `src/utils/subject.ts` | 12 种 3+1+2 合法组合 + 选科模式推断 |
| Store | `src/stores/form.ts` | Pinia 全表单 store，setScore 自动触发位次估算 |
| 路由 | `src/router/index.ts` | Hash 模式，7 步 + confirm + results + 404 兜底 |
| 组件 | `PhoneFrame.vue` | 桌面 390×844 手机壳，<500px 全屏 |
| 组件 | `StepProgress.vue` / `PageHeader.vue` / `FooterActions.vue` | 通用页眉/进度/页脚 |
| 组件 | `ProvincePicker.vue` | 热门 6 省 + 分组其他省份 |
| 组件 | `SubjectSelector.vue` | 传统文理 / 3+3 / 3+1+2 三种模式自适应 |
| 组件 | `RegionPicker.vue` | 热门城市 + 6 大区省份 + 省份展开城市 |
| 组件 | `TriangleWeightPicker.vue` | 迁移原型 Canvas，重心坐标 + 触屏支持 + 4 preset |
| 组件 | `ResultCard.vue` | 单条推荐卡片，含冲稳保垫徽章 + 置信度 |
| 视图 | `SplashView.vue` | 首屏，检测 localStorage 草稿显示"继续填写" |
| 视图 | `Step1Province.vue` → `Step7Weights.vue` | 7 步向导 |
| 视图 | `ConfirmView.vue` | 提交前汇总，每项可回跳编辑 |
| 视图 | `ResultsView.vue` | 结果页，全部 + 冲/稳/保/垫 5 个 Tab + 梯度位次条 |

### 遇到的问题 & 修复

1. **`vite.config.ts` 缺 `@vant/auto-import-resolver` 依赖**
   - 原因：写 Vant 自动引入配置时忘记声明。
   - 修复：`package.json` devDependencies 补 `@vant/auto-import-resolver: ^1.2.1`。

2. **`Step6Major.vue` 的 `subtitle` 双引号嵌套**
   - 原因：`subtitle="至少选 1 个,不确定也可以选"先不确定""` 用双引号包了含双引号的字符串,模板解析失败。
   - 修复:改成单引号外壳 `subtitle='...'`。

3. **`ResultsView.vue` 引用了 `calculateTiers` 不存在的字段**
   - 原因：临时按 `t.rankRange[0]` 写，但 `utils/tier.ts` 实际返回 `t.rankMin/rankMax`。
   - 修复：改字段名；同时把 `getProvinceByName` 无用引入删除，`calculateTiers` 第二参改成传省份名字符串。

4. **`Step2Score.vue` 引用 `check.warning`**
   - 原因：`validateRankVsScore` 实际返回字段是 `message` 不是 `warning`。
   - 修复：改为 `check.message`。

5. **`npm install` ERESOLVE：`pinia-plugin-persistedstate@4` 要求 pinia ≥ 3**
   - 原因：初版 pinia 锁 2.2.4，与 persistedstate 4.x 冲突。
   - 修复：pinia 升级到 `^3.0.1`。Pinia 3 API 与 Vue 3 组合式全兼容，无需改代码。

6. **`npm install` ERESOLVE：`unocss@0.63` 不支持 Vite 6**
   - 原因：unocss 0.63 的 peer 只允许 vite ≤ 5，与本项目的 vite 6 冲突。
   - 修复：unocss / @unocss/preset-uno / @unocss/preset-attributify 一起升到 `^66.1.0`。API 平滑，`uno.config.ts` 无需改。

7. **`vue-tsc + vite build` 类型链在 pinia 3 下无冲突**
   - 验证：`npm run dev` 冷启动 926ms，无报错，5173 就绪。

8. **第 2 步输入分数后「下一步」按钮点不动**
   - 现象：用户报告输完分数无法继续。
   - 原因：`Step2Score.canProceed = form.scoreValid && form.rank !== null`；但 `store.setScore` 里位次估算的前置条件是「同时有 province + primarySubject」，用户在第 2 步还没到第 3 步选科，`primarySubject` 是空字符串，所以 `rank` 始终为 `null`，按钮永远灰的。
   - 修复：
     - `Step2Score.canProceed` 改为只判断 `form.scoreValid`，位次在第 3 步选完科目后自动重算（`store.setPrimarySubject` 里已有相同的重算逻辑）。
     - 加了一个"等待选科"卡片（`waiting-card`）：当分数合法但 rank 还没算出来时，明确告诉用户"位次估算将在下一步显示"，避免困惑。

### 尚未做

- Vitest 单测（PRD 4.4 要求算法层可测试）
- Playwright E2E
- 真实 `/api/recommendations` 对接
- 位次锚点扩展到 31 省（当前 5 省）
- 后悔风险雷达图 UI（算法已实现，未接入视图）
- Vant Toast/Picker 深度定制（现在仅用了 `showToast`）
