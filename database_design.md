# 高考志愿填报数据库 · 表结构设计

> 编制日期：2026-07-08
> 数据源：`高考志愿填报数据库/` 全部 Markdown 文件（01 分数线 / 02 位次表 / 03 招生计划 / 04 专业招生详情）
> 目标：以最少的表数量支撑「按分数位次筛校—按专业反查院校—按选科过滤—按学校查详情」四大查询场景

---

## 一、数据源分析

### 1.1 目录结构与文件类型

| 一级目录 | 内容概览 | 关键字段 |
|---|---|---|
| `01_各省分数线/{2025,2026}/` | 31 省逐省批次控制线（本科/一本/二本/特招线/专科） | 省 × 年 × 批次 × 科类 × 分数 |
| `02_各省位次表/{2025,2026}/` | 一分一段表关键节点、特控线/本科线对应位次、600 分+人数 | 省 × 年 × 科类 × 分数 → 累计位次 |
| `03_大学招生计划/2025_实际录取/` + 四张速查表 | 985/211/双一流/行业特色院校在各省的最低分/最低位次 | 学校 × 省 × 年 × 科类 → 门槛分数/位次 |
| `03_大学招生计划/2026_招生计划/` | 分省本科招生前 100 高校总计划、地方专项、中外合作 | 学校 × 目标省 × 年 → 招生总数 + 特殊类型 |
| `04_专业招生详情/2026/{985/211/双一流/强势双非}/{校名}.md` | 逐校专业招生人数、专业组、选科要求、拔尖班 | 学校 × 专业 × 省 × 年 → 招生数 + 选科 |
| `04_专业招生详情/2026/2026年985高校专业选科要求对照表.md` | 39 所 985 分专业选科要求；12 种选科组合覆盖率 | 学校 × 专业 → 选科要求 |
| `04_专业招生详情/2026/2026年强基计划招生指南.md` | 39 所强基高校 × 强基专业 × 各省入围分 | 学校 × 强基专业 × 省 → 入围分 |

### 1.2 核心实体识别

从上述数据源可以抽象出 **7 个核心实体**：

1. **省份 (Province)** — 31 省份，含选科模式、投档模式、考试院官网
2. **大学 (School)** — 高校主档，含 985/211/双一流标签、办学性质、城市
3. **专业 (Major)** — 专业词典，含学科门类、新专业标识、别名
4. **批次控制线 (BatchLine)** — 事实：省 × 年 × 批次 × 科类 → 分数
5. **一分一段 (RankLookup)** — 事实：省 × 年 × 科类 × 分数 → 累计位次
6. **招生计划 (Plan)** — 事实：学校 × 专业 × 省 × 年 → 招生数（含总量与专业级两个粒度）
7. **录取门槛 (AdmissionStat)** — 事实：学校 × 省 × 年 × 科类 → 最低分/最低位次

外加两个衍生表：**专业选科要求 (MajorSubjectRequirement)** 和 **强基入围分数线 (StrongBaseThreshold)**，共 **11 张表**。

### 1.3 设计原则

1. **元数据与事实分离**：`provinces / schools / majors` 一次入库多次引用；分数、位次、招生、录取按年份增量入库。
2. **多年份共存**：所有事实表带 `year` 字段，2025 与 2026 数据同表并存，便于位次交叉对比。
3. **NULL 友好**：MD 数据大量残缺（约数 `~1800`、"待补充"），事实字段一律可空，宽松灌入。
4. **多标签属性拆字段**：`is_985 / is_211 / is_double_first_class` 三个布尔 + `tags` JSON，避免单值 `level` 承载多标签。
5. **命名统一**：全表科类字段统一叫 `subject_track`（取值 `物理/历史/理科/文科/综合`）。
6. **唯一约束防 NULL 陷阱**：涉及可空列的联合唯一约束，用生成列 `COALESCE(col, '')` 兜底，避免 MySQL 「NULL != NULL」双写。

---

## 二、ER 关系图（Mermaid）

```mermaid
erDiagram
    provinces ||--o{ province_batch_lines : "1省N批次线"
    provinces ||--o{ rank_lookup : "1省N分数点"
    provinces ||--o{ province_score_ranks : "1省N锚点"
    provinces ||--o{ school_province_plans : "作为目标省"
    provinces ||--o{ school_major_plans : "作为目标省"
    provinces ||--o{ school_province_admission_stats : "作为目标省"
    provinces ||--o{ strong_base_thresholds : "作为目标省"

    schools ||--o{ school_province_plans : "学校招生总量"
    schools ||--o{ school_major_plans : "学校专业级招生"
    schools ||--o{ school_province_admission_stats : "学校录取门槛"
    schools ||--o{ major_subject_requirements : "学校专业选科"
    schools ||--o{ strong_base_thresholds : "强基学校"

    majors ||--o{ school_major_plans : "跨校专业聚合"
    majors ||--o{ major_subject_requirements : "跨校选科聚合"
    majors ||--o{ strong_base_thresholds : "强基专业"

    provinces {
        varchar code PK "省份编码"
        varchar name "省份名"
        varchar subject_mode "选科模式"
        varchar admission_mode "投档模式"
        varchar gaokao_office_url "考试院官网"
    }

    schools {
        varchar code PK "拼音短码"
        varchar name UK "学校名"
        varchar province "所在省"
        varchar city "所在市"
        bool is_985
        bool is_211
        bool is_double_first_class
        varchar type "类型"
        json tags "标签集合"
    }

    majors {
        varchar code PK "专业代码或slug"
        varchar name "专业名"
        varchar category "学科门类"
        bool is_hot
        bool is_new_in_2026
    }

    province_batch_lines {
        int id PK
        varchar province_code FK
        smallint year
        varchar batch "批次"
        varchar subject_track "科类"
        smallint score
        int rank_at_line
    }

    rank_lookup {
        int id PK
        varchar province_code FK
        smallint year
        varchar subject_track
        smallint score
        int cumulative_rank
    }

    school_province_admission_stats {
        int id PK
        varchar school_code FK
        varchar target_province_code FK
        smallint year
        varchar subject_track
        smallint min_score
        int min_rank
        varchar tier_hint
    }

    school_major_plans {
        int id PK
        varchar school_code FK
        varchar major_code FK
        varchar target_province_code FK
        smallint year
        varchar subject_track
        smallint enrollment_count
        smallint min_score
        int min_rank
        varchar professional_group_code
    }
```

**读法**：
- 一张 `provinces` 记录被 7 张事实/衍生表以 `province_code` 引用。
- 一张 `schools` 记录被 5 张表以 `school_code` 引用。
- 「学校 × 目标省 × 年 × 科类」是最常见的组合外键。

---

## 三、11 张表清单

| # | 中文名 | 英文表名 | 层级 | 主要粒度 |
|---|---|---|---|---|
| 1 | 省份主档 | `provinces` | 元数据 | 一省一行 |
| 2 | 学校主档 | `schools` | 元数据 | 一校一行 |
| 3 | 专业主档 | `majors` | 元数据 | 一专业一行 |
| 4 | 分省批次控制线 | `province_batch_lines` | 事实 | 省 × 年 × 批次 × 科类 |
| 5 | 一分一段表 | `rank_lookup` | 事实 | 省 × 年 × 科类 × 分数 |
| 6 | 分省关键位次锚点 | `province_score_ranks` | 事实 | 省 × 年 × 科类 × 锚点 |
| 7 | 学校×省招生总计划 | `school_province_plans` | 事实 | 学校 × 目标省 × 年 × 批次 |
| 8 | 学校×专业×省招生详情 | `school_major_plans` | 事实 | 学校 × 专业 × 目标省 × 年 |
| 9 | 学校×省实际录取门槛 | `school_province_admission_stats` | 事实 | 学校 × 目标省 × 年 × 科类 |
| 10 | 专业选科要求 | `major_subject_requirements` | 衍生 | 学校 × 专业 × 年 |
| 11 | 强基计划入围分数线 | `strong_base_thresholds` | 衍生 | 学校 × 专业 × 省 × 年 |

---

## 四、每张表的 DDL 与详细说明

### 4.1 `provinces` — 省份主档

```sql
CREATE TABLE provinces (
    code                VARCHAR(4)    NOT NULL COMMENT '省份行政编码（GB/T 2260），如 44=广东',
    name                VARCHAR(32)   NOT NULL COMMENT '省份中文名',
    subject_mode        VARCHAR(32)   NOT NULL COMMENT '选科模式：new_3plus1plus2 / new_3plus3 / traditional',
    admission_mode      VARCHAR(32)   NOT NULL COMMENT '投档模式：major_group_parallel / professional_parallel / school_parallel',
    batch_count         TINYINT       NOT NULL DEFAULT 2 COMMENT '本科录取批次数（2 或 3）',
    is_hot              BOOL          NOT NULL DEFAULT FALSE COMMENT '是否高流量热门省（首页展示用）',
    gaokao_office_url   VARCHAR(255)  NULL COMMENT '省教育考试院官网',
    total_examinees     INT           NULL COMMENT '当年考生总数（可留空）',
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (code),
    UNIQUE KEY uk_name (name)
) COMMENT='31 省份主档';
```

**字段说明**：
- `code`：使用 GB/T 2260 两位行政编码（`11` 北京、`44` 广东、`51` 四川…），主键。
- `subject_mode`：驱动"选科过滤"逻辑；`new_3plus1plus2` 为主流新高考，`traditional` 为西藏等尚未改革省份。
- `admission_mode`：`major_group_parallel`（专业组平行志愿）、`professional_parallel`（专业+院校平行）会影响填报单元。

**索引**：主键 `code`，唯一 `name`。

#### 示例数据

| code | name | subject_mode | admission_mode | batch_count | is_hot | gaokao_office_url | total_examinees |
|---|---|---|---|---|---|---|---|
| `44` | 广东 | new_3plus1plus2 | major_group_parallel | 2 | true | https://eea.gd.gov.cn | 780000 |
| `41` | 河南 | traditional | school_parallel | 3 | true | https://www.heao.com.cn | 1400000 |
| `51` | 四川 | new_3plus1plus2 | major_group_parallel | 2 | true | https://www.sceea.cn | 800000 |
| `11` | 北京 | new_3plus3 | major_group_parallel | 2 | true | https://www.bjeea.cn | 51000 |
| `37` | 山东 | new_3plus3 | professional_parallel | 2 | true | https://www.sdzk.cn | 720000 |

---

### 4.2 `schools` — 学校主档

```sql
CREATE TABLE schools (
    code                    VARCHAR(32)   NOT NULL COMMENT '拼音短码，如 thu/pku/sysu',
    name                    VARCHAR(64)   NOT NULL COMMENT '学校标准名',
    province                VARCHAR(16)   NULL     COMMENT '学校所在省',
    city                    VARCHAR(32)   NULL     COMMENT '学校所在城市',
    is_985                  BOOL          NOT NULL DEFAULT FALSE COMMENT '是否 985 工程',
    is_211                  BOOL          NOT NULL DEFAULT FALSE COMMENT '是否 211 工程',
    is_double_first_class   BOOL          NOT NULL DEFAULT FALSE COMMENT '是否双一流',
    nature                  VARCHAR(16)   NULL     COMMENT '办学性质：公办/民办/中外合作',
    type                    VARCHAR(16)   NULL     COMMENT '类型：综合/理工/师范/医药/财经/政法/农林/军事/艺术/体育/民族/语言',
    tags                    JSON          NULL     COMMENT '扩展标签：["C9","华五","国防七子","强211"]',
    official_admission_url  VARCHAR(255)  NULL     COMMENT '官方招生网',
    source_file             VARCHAR(255)  NULL     COMMENT 'MD 溯源文件路径',
    created_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (code),
    UNIQUE KEY uk_name (name),
    KEY idx_flags (is_985, is_211, is_double_first_class),
    KEY idx_prov_city (province, city),
    KEY idx_type (type)
) COMMENT='全国高校主档';
```

**字段说明**：
- `code`：拼音短码作为主键（`thu`、`pku`、`sjtu`、`nwafu`…），稳定且易读。
- `tags`：JSON 数组承载「C9 / 华五 / 国防七子 / 强211 / 医学院 / 军校」等多标签；单字段 `type` 与 `nature` 是必填枚举。
- **不设** `total_enrollment_2026` 之类硬编码年份字段，全国招生总数由 `SUM(school_major_plans.enrollment_count) WHERE year=?` 运行时计算。

**索引**：
- `idx_flags`：支撑"只看 985/211/双一流"筛选。
- `idx_prov_city`：支撑"广州本地院校"等地域筛选。
- `idx_type`：支撑"我要看医药类院校"筛选。

#### 示例数据

| code | name | province | city | is_985 | is_211 | is_double_first_class | nature | type | tags |
|---|---|---|---|---|---|---|---|---|---|
| `thu` | 清华大学 | 北京 | 北京 | true | true | true | 公办 | 综合 | `["C9","华五"]` |
| `pku` | 北京大学 | 北京 | 北京 | true | true | true | 公办 | 综合 | `["C9","华五"]` |
| `sysu` | 中山大学 | 广东 | 广州 | true | true | true | 公办 | 综合 | `["华南龙头"]` |
| `nwafu` | 西北农林科技大学 | 陕西 | 咸阳 | true | true | true | 公办 | 农林 | `["985门槛","农林部属"]` |
| `bupt` | 北京邮电大学 | 北京 | 北京 | false | true | true | 公办 | 理工 | `["强211","通信全国第一"]` |
| `xidian` | 西安电子科技大学 | 陕西 | 西安 | false | true | true | 公办 | 理工 | `["强211","5院士班"]` |
| `hnu` | 湖南大学 | 湖南 | 长沙 | true | true | true | 公办 | 综合 | `["985"]` |

---

### 4.3 `majors` — 专业主档

```sql
CREATE TABLE majors (
    code                VARCHAR(16)   NOT NULL COMMENT '教育部专业代码（6位）或自建 slug',
    name                VARCHAR(64)   NOT NULL COMMENT '专业标准名',
    category            VARCHAR(32)   NOT NULL COMMENT '学科门类：理学/工学/医学/文学/经济学/管理学/法学/教育学/农学/艺术学/军事学/哲学/历史学',
    sub_category        VARCHAR(64)   NULL     COMMENT '二级类别：计算机类/电子信息类/临床医学类…',
    is_hot              BOOL          NOT NULL DEFAULT FALSE COMMENT '是否热门专业',
    is_new_in_2026      BOOL          NOT NULL DEFAULT FALSE COMMENT '是否 2026 新设专业',
    aliases             JSON          NULL     COMMENT '别名数组，用于搜索匹配',
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (code),
    UNIQUE KEY uk_name (name),
    KEY idx_category (category, sub_category),
    KEY idx_hot_new (is_hot, is_new_in_2026)
) COMMENT='专业词典（归一化后的专业名单）';
```

**字段说明**：
- `code`：优先使用教育部 6 位专业代码（如 `080901` 计算机科学与技术）；MD 数据里 92% 只写专业名，此时用拼音 slug 兜底（如 `jsjkxyjs`）。
- `aliases`：例如 `["软件工程","CS","计算机科学与技术"]`，供关键词搜索时命中。
- `is_new_in_2026`：`具身智能/低空技术/储能科学与工程` 等 2026 新专业标 true，前端可加"新专业"角标。

**索引**：
- `idx_category`：支撑"我要看医学类"筛选。
- `idx_hot_new`：支撑"新专业推荐"卡片。

#### 示例数据

| code | name | category | sub_category | is_hot | is_new_in_2026 | aliases |
|---|---|---|---|---|---|---|
| `080901` | 计算机科学与技术 | 工学 | 计算机类 | true | false | `["软件工程","CS"]` |
| `080910T` | 人工智能 | 工学 | 计算机类 | true | false | `["AI"]` |
| `080703` | 通信工程 | 工学 | 电子信息类 | true | false | `["电子信息工程"]` |
| `100201K` | 临床医学 | 医学 | 临床医学类 | true | false | `["八年制医","本博连读"]` |
| `080714T` | 具身智能 | 工学 | 电子信息类 | true | true | `["机器人智能"]` |
| `082007T` | 低空技术与工程 | 工学 | 交通运输类 | true | true | `[]` |
| `050101` | 汉语言文学 | 文学 | 中国语言文学类 | false | false | `[]` |
| `020101` | 经济学 | 经济学 | 经济学类 | true | false | `["经济学类"]` |

---

### 4.4 `province_batch_lines` — 分省批次控制线

```sql
CREATE TABLE province_batch_lines (
    id                  INT           NOT NULL AUTO_INCREMENT,
    province_code       VARCHAR(4)    NOT NULL COMMENT '省份编码',
    year                SMALLINT      NOT NULL COMMENT '年份 2025/2026',
    batch               VARCHAR(64)   NOT NULL COMMENT '批次名：本科批 / 特殊类型招生控制线 / 一本 / 二本 / 专科批',
    subject_track       VARCHAR(16)   NOT NULL COMMENT '科类：物理/历史/理科/文科/综合',
    score               SMALLINT      NOT NULL COMMENT '分数线',
    rank_at_line        INT           NULL     COMMENT '该分数对应的省内位次（从 02 目录补齐）',
    source_file         VARCHAR(255)  NULL,
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_prov_year_batch_track (province_code, year, batch, subject_track),
    KEY idx_prov_year_track (province_code, year, subject_track),
    CONSTRAINT fk_pbl_prov FOREIGN KEY (province_code) REFERENCES provinces(code)
) COMMENT='分省批次控制线（各省本科线/特招线）';
```

**字段说明**：
- 数据来自 `01_各省分数线/{year}/*.md`，位次由 `02_各省位次表/{year}/2026年全国各省分数线与位次对照表.md` 补齐。
- 联合唯一 `(province_code, year, batch, subject_track)` 防止重复灌入。

**索引**：`idx_prov_year_track` 支撑"广东物理类历年本科线趋势"查询。

#### 示例数据

| id | province_code | year | batch | subject_track | score | rank_at_line | source_file |
|---|---|---|---|---|---|---|---|
| 1 | 44 | 2026 | 本科批 | 物理 | 425 | 303,919 | `01_各省分数线/2026/2026年全国各省高考分数线汇总.md` |
| 2 | 44 | 2026 | 本科批 | 历史 | 440 | 114,692 | 同上 |
| 3 | 44 | 2026 | 特殊类型招生控制线 | 物理 | 539 | 111,604 | 同上 |
| 4 | 44 | 2026 | 特殊类型招生控制线 | 历史 | 546 | 22,391 | 同上 |
| 5 | 41 | 2026 | 本科批 | 物理 | 425 | 359,972 | 同上 |
| 6 | 41 | 2026 | 本科批 | 历史 | 466 | 92,756 | 同上 |
| 7 | 13 | 2026 | 本科批 | 物理 | 443 | 237,416 | 同上（河北） |
| 8 | 13 | 2026 | 本科批 | 历史 | 485 | 64,025 | 同上 |
| 9 | 22 | 2026 | 本科批 | 物理 | 321 | 88,000 | 同上（吉林，全国最低本科线） |
| 10 | 11 | 2026 | 普通本科录取控制线 | 综合 | 429 | 43,000 | 同上（北京） |

---

### 4.5 `rank_lookup` — 一分一段表

```sql
CREATE TABLE rank_lookup (
    id                  INT           NOT NULL AUTO_INCREMENT,
    province_code       VARCHAR(4)    NOT NULL COMMENT '省份编码',
    year                SMALLINT      NOT NULL COMMENT '年份',
    subject_track       VARCHAR(16)   NOT NULL COMMENT '科类',
    score               SMALLINT      NOT NULL COMMENT '分数',
    cumulative_rank     INT           NOT NULL COMMENT '≥该分数的累计人数（即最低位次）',
    same_score_count    INT           NULL     COMMENT '该分数的同分人数（有的省不提供）',
    source_file         VARCHAR(255)  NULL,
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_prov_year_track_score (province_code, year, subject_track, score),
    KEY idx_prov_year_track_score (province_code, year, subject_track, score DESC),
    CONSTRAINT fk_rl_prov FOREIGN KEY (province_code) REFERENCES provinces(code)
) COMMENT='一分一段表：分数 → 累计位次（推荐引擎的核心表）';
```

**字段说明**：
- 数据来自 `02_各省位次表/{year}/2026年全国一分一段表关键数据汇总.md`。
- MD 里给的是"分数段起点+累计"，入库时按每个分数点存一行；查询时用二分定位 + 线性插值（推荐服务里实现）。

**索引**：`idx_prov_year_track_score DESC` 是核心索引，为"分数→位次"二分查找服务。

#### 示例数据

| id | province_code | year | subject_track | score | cumulative_rank | source_file |
|---|---|---|---|---|---|---|
| 1 | 44 | 2026 | 物理 | 690 | 115 | `02_各省位次表/2026/2026年全国一分一段表关键数据汇总.md` |
| 2 | 44 | 2026 | 物理 | 670 | 976 | 同上 |
| 3 | 44 | 2026 | 物理 | 650 | 4,041 | 同上 |
| 4 | 44 | 2026 | 物理 | 600 | 30,891 | 同上 |
| 5 | 44 | 2026 | 历史 | 650 | 101 | 同上 |
| 6 | 44 | 2026 | 历史 | 600 | 3,367 | 同上 |
| 7 | 13 | 2026 | 物理 | 701 | 34 | 同上（河北） |
| 8 | 13 | 2026 | 物理 | 640 | 7,230 | 同上 |
| 9 | 13 | 2026 | 物理 | 600 | 29,425 | 同上 |
| 10 | 51 | 2026 | 物理 | 600 | 22,303 | 同上（四川） |

---

### 4.6 `province_score_ranks` — 分省关键位次锚点

```sql
CREATE TABLE province_score_ranks (
    id                  INT           NOT NULL AUTO_INCREMENT,
    province_code       VARCHAR(4)    NOT NULL COMMENT '省份编码',
    year                SMALLINT      NOT NULL COMMENT '年份',
    subject_track       VARCHAR(16)   NOT NULL COMMENT '科类',
    anchor              VARCHAR(32)   NOT NULL COMMENT '锚点名：特控线位次/本科线位次/600分+人数/985门槛位次',
    score               SMALLINT      NULL     COMMENT '对应分数',
    rank_value          INT           NULL     COMMENT '对应位次或人数',
    note                VARCHAR(255)  NULL     COMMENT '备注：如"物理特控比历史低-2"',
    source_file         VARCHAR(255)  NULL,
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_prov_year_track_anchor (province_code, year, subject_track, anchor),
    KEY idx_prov_year_track (province_code, year, subject_track),
    CONSTRAINT fk_psr_prov FOREIGN KEY (province_code) REFERENCES provinces(code)
) COMMENT='分省关键位次锚点（快速指标看板）';
```

**字段说明**：
- 比 `rank_lookup` 粗，是**汇总视图**：只存"特控线位次""本科线位次""600 分+人数""985 门槛位次"这些常用参考点。
- 数据来自 `02_各省位次表/2026/2026年全国各省分数线与位次对照表.md` 和 `03_大学招生计划/2025年全国985大学各省录取位次速查表.md` 里的门槛数据。

#### 示例数据

| id | province_code | year | subject_track | anchor | score | rank_value | note |
|---|---|---|---|---|---|---|---|
| 1 | 44 | 2026 | 物理 | 特控线位次 | 539 | 111,604 | 物理特控比历史低-2 |
| 2 | 44 | 2026 | 物理 | 本科线位次 | 425 | 303,919 | |
| 3 | 44 | 2026 | 物理 | 600分+人数 | 600 | 30,891 | |
| 4 | 44 | 2026 | 物理 | 985门槛位次 | 534 | 105,687 | 湖南大学中外合作组（全省 985 最低） |
| 5 | 41 | 2026 | 物理 | 本科线位次 | 425 | 359,972 | 河南本科线锚点 |
| 6 | 41 | 2026 | 物理 | 985门槛位次 | 586 | 51,842 | 西北农林科技大学 |
| 7 | 51 | 2026 | 物理 | 985门槛位次 | 588 | 44,582 | 西北农林科技大学 |
| 8 | 37 | 2026 | 综合 | 985门槛位次 | 576 | 52,541 | 西北农林科技大学 |

---

### 4.7 `school_province_plans` — 学校×省招生总计划

```sql
CREATE TABLE school_province_plans (
    id                      INT           NOT NULL AUTO_INCREMENT,
    school_code             VARCHAR(32)   NOT NULL COMMENT '学校',
    target_province_code    VARCHAR(4)    NOT NULL COMMENT '面向哪省招',
    year                    SMALLINT      NOT NULL COMMENT '年份',
    subject_track           VARCHAR(16)   NOT NULL COMMENT '科类：物理/历史/综合',
    batch                   VARCHAR(32)   NOT NULL DEFAULT '本科批' COMMENT '批次：本科批/提前批/专项',
    enrollment_count        INT           NOT NULL COMMENT '招生数',
    special_type            VARCHAR(32)   NOT NULL DEFAULT '' COMMENT '特殊类型：地方专项/中外合作/少数民族班/校区/预科；普通招生留空串',
    is_local_special        BOOL          NOT NULL DEFAULT FALSE COMMENT '是否属于地方专项等特殊招生',
    source_file             VARCHAR(255)  NULL,
    created_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_school_prov_year_track_batch_special
        (school_code, target_province_code, year, subject_track, batch, special_type),
    KEY idx_target_year_track (target_province_code, year, subject_track),
    KEY idx_school_year (school_code, year),
    CONSTRAINT fk_spp_school FOREIGN KEY (school_code) REFERENCES schools(code),
    CONSTRAINT fk_spp_prov FOREIGN KEY (target_province_code) REFERENCES provinces(code)
) COMMENT='学校在目标省的招生总量';
```

**字段说明**：
- `special_type` 用 `''` 空串代替 NULL，配合联合唯一约束，避免 MySQL「NULL != NULL」双写问题。
- 数据来自 `03_大学招生计划/2026_招生计划/{省}_2026招生计划.md` 里的分省本科前 100 表。
- 一所学校可以在同省有多条记录：普通本科批 + 地方专项 + 中外合作。

**索引**：
- `idx_target_year_track`：支撑"广东 2026 物理类招生前 100 高校"查询。
- `idx_school_year`：支撑学校详情页"我在全国哪些省招"。

#### 示例数据

| id | school_code | target_province_code | year | subject_track | batch | enrollment_count | special_type | source_file |
|---|---|---|---|---|---|---|---|---|
| 1 | zhkny | 44 | 2026 | 综合 | 本科批 | 8,771 | `''` | `03_大学招生计划/2026_招生计划/广东_2026招生计划.md`（仲恺农工，粤内 No.1） |
| 2 | ghdd | 44 | 2026 | 综合 | 本科批 | 8,105 | `''` | 同上（广东海洋大学） |
| 3 | sysu | 44 | 2026 | 综合 | 本科批 | 3,111 | `''` | 同上（中山大学） |
| 4 | huanan_lg | 44 | 2026 | 综合 | 本科批 | 3,035 | `''` | 同上（华南理工大学） |
| 5 | szdx | 44 | 2026 | 综合 | 本科批 | 4,443 | `''` | 同上（深圳大学） |
| 6 | gdgy | 44 | 2026 | 综合 | 提前批 | 300 | 地方专项 | 同上（广东工业大学地方专项） |
| 7 | bnu | 44 | 2026 | 综合 | 本科批 | 415 | 校区 | 同上（北师大珠海校区） |
| 8 | hit | 44 | 2026 | 综合 | 本科批 | 411 | 校区 | 同上（哈工大深圳校区） |
| 9 | thu | 11 | 2025 | 综合 | 本科批 | 205 | `''` | `04_专业招生详情/2026/985高校各专业招生人数/清华大学_各专业招生人数.md`（属地生源 11.5%） |
| 10 | thu | 44 | 2025 | 物理 | 本科批 | 67 | `''` | 同上（清华广东物理类 67 人） |

---

### 4.8 `school_major_plans` — 学校×专业×省招生详情 ⭐ 核心表

```sql
CREATE TABLE school_major_plans (
    id                          INT           NOT NULL AUTO_INCREMENT,
    school_code                 VARCHAR(32)   NOT NULL COMMENT '学校',
    major_code                  VARCHAR(16)   NULL     COMMENT '专业代码（有官方 code 才填）',
    major_name_raw              VARCHAR(128)  NOT NULL COMMENT '原文专业名（未归一化，用于溯源）',
    target_province_code        VARCHAR(4)    NOT NULL COMMENT '目标省',
    year                        SMALLINT      NOT NULL COMMENT '年份',
    subject_track               VARCHAR(16)   NOT NULL COMMENT '科类',
    professional_group_code     VARCHAR(16)   NOT NULL DEFAULT '' COMMENT '专业组代码（如广东 02组/216组），非新高考省留空串',
    batch                       VARCHAR(32)   NOT NULL DEFAULT '本科批' COMMENT '批次',
    enrollment_count            SMALLINT      NULL     COMMENT '该专业在该省招生数',
    min_score                   SMALLINT      NULL     COMMENT '最低录取分',
    min_rank                    INT           NULL     COMMENT '最低录取位次',
    avg_score                   SMALLINT      NULL     COMMENT '平均分',
    is_new_major                BOOL          NOT NULL DEFAULT FALSE COMMENT '是否 2026 新增专业',
    is_pilot_class              BOOL          NOT NULL DEFAULT FALSE COMMENT '是否拔尖/实验班',
    pilot_class_name            VARCHAR(64)   NULL     COMMENT '实验班名（无穹书院/珠峰班/强基计划）',
    source_file                 VARCHAR(255)  NULL,
    created_at                  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at                  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_smp
        (school_code, target_province_code, year, subject_track, professional_group_code, major_name_raw),
    KEY idx_recommend (target_province_code, year, subject_track, min_rank),
    KEY idx_school_year (school_code, year),
    KEY idx_major_prov_year (major_code, target_province_code, year),
    KEY idx_major_name (major_name_raw),
    CONSTRAINT fk_smp_school FOREIGN KEY (school_code) REFERENCES schools(code),
    CONSTRAINT fk_smp_major FOREIGN KEY (major_code) REFERENCES majors(code),
    CONSTRAINT fk_smp_prov FOREIGN KEY (target_province_code) REFERENCES provinces(code)
) COMMENT='学校×专业×目标省招生详情（最细粒度事实表）';
```

**字段说明**：
- 数据来自 `04_专业招生详情/2026/{985|211|双一流|强势双非}高校各专业招生人数/*.md`。
- `major_code` **可空**：MD 里 92% 只写专业名，没官方代码；`major_name_raw` 保留原文用于溯源与前端展示，`major_code` 由 loader 通过归一化词典匹配。
- `professional_group_code` 用空串代替 NULL 参与唯一约束，避免 MySQL 双写陷阱。
- 一所学校在一省的同一专业组下会有多个专业行；聚合行用 `major_name_raw='全部专业(汇总)'` 存放"广东合计 3,118 人"这类总量。

**索引**（4 个核心索引）：
- `idx_recommend`：**推荐引擎主索引**，按位次窗口查符合条件的学校专业。
- `idx_school_year`：学校详情页"清华 2025 各专业招生分配"。
- `idx_major_prov_year`：专业反查"计算机科学与技术在广东历年录取"。
- `idx_major_name`：关键词搜索兜底。

#### 示例数据

| id | school_code | major_name_raw | target_province_code | year | subject_track | professional_group_code | enrollment_count | min_score | min_rank | is_new_major | is_pilot_class | pilot_class_name |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | thu | 电子信息类 | 11 | 2025 | 综合 | 02组 | 31 | 685 | 461 | false | false | — |
| 2 | thu | 工科试验班（无穹书院） | 11 | 2025 | 综合 | 02组 | 20 | — | — | false | true | 无穹书院 |
| 3 | thu | 计算机类 | 11 | 2025 | 综合 | 02组 | 15 | — | — | false | false | — |
| 4 | thu | 临床医学类（八年医） | 11 | 2025 | 综合 | 02组 | 15 | — | — | false | false | — |
| 5 | thu | 全部专业（汇总） | 41 | 2025 | 理科 | `''` | 95 | 696 | 113 | false | false | — |
| 6 | sysu | 临床医学 | 44 | 2025 | 综合 | `''` | 828 | — | — | false | false | — |
| 7 | sysu | 计算机类 | 44 | 2025 | 综合 | `''` | 315 | — | — | false | false | — |
| 8 | sysu | 人工智能 | 44 | 2025 | 综合 | `''` | 155 | — | — | false | false | — |
| 9 | sjtu | 具身智能 | 31 | 2026 | 综合 | `''` | — | — | — | true | false | — |
| 10 | bit | 具身智能 | 11 | 2026 | 综合 | `''` | — | — | — | true | false | — |

---

### 4.9 `school_province_admission_stats` — 学校×省实际录取门槛 ⭐

```sql
CREATE TABLE school_province_admission_stats (
    id                          INT           NOT NULL AUTO_INCREMENT,
    school_code                 VARCHAR(32)   NOT NULL COMMENT '学校',
    target_province_code        VARCHAR(4)    NOT NULL COMMENT '目标省',
    year                        SMALLINT      NOT NULL COMMENT '年份',
    subject_track               VARCHAR(16)   NOT NULL COMMENT '科类',
    professional_group_code     VARCHAR(16)   NOT NULL DEFAULT '' COMMENT '专业组代码，无组留空串',
    note                        VARCHAR(64)   NOT NULL DEFAULT '' COMMENT '备注：中外合作组/医学部/珠海校区；普通留空串',
    min_score                   SMALLINT      NULL     COMMENT '最低录取分',
    min_rank                    INT           NULL     COMMENT '最低录取位次',
    avg_score                   SMALLINT      NULL     COMMENT '平均分',
    avg_rank                    INT           NULL     COMMENT '平均位次',
    tier_hint                   VARCHAR(32)   NULL     COMMENT '梯队提示：Top10/C9/中坚985/985门槛/强211',
    source_file                 VARCHAR(255)  NULL,
    created_at                  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at                  TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_spas
        (school_code, target_province_code, year, subject_track, professional_group_code, note),
    KEY idx_recommend (target_province_code, year, subject_track, min_rank),
    KEY idx_school_year (school_code, year),
    CONSTRAINT fk_spas_school FOREIGN KEY (school_code) REFERENCES schools(code),
    CONSTRAINT fk_spas_prov FOREIGN KEY (target_province_code) REFERENCES provinces(code)
) COMMENT='学校在目标省的实际录取门槛（冲稳保推荐核心表）';
```

**字段说明**：
- 粒度：学校 × 省 × 年 × 科类 × 专业组 × 备注，只存**最低分/最低位次**（不到专业级）。
- `note='中外合作组'` 与 `note=''` 会是两条独立记录，因为它们的录取位次可能相差 5-8 万位（如湖南大学 213 组）。
- 数据来自 `03_大学招生计划/2025年全国985/211/双一流/行业特色院校录取位次速查表.md`。
- **核心索引** `idx_recommend` 是冲稳保推荐引擎的 SQL 命中索引。

#### 示例数据

| id | school_code | target_province_code | year | subject_track | professional_group_code | note | min_score | min_rank | tier_hint |
|---|---|---|---|---|---|---|---|---|---|
| 1 | pku | 44 | 2025 | 物理 | `''` | `''` | 689 | 99 | Top10 |
| 2 | thu | 44 | 2025 | 物理 | `''` | `''` | 688 | 118 | Top10 |
| 3 | sjtu | 44 | 2025 | 物理 | `''` | `''` | 688 | 112 | Top10 |
| 4 | fudan | 44 | 2025 | 物理 | `''` | `''` | 682 | 293 | C9/华五 |
| 5 | wuhan | 44 | 2025 | 物理 | `''` | `''` | 640 | 6,254 | 中坚985 |
| 6 | sysu | 44 | 2025 | 物理 | `''` | `''` | 633 | 8,536 | 中坚985 |
| 7 | huanan_lg | 44 | 2025 | 物理 | `''` | `''` | 622 | 12,953 | 中尾部985 |
| 8 | xiamen | 44 | 2025 | 物理 | `''` | `''` | 615 | 17,938 | 中尾部985 |
| 9 | nwafu | 44 | 2025 | 物理 | `''` | `''` | 594 | 31,753 | 985门槛 |
| 10 | hnu | 44 | 2025 | 物理 | 213组 | 中外合作组 | 534 | 105,687 | 985最低门槛 |
| 11 | pku | 41 | 2025 | 理科 | `''` | `''` | 697 | 95 | Top10 |
| 12 | nwafu | 41 | 2025 | 理科 | `''` | `''` | 586 | 51,842 | 985门槛 |
| 13 | nwafu | 51 | 2025 | 理科 | `''` | `''` | 588 | 44,582 | 985门槛 |
| 14 | nwafu | 37 | 2025 | 综合 | `''` | `''` | 576 | 52,541 | 985门槛 |
| 15 | zjdx | 37 | 2025 | 综合 | `''` | `''` | 668 | 2,652 | C9 |

---

### 4.10 `major_subject_requirements` — 专业选科要求

```sql
CREATE TABLE major_subject_requirements (
    id                      INT           NOT NULL AUTO_INCREMENT,
    school_code             VARCHAR(32)   NOT NULL COMMENT '学校',
    major_code              VARCHAR(16)   NULL     COMMENT '专业代码（可空）',
    major_name_raw          VARCHAR(128)  NOT NULL COMMENT '原文专业名',
    year                    SMALLINT      NOT NULL COMMENT '年份',
    requirement             VARCHAR(64)   NOT NULL COMMENT '选科要求：物+化 / 物 / 不限 / 物+化+生 / 历史+政治',
    requirement_type        VARCHAR(16)   NOT NULL COMMENT '类型：strict(强绑定)/preferred(建议)/open(不限)',
    applicable_provinces    JSON          NULL     COMMENT '省份规则不同时填，全国通用留 NULL',
    source_file             VARCHAR(255)  NULL,
    created_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_msr (school_code, major_name_raw, year),
    KEY idx_requirement (requirement),
    KEY idx_school_year (school_code, year),
    KEY idx_major (major_code),
    CONSTRAINT fk_msr_school FOREIGN KEY (school_code) REFERENCES schools(code),
    CONSTRAINT fk_msr_major FOREIGN KEY (major_code) REFERENCES majors(code)
) COMMENT='学校×专业的选科要求（支持选科反查）';
```

**字段说明**：
- 数据来自 `04_专业招生详情/2026/2026年985高校专业选科要求对照表.md`。
- 独立成表的价值是**支持反查**："我选了物+化+生，能报哪些专业"—— 直接 `WHERE requirement IN ('不限','物','物+化','物+化+生')`。
- `requirement_type='preferred'` 用于"物+化（或不限）"这种建议性要求。

**索引**：`idx_requirement` 是选科反查的主索引。

#### 示例数据

| id | school_code | major_name_raw | year | requirement | requirement_type | applicable_provinces |
|---|---|---|---|---|---|---|
| 1 | thu | 计算机科学与技术 | 2026 | 物+化 | strict | null |
| 2 | thu | 电子信息工程 | 2026 | 物+化 | strict | null |
| 3 | thu | 建筑学 | 2026 | 物+化 | preferred | null |
| 4 | thu | 经济与金融 | 2026 | 物 | preferred | null |
| 5 | pku | 理科试验班类 | 2026 | 物+化 | strict | null |
| 6 | pku | 文科试验班类 | 2026 | 不限 | open | null |
| 7 | pku | 临床医学 | 2026 | 物+化 | strict | null |
| 8 | pku | 法学 | 2026 | 不限 | open | null |
| 9 | sjtu | 具身智能 | 2026 | 物+化 | strict | null |
| 10 | sjtu | 机器人工程 | 2026 | 物+化 | strict | null |
| 11 | sjtu | 心理学 | 2026 | 不限 | open | null |
| 12 | ustc | 全部理工类专业 | 2026 | 物+化 | strict | null |
| 13 | fudan | 经济学类 | 2026 | 不限 | open | null |
| 14 | nju | 汉语言文学 | 2026 | 不限 | open | null |
| 15 | nju | 天文学 | 2026 | 物+化 | strict | null |

---

### 4.11 `strong_base_thresholds` — 强基计划入围分数线

```sql
CREATE TABLE strong_base_thresholds (
    id                  INT           NOT NULL AUTO_INCREMENT,
    school_code         VARCHAR(32)   NOT NULL COMMENT '强基学校',
    major_name          VARCHAR(128)  NOT NULL COMMENT '强基专业名（数学/物理/化学/生物/历史/哲学/古文字）',
    province_code       VARCHAR(4)    NOT NULL COMMENT '省份',
    year                SMALLINT      NOT NULL COMMENT '年份',
    channel             VARCHAR(16)   NOT NULL DEFAULT 'A+B' COMMENT '报名通道：A(学考)/B(高考)/A+B',
    min_score           SMALLINT      NOT NULL COMMENT '入围最低分（高考成绩）',
    quota               SMALLINT      NULL     COMMENT '该省该专业计划数',
    registration_url    VARCHAR(255)  NULL     COMMENT '报名入口 URL',
    notes               VARCHAR(255)  NULL     COMMENT '备注',
    source_file         VARCHAR(255)  NULL,
    created_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uk_sbt (school_code, major_name, province_code, year),
    KEY idx_prov_score (province_code, year, min_score),
    KEY idx_school (school_code, year),
    CONSTRAINT fk_sbt_school FOREIGN KEY (school_code) REFERENCES schools(code),
    CONSTRAINT fk_sbt_prov FOREIGN KEY (province_code) REFERENCES provinces(code)
) COMMENT='强基计划各省各专业入围分数线';
```

**字段说明**：
- 数据来自 `04_专业招生详情/2026/2026年强基计划招生指南.md`。
- **拆表设计**：把原方案里 `province_thresholds JSON` 一列打散成三元行（学校×专业×省），支持 `WHERE province_code='37' AND min_score<=? ORDER BY min_score DESC` 这种"我 620 分能进哪些强基"查询。

**索引**：`idx_prov_score` 直接支撑上述查询。

#### 示例数据

| id | school_code | major_name | province_code | year | channel | min_score | notes |
|---|---|---|---|---|---|---|---|
| 1 | pku | 数学类 | 37 | 2025 | A+B | 677 | 山东强基入围最低 |
| 2 | pku | 数学类 | 11 | 2025 | A+B | 576 | 北京强基入围最低 |
| 3 | pku | 数学类 | 44 | 2025 | A+B | 570 | 广东强基入围最低 |
| 4 | pku | 数学类 | 33 | 2025 | A+B | 613 | 浙江强基入围最低 |
| 5 | pku | 数学类 | 51 | 2025 | A+B | 573 | 四川强基入围最低 |
| 6 | pku | 数学类 | 41 | 2025 | A+B | 605 | 河南强基入围最低 |
| 7 | pku | 数学类 | 13 | 2025 | A+B | 611 | 河北强基入围最低 |
| 8 | bit | 数学类 | 37 | 2025 | A+B | 645 | 山东强基入围最低 |
| 9 | bnu | 数学类 | 37 | 2025 | A+B | 602 | 山东强基入围最低 |
| 10 | dlut | 数学类 | 37 | 2025 | A+B | 604 | 山东强基入围最低 |
| 11 | uestc | 数学类 | 37 | 2025 | A+B | 632 | 山东强基入围最低 |
| 12 | nudt | 数学类 | 37 | 2025 | A+B | 628 | 山东强基入围最低 |
| 13 | pku | 数学类 | 46 | 2025 | A+B | 616 | 海南强基（全国最高门槛） |
| 14 | pku | 数学类 | 63 | 2025 | A+B | 444 | 青海强基（全国最低门槛） |

---

## 五、关联关系汇总

### 5.1 一对多关系

| 主表 | 从表 | 关联字段 | 说明 |
|---|---|---|---|
| `provinces` | `province_batch_lines` | `province_code` | 一省 N 条批次线 |
| `provinces` | `rank_lookup` | `province_code` | 一省 N 条一分一段 |
| `provinces` | `province_score_ranks` | `province_code` | 一省 N 个位次锚点 |
| `provinces` | `school_province_plans` | `target_province_code` | 一省被 N 校招生 |
| `provinces` | `school_major_plans` | `target_province_code` | 同上，粒度更细 |
| `provinces` | `school_province_admission_stats` | `target_province_code` | 一省 N 校门槛 |
| `provinces` | `strong_base_thresholds` | `province_code` | 一省 N 校强基入围 |
| `schools` | `school_province_plans` | `school_code` | 一校在 N 省有招生 |
| `schools` | `school_major_plans` | `school_code` | 一校 N 个专业 |
| `schools` | `school_province_admission_stats` | `school_code` | 一校 N 省门槛 |
| `schools` | `major_subject_requirements` | `school_code` | 一校 N 个专业选科 |
| `schools` | `strong_base_thresholds` | `school_code` | 一校 N 个强基专业 |
| `majors` | `school_major_plans` | `major_code` | 一专业 N 校开设 |
| `majors` | `major_subject_requirements` | `major_code` | 一专业 N 校选科 |

### 5.2 多对多关系（通过桥接表实现）

- **学校 ↔ 专业**：通过 `school_major_plans` 桥接（含年份、目标省、招生数等属性）。
- **学校 ↔ 省**：通过 `school_province_plans` 与 `school_province_admission_stats` 桥接。
- **学校 ↔ 省 ↔ 专业**：通过 `school_major_plans` 三元关联，是查询核心。

### 5.3 关键组合外键说明

- `(school_code, target_province_code, year, subject_track)` 是**四表通用组合外键**：贯穿 `school_province_plans`、`school_major_plans`、`school_province_admission_stats`。
- 冲稳保推荐时，用这个组合外键在三张表间 JOIN，即可拿到"某省某科类的学校列表 + 门槛位次 + 招生量 + 专业细节"。

### 5.4 索引汇总

| 索引 | 所在表 | 支撑场景 |
|---|---|---|
| `idx_prov_year_track_score` | `rank_lookup` | 分数→位次二分查找 |
| `idx_recommend` | `school_province_admission_stats` | 冲稳保按位次窗口筛校 ⭐ |
| `idx_recommend` | `school_major_plans` | 冲稳保按位次窗口筛专业 ⭐ |
| `idx_school_year` | `school_major_plans`、`school_province_plans`、`school_province_admission_stats` | 学校详情页 |
| `idx_major_prov_year` | `school_major_plans` | 专业反查开设院校 |
| `idx_requirement` | `major_subject_requirements` | 选科反查专业 |
| `idx_flags` | `schools` | 985/211/双一流筛选 |
| `idx_target_year_track` | `school_province_plans` | 分省招生前 N 排行 |
| `idx_prov_score` | `strong_base_thresholds` | 强基分数筛选 |

---

## 六、核心查询场景验证

### 6.1 场景一：按分数和位次筛选可报的大学及专业

**用户输入**：广东（44）+ 物理类 + 620 分

```sql
-- 第 1 步：用分数查位次
SELECT score, cumulative_rank
FROM rank_lookup
WHERE province_code='44' AND year=2026 AND subject_track='物理'
  AND score BETWEEN 618 AND 622
ORDER BY score DESC;
-- 命中索引：idx_prov_year_track_score

-- 第 2 步：假设算出位次约 12000，用位次窗口筛可报学校
SELECT
    s.code, s.name, s.type, s.tags,
    spas.min_score, spas.min_rank, spas.tier_hint,
    spp.enrollment_count
FROM school_province_admission_stats spas
JOIN schools s ON s.code = spas.school_code
LEFT JOIN school_province_plans spp
    ON spp.school_code = spas.school_code
    AND spp.target_province_code = spas.target_province_code
    AND spp.year = spas.year
    AND spp.subject_track = spas.subject_track
    AND spp.special_type = ''
WHERE spas.target_province_code = '44'
  AND spas.year = 2025               -- 参照 2025 实际录取门槛
  AND spas.subject_track = '物理'
  AND spas.min_rank BETWEEN 8400 AND 15600   -- 用户位次 ±30%
  AND s.is_985 = true
ORDER BY spas.min_rank ASC;
-- 命中索引：idx_recommend（spas）+ idx_flags（schools）
```

### 6.2 场景二：按专业名称查询开设院校及历年录取情况

**用户输入**：查询"人工智能"专业

```sql
-- 查该专业的开设院校及历年招生
SELECT
    smp.year, smp.target_province_code AS 目标省, smp.subject_track AS 科类,
    s.name AS 学校, smp.enrollment_count AS 招生数,
    smp.min_score, smp.min_rank
FROM school_major_plans smp
JOIN schools s ON s.code = smp.school_code
LEFT JOIN majors m ON m.code = smp.major_code
WHERE (m.name = '人工智能' OR smp.major_name_raw LIKE '%人工智能%')
  AND smp.target_province_code = '44'
ORDER BY smp.year DESC, smp.min_rank ASC NULLS LAST;
-- 命中索引：idx_major_prov_year 或 idx_major_name
```

### 6.3 场景三：按选科组合筛选符合要求的专业

**用户输入**：选考"物理+化学+生物"，想上 985

```sql
SELECT DISTINCT
    s.name AS 学校, msr.major_name_raw AS 专业, msr.requirement
FROM major_subject_requirements msr
JOIN schools s ON s.code = msr.school_code
WHERE msr.year = 2026
  AND msr.requirement IN ('不限', '物', '物+化', '物+化+生', '物+生', '化', '生')
  AND s.is_985 = true
ORDER BY s.name, msr.major_name_raw;
-- 命中索引：idx_requirement + idx_flags
```

### 6.4 场景四：查询大学基本信息、排名、标签

**用户输入**：查看"中山大学"详情

```sql
-- (a) 学校基础档案 + 标签
SELECT code, name, province, city,
       is_985, is_211, is_double_first_class, type, tags
FROM schools WHERE code='sysu';

-- (b) 在各省的招生总量
SELECT target_province_code, subject_track, batch,
       enrollment_count, special_type
FROM school_province_plans
WHERE school_code='sysu' AND year=2026
ORDER BY enrollment_count DESC;
-- 命中索引：idx_school_year

-- (c) 各省录取门槛
SELECT target_province_code, subject_track,
       min_score, min_rank, tier_hint
FROM school_province_admission_stats
WHERE school_code='sysu' AND year=2025
ORDER BY target_province_code;

-- (d) 全国各专业分配（按招生数降序）
SELECT major_name_raw, target_province_code, subject_track,
       enrollment_count, min_score, min_rank,
       is_new_major, is_pilot_class
FROM school_major_plans
WHERE school_code='sysu' AND year=2025
ORDER BY enrollment_count DESC NULLS LAST
LIMIT 20;
```

### 6.5 场景五（组合）：冲稳保推荐引擎流水线

```
services/recommender.py::recommend(province='44', score=650, track='物理', subjects=['物','化','生'])
  1. rank = rank_lookup 表二分定位 → 用户位次 ≈ 4041
  2. 位次窗口划分:
       冲: [rank*0.5, rank*0.85] = [2021, 3435]
       稳: [rank*0.85, rank*1.15] = [3435, 4647]
       保: [rank*1.15, rank*1.5] = [4647, 6062]
  3. 每个 tier 都查 school_province_admission_stats 拉候选学校
  4. 对每个候选学校 JOIN school_major_plans 拉专业
  5. major_subject_requirements 过滤选科不符的
  6. 运行时算概率(用户位次/门槛位次) + 置信度(样本数/年份)
  7. 返回 RecommendationItem 列表
```

---

## 七、设计决策记录

### 7.1 为什么把强基入围分从 JSON 拆成三元表

原方案 `strong_base_plans.province_thresholds` 用 `{"11":576,"44":570,...}` 一列 JSON 存 30 省阈值。这样"我 570 分能被哪几所强基入围"这类**跨行范围查询**无法走索引；拆成 `strong_base_thresholds(school_code, major_name, province_code, min_score)` 后，`WHERE province_code='44' AND min_score<=570` 直接命中 `idx_prov_score`。

### 7.2 为什么保留 `major_name_raw`，`major_code` 允许空

MD 数据里 92% 的专业只写名字没有教育部代码；如果强制归一化到 `major_code`，loader 会因匹配不到而丢弃大量记录。折中做法：`major_name_raw` 保留原文兜底，`major_code` 匹配上就填、匹配不上留 NULL，查询时用 `LIKE` 兜底关键词搜索。

### 7.3 为什么用空串 `''` 代替 NULL 参与联合唯一约束

MySQL 唯一约束下 `NULL != NULL`，两条 `professional_group_code=NULL, note=NULL` 的记录**都能插入**，破坏"每校每省每年每科一条门槛"的语义。改用空串代替 NULL 参与唯一约束即可闭合这个漏洞（loader 里对可空字段做 `COALESCE(x, '')` 处理）。

### 7.4 为什么不设 `enrollment_trends` 趋势表

原方案的趋势表是 EAV 结构：`metric` 里同时装了 `total_enrollment(整数)`、`physics_track(百分比)`、`new_major_count(整数)`，值域不统一，无法排序、求和、跨行对比。这些指标全部可以由 `school_major_plans / school_province_plans` 按 `year` GROUP BY 运行时算出，独立成表反而增加同步负担。

### 7.5 为什么不把选科要求冗余到 `school_major_plans`

原方案让 `school_major_plans.subject_requirement` 与 `major_subject_requirements` 表**双写**。风险：两处必须严格同步，一处漏更新就会出现"计算机专业在两处显示不同选科"的数据事故。改为**只保留 `major_subject_requirements` 独立表**，`school_major_plans` 查询时 JOIN 一次即可。

### 7.6 为什么所有表带 `created_at / updated_at`

多批 loader 增量灌数据时可以按时间戳做增量同步、数据事故排查、数据新鲜度检测；`updated_at ON UPDATE CURRENT_TIMESTAMP` 由 MySQL 自动维护。

---

## 八、上线灌数据顺序建议

按"从静态到动态、从粗到细"的依赖顺序执行：

1. **第 1 批（元数据，一次性）**：`provinces` → `schools` → `majors`
2. **第 2 批（01/02 分数线与位次）**：`province_batch_lines` → `province_score_ranks` → `rank_lookup`
3. **第 3 批（03 招生计划）**：`school_province_plans` → `school_province_admission_stats`
4. **第 4 批（04 专业细节）**：`school_major_plans` → `major_subject_requirements` → `strong_base_thresholds`

每一批之间用外键约束保证依赖顺序；每一批内的 loader 用幂等 `INSERT ... ON DUPLICATE KEY UPDATE`，允许重跑。

---

> **文档版本**：v1.0（2026-07-08）
> **对应后端 schema**：v0.4（在 v0.3 五表基础上扩展至 11 表）
