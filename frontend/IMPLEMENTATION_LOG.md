# 前端实现日志

> 记录每一次改动的问题/原因/结果。按时间倒序。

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
