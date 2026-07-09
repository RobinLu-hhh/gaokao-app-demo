# 后悔档案馆 · 前端

高考志愿填报推荐 APP 的前端实现（MVP）。基于 PRD 4 步向导（拆解为 7 个引导步骤）+ 结果页，完整跑通「省份 → 分数 → 选科 → 学校/地区/专业偏好 → 三角权重 → 推荐结果」全链路。

## 技术栈

| 层 | 选型 | 说明 |
| :-- | :-- | :-- |
| 框架 | Vue 3 `<script setup>` + TypeScript | 组合式 API，强类型 |
| 构建 | Vite 6 | HMR 快 |
| UI 库 | Vant 4 | 移动端组件（Toast、Picker、NumberKeyboard 备用） |
| 原子样式 | UnoCSS | 保留原型的 CSS 变量作为主题 |
| 状态 | Pinia + pinia-plugin-persistedstate | localStorage 自动持久化 |
| 路由 | Vue Router 4（Hash 模式） | 静态部署零后端配置 |
| 特殊组件 | Canvas 2D API | 三角权重画布（barycentric 坐标） |

## 目录

```
src/
  components/           # 复用组件
    PhoneFrame.vue      # 390x844 手机外壳（<500px 全屏）
    StepProgress.vue    # 顶部进度条
    PageHeader.vue      # 页眉（含步骤标记）
    FooterActions.vue   # 底部返回/保存/下一步
    ProvincePicker.vue  # 省份选择（热门 + 分组）
    SubjectSelector.vue # 选科（3+3 / 3+1+2 / 文理自适应）
    RegionPicker.vue    # 地域（热门城市 + 分区省份 + 展开城市）
    TriangleWeightPicker.vue  # 三角权重画布
    ResultCard.vue      # 推荐结果卡片
  views/
    SplashView.vue      # 首屏
    Step1Province.vue → Step7Weights.vue
    ConfirmView.vue     # 提交前信息确认
    ResultsView.vue     # 推荐结果（冲/稳/保/垫 分组 Tab）
  stores/form.ts        # 全表单 Pinia store（含 localStorage 持久化）
  utils/
    rank.ts             # 双锚点线性插值（分数 → 位次）
    tier.ts             # 冲稳保垫梯度 + 后悔风险指数
    subject.ts          # 3+1+2 合法组合表 + 选科模式推断
  mocks/
    provinces.ts        # 31 省份元数据 + 省市联动表
    anchors.ts          # 2024 各省特控线/本科线锚点
    results.ts          # 13 条 Mock 推荐结果
  types/index.ts        # 全局类型定义
  styles/
    tokens.css          # 设计 tokens（迁自原型 HTML）
    global.css          # 全局重置 + 动画
  router/index.ts
  main.ts
```

## 快速开始

```bash
cd frontend

# 安装依赖
npm install
#   或 pnpm install / yarn

# 启动开发服务器
npm run dev
# 访问 http://localhost:5173

# 类型检查
npm run typecheck

# 生产构建（输出到 dist/）
npm run build

# 预览构建产物
npm run preview
```

## 关键实现细节

### 1. 位次反查算法（`utils/rank.ts`）

分三种情况：

- 分数 ≥ 特控线 → 高分外推（factor 0.85）→ 置信度 orange
- 本科线 ≤ 分数 < 特控线 → 双锚点线性插值 → 置信度 yellow
- 分数 < 本科线 → 低分外推（factor 1.3）→ 置信度 orange

用户可手动输入实际位次覆盖估算值，偏差 > 30% 时弹出二次确认。

### 2. 冲稳保垫算法（`utils/tier.ts`）

基础系数：
- 冲刺 `reach`：[0.85, 0.95]
- 匹配 `match`：[0.95, 1.10]
- 保底 `safety`：[1.10, 1.30]
- 兜底 `floor`：[1.30, 1.60]

省份修正：河南/山东/广东 tighten +0.03；北京/上海/天津 loosen +0.03。

### 3. 三角权重画布（`components/TriangleWeightPicker.vue`）

- Canvas 2D 绘制，重心坐标（barycentric coordinates）映射拖动位置到三维权重
- 支持鼠标 + 触屏，DPR 自适应
- 权重归一化到总和 10，最小值兜底 0.3
- 4 个 preset：名校光环 / 就业至上 / 换个城市 / 均衡

### 4. 表单持久化

Pinia store 通过 `pinia-plugin-persistedstate` 自动写 `localStorage`（key = `regret-archive-form`），刷新页面/关闭浏览器后可继续填写。首屏检测到有进度会显示"继续填写"入口。

### 5. 桌面/移动响应式

`PhoneFrame` 组件在 >500px 显示为 390×844 手机外壳（模拟 iPhone），<500px 全屏铺满 `100dvh`，自动隐藏状态栏。

## 待补事项

- 单元测试（Vitest）：算法层 utils 覆盖率优先
- E2E 测试（Playwright）：核心 7 步流程
- 真实推荐 API 对接：目前 `mockResults` 是硬编码 13 条，需替换为 `/api/recommendations`
- 位次锚点数据扩展：目前只有 5 省，需覆盖全部 31 省
- 后悔风险雷达图（PRD 3.2.4，已在 `utils/tier.ts` 实现风险等级计算，UI 未接入）

详细改动记录见 [IMPLEMENTATION_LOG.md](./IMPLEMENTATION_LOG.md)。
