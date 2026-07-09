# 数据 ETL / Playground Seed 变更记录

> 定位：后端数据侧「改动 → 原因 → 影响」的时间线，替代散落在 commit message 里的解释。
> 与 [README.md](README.md) 分工：README 讲怎么用，本文讲这条路怎么走出来的。

## 2026-07-09 · v0.4 · 推荐算法按 rank 动态分档

### 现象

前端反馈：北京不管输 400 分还是 620 分，返回的前 20 条都是清北+同一组 985/211。
用户投诉「400 分能上北大」。

### 根因

[app/repositories/recommendation_repo.py](app/repositories/recommendation_repo.py)
v0.3 阶段 2 的实现是「按 target_province_code + year 过滤 + display_order 排序 + 取前
20 条」——完全不看用户 rank，seed 时预标注的 tier / display_order 全是静态的。

seed 里 display_order 是按「3 冲 + 8 稳 + 6 保 + 3 垫」平衡好的，但这个「稳」是相对
北京 rank≈9500 的画像考生。所有考生都收到同一组结果。

### 改动

[app/repositories/recommendation_repo.py](app/repositories/recommendation_repo.py)
`query_for_user(session, province_code, user_rank, year=2025)`：

1. 拿到该省该年**所有** admission_records
2. 对每条按 `_classify(user_rank, top, bottom)` 动态分档：
   - `bottom < user_rank * 0.15` → 超纲，不推荐（避免 400 分冲清北）
   - `0.15 * user_rank ≤ bottom < 0.7 * user_rank` → **reach**
   - `0.7 * user_rank ≤ bottom < 1.5 * user_rank` → **match**
   - `1.5 * user_rank ≤ bottom < 2.5 * user_rank` → **safety**
   - `bottom ≥ 2.5 * user_rank` → **floor**
3. 每档按 `_score_distance` 排序，取 `TIER_QUOTA = {reach:3, match:8, safety:6, floor:3}`
4. 若某档不足配额，从其他档 leftover 池按距离顺序补齐到 20 条
5. `admission_probability` / `confidence` / `reason` 都根据**动态** tier 生成，不再读
   seed 里预标注的静态字段

### [app/api/recommendations.py](app/api/recommendations.py) 同步

`create_recommendations` 把 `req.rank` 透传给 `repo.query_for_user(user_rank=req.rank)`。

### 验证

同一北京物化生 3 档分数：
| 分数 | rank | reach（示例） | floor（示例） |
|---|---|---|---|
| 400 | 40000 | 中南 CS / 厦大会计 / 川大口腔 | 北京城市学院 护理 |
| 620 |  9500 | 中科大 数学 / 南大 经济 / 中科大 物理 | 北京城市学院 护理 |
| 700 |   300 | 北大 CS / 清华 CS / 北大 临床 5+3 | 长江大学 汉语言 |

400 分不再冲清北，700 分自然对上清北头部。

### 后续

- seed 里 `tier` / `display_order` / `admission_probability` / `confidence` / `reason`
  五个字段现在在 API 层完全被忽略（动态生成），可以在下次 rebuild seed 时删掉，
  或改成「历史备份基线」用于回归对比。当前保留不改，避免 schema 变动。
- 若要接入真实概率模型（阶段3+），把 `_probability_for_tier` 换成基于分数差 σ 的
  高斯 CDF 即可。

---


---

## v0.3-playground · 一键灌完整测试数据（2026-07-09）

### 背景

阶段2 完成 MySQL 落地后，Repository 层跑通了，但 `scripts/seed.py` 只灌了
**广东 6 条冲稳保样本**。切换 province / year / 试推荐时前端立刻返回空数组，
体验很糟。真实 ETL（从 `高考志愿填报数据库/*.md` 抽 6000+ 学校数据）短期做不完，
先要一份「不追求真实但能全流程跑通」的 playground 数据。

### 用户诉求（原话）

> 那如果我不要求了真实数据了，我就在家做着玩，你能把我把表建好，然后数据全部弄好吗，
> 可以参考 markdown 文件夹，要是没有的数据就自己编，但是要合理。

### 改动清单

| 文件 | 类型 | 说明 |
|---|---|---|
| [app/db/models.py](app/db/models.py) | 新增 `Major` 表 | 60 个热门专业主档，前端筛选/展示用；不动 v0.2 已有的 wide-table 结构 |
| [scripts/seed_playground.py](scripts/seed_playground.py) | 新脚本 | 一次性灌满 majors + rank_lookup + admission_records，幂等 |

### 数据规模

一次 `python -m scripts.seed_playground` 后：

| 表 | 行数 | 覆盖范围 |
|---|---:|---|
| provinces | 5 | 复用 mock_data，广东/河南/北京/四川/江苏 |
| majors | 60 | 8 大门类：工25 / 理8 / 医6 / 文6 / 经5 / 管5 / 法2 / 教3 |
| rank_lookup | 842 | 北京/广东/河南 × 物理+历史 × 2024/2025 × 每 5 分一档 |
| admission_records | 828 | 每省 276 条：清北 / 华五 / 头部985 / 中部985 / 尾部985 / 头部211 / 中部211 / 尾部211 / 强势双非 / 省属公办 / 民办 |

### 关键设计

**1. tier 预标注 —— 锚定「典型北京 2025 物理 620/位次 9500 考生」**

v0.2 recommender 简化为「按 province + year 取 20 条 order by display_order」，
不做运行时 tier 计算。所以 seed 阶段就要把 tier 定好，且要保证「典型考生」看到的
top 20 覆盖 reach / match / safety / floor 全 tier。

阈值规则（相对典型考生位次）：

```
reach:  rank_bottom < user_rank * 0.85     （分数比考生高）
match:  rank_top <= user_rank <= rank_bottom
safety: rank_top > user_rank * 1.4
floor:  rank_top > user_rank * 3            （兜底）
```

三省锚点：北京 9500 / 广东 8200 / 河南 12000（对齐 mock_data._RANK_TABLE 620 分位次）。

**2. display_order 均衡分配 —— top 20 覆盖所有 tier**

原始 tier 分布是 133 reach / 94 match / 34 safety / 15 floor（北京），
naive 按 tier 排前面 20 条会全是 reach。改成 `balance_display_order()`：

- 前 20 位固定配比：**3 reach + 8 match + 6 safety + 3 floor**
- 每 tier 内按 admission_probability 降序
- 剩余 250+ 条按 tier + prob 顺序追加到 21+ 位

北京 620 分推荐实测：清北 CS/临床/数学 → 天大/大连理工/吉大稳档 → 西北农林/河海保底 → 长江大学兜底。

**3. 学校分数 clamp —— 避免虚高**

初版清华 CS = 700 (base) + 25 (offset) = 725 分，超出真实录取线太多。
最终版：`major_score = min(710, base + offset)`，保证顶级学校也不超过 710。

**4. 位次反向计算 —— major 位次比学校中位数好**

`major_rank = school.base_rank_bj * (1 - major.offset * 0.015)`：
计算机 offset +25 → 位次 * 0.625（比学校中位数好 37.5%）；农学 offset -15 → 位次 * 1.225。

### 关键踩坑

| 时间 | 问题 | 排查 | 修复 |
|---|---|---|---|
| 2026-07-09 | 首次跑 recommend API 500 | `pydantic ValidationError: '公办本科' not in Literal` | schemas.py 只允许 `985/211/双一流/公办/民办`，seed 里的 `公办本科`/`民办本科` 全改成 `公办`/`民办` |
| 2026-07-09 | top 20 全是 reach，无 match/safety/floor | 排序策略问题 | 新增 `balance_display_order`，前 20 位按 3+8+6+3 硬分配 |
| 2026-07-09 | 清北 CS ref=725 分不合理 | major_score 无上界 | `min(710, base + offset)` clamp |

### 复跑

```bash
cd backend
source .venv/bin/activate
DATA_SOURCE=mysql python -m scripts.init_db --drop      # 重建 4 张表（provinces / majors / rank_lookup / admission_records）
DATA_SOURCE=mysql python -m scripts.seed_playground     # 一键灌数据
```

### 验证方法

```bash
# 1. 健康检查
curl http://127.0.0.1:8000/api/v1/health

# 2. 位次查询：北京物理 620 → 应精确命中 9500
curl -X POST http://127.0.0.1:8000/api/v1/rank/lookup \
  -H "Content-Type: application/json" \
  -d '{"provinceCode":"11","primarySubject":"物理","score":620,"year":2025}'

# 3. 推荐：应返回 20 条，tier 分布 3 reach + 8 match + 6 safety + 3 floor
curl -X POST http://127.0.0.1:8000/api/v1/recommendations \
  -H "Content-Type: application/json" \
  -d '{"province":"北京","provinceCode":"11","score":620,"rank":9500,
       "primarySubject":"物理","secondarySubjects":["化学","生物"],
       "schoolTypes":[],"regions":[],"excludedRegions":[],"majors":[],"excludedMajors":[],
       "weights":{"prestige":0.5,"location":0.3,"career":0.2}}'
```

---

## 阶段3 演进（尚未启动）

- **动态 tier 计算**：recommender 接受 `user_rank`，运行时按阈值算 tier，去掉 seed 里预标注
- **真实数据 ETL**：从 `高考志愿填报数据库/03_大学招生计划` 抽 6000+ 学校 × 分省数据
- **一分一段覆盖 31 省**：现在只有北京/广东/河南；真上线要全省覆盖
- **多年份**：现在只有 2024/2025 两年，出分季需要覆盖近 5 年趋势
