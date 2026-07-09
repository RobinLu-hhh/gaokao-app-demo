"""阶段1 写死的测试数据。

- 覆盖 3 个热门省份（广东/河南/北京）做通路验证。
- 位次表以少量分数段代表；查询逻辑走"就近命中 + 插值"策略。
- 冲稳保推荐固定 6 条（reach/match/safety 各 2 条），保证前端所有 tier 都有渲染样本。

后续阶段2切换为 MySQL 时，本文件保留作为回归 fixtures。
"""
from __future__ import annotations

from bisect import bisect_left

from app.schemas import ProvinceMeta, RankLookupResult, RecommendationItem

# ---------- 省份元数据 ----------
PROVINCES: list[ProvinceMeta] = [
    ProvinceMeta(
        code="44",
        name="广东",
        subject_mode="new_3plus1plus2",
        admission_mode="major_group_parallel",
        batch_count=2,
        hot=True,
    ),
    ProvinceMeta(
        code="41",
        name="河南",
        subject_mode="new_3plus1plus2",
        admission_mode="professional_parallel",
        batch_count=2,
        hot=True,
    ),
    ProvinceMeta(
        code="11",
        name="北京",
        subject_mode="new_3plus3",
        admission_mode="professional_parallel",
        batch_count=1,
        hot=True,
    ),
    ProvinceMeta(
        code="51",
        name="四川",
        subject_mode="new_3plus1plus2",
        admission_mode="major_group_parallel",
        batch_count=2,
    ),
    ProvinceMeta(
        code="32",
        name="江苏",
        subject_mode="new_3plus1plus2",
        admission_mode="professional_parallel",
        batch_count=2,
        hot=True,
    ),
]


# ---------- 一分一段（简化版）----------
# key: (province_code, primary_subject)  value: 有序的 [(score, rank), ...]，score 降序
_RANK_TABLE: dict[tuple[str, str], list[tuple[int, int]]] = {
    ("44", "物理"): [
        (700, 120), (680, 480), (660, 1_500), (640, 3_800),
        (620, 8_200), (600, 16_500), (580, 30_000), (560, 50_000),
        (540, 78_000), (520, 115_000), (500, 160_000),
    ],
    ("44", "历史"): [
        (660, 60), (640, 260), (620, 900), (600, 2_600),
        (580, 6_500), (560, 14_000), (540, 26_000), (520, 42_000),
        (500, 62_000),
    ],
    ("41", "物理"): [
        (700, 200), (680, 720), (660, 2_100), (640, 5_400),
        (620, 12_000), (600, 24_500), (580, 45_000), (560, 76_000),
        (540, 118_000), (520, 170_000),
    ],
    ("41", "历史"): [
        (660, 80), (640, 340), (620, 1_100), (600, 3_200),
        (580, 8_000), (560, 17_000), (540, 32_000), (520, 52_000),
    ],
    ("11", "物理"): [
        (700, 400), (680, 1_200), (660, 2_800), (640, 5_500),
        (620, 9_500), (600, 15_000), (580, 22_000), (560, 30_000),
    ],
    ("51", "物理"): [
        (680, 500), (660, 1_800), (640, 4_600), (620, 10_000),
        (600, 20_000), (580, 36_000), (560, 60_000),
    ],
    ("32", "物理"): [
        (680, 300), (660, 950), (640, 2_600), (620, 6_000),
        (600, 12_500), (580, 23_000), (560, 40_000),
    ],
}


def lookup_rank(
    province_code: str, primary_subject: str, score: int
) -> RankLookupResult:
    """基于一分一段表查位次，无数据时返回红色置信度的估算值。"""
    key = (province_code, primary_subject or "物理")
    table = _RANK_TABLE.get(key)
    if not table:
        # 未采集数据：给一个粗略估算，标记 red 让前端提示
        est = max(1, (750 - score) * 500)
        return RankLookupResult(
            rank=est,
            same_score_count=None,
            confidence="red",
            error_margin="±30%",
            source="manual",
        )

    # 按 score 升序检索；表本身是降序，转换后查找
    scores_asc = [row[0] for row in reversed(table)]
    ranks_desc_asc = [row[1] for row in reversed(table)]

    if score >= scores_asc[-1]:
        return RankLookupResult(
            rank=ranks_desc_asc[-1],
            same_score_count=None,
            confidence="orange",
            error_margin="±15%",
            source="extrapolated",
        )
    if score <= scores_asc[0]:
        return RankLookupResult(
            rank=ranks_desc_asc[0],
            same_score_count=None,
            confidence="orange",
            error_margin="±20%",
            source="extrapolated",
        )

    idx = bisect_left(scores_asc, score)
    # 精确命中
    if scores_asc[idx] == score:
        return RankLookupResult(
            rank=ranks_desc_asc[idx],
            same_score_count=None,
            confidence="green",
            error_margin="±0.5%",
            source="exact",
        )
    # 线性插值
    s_lo, s_hi = scores_asc[idx - 1], scores_asc[idx]
    r_lo, r_hi = ranks_desc_asc[idx - 1], ranks_desc_asc[idx]
    ratio = (score - s_lo) / (s_hi - s_lo)
    interpolated = int(r_lo + (r_hi - r_lo) * ratio)
    return RankLookupResult(
        rank=interpolated,
        same_score_count=None,
        confidence="yellow",
        error_margin="±3%",
        source="interpolated",
    )


# ---------- 冲稳保推荐（写死 6 条）----------
def build_recommendations(
    province: str, score: int, rank: int
) -> list[RecommendationItem]:
    """基于用户位次生成 6 条 mock 推荐，覆盖 reach/match/safety。

    真实实现会走 SQL + 概率模型；此处只保证前端 UI 各 tier 都有样本可渲染。
    """
    return [
        # ---- 冲 ----
        RecommendationItem(
            id="reach-01",
            rank=1,
            school_name="上海交通大学",
            school_level="985",
            major_name="计算机科学与技术",
            city="上海",
            province="上海",
            tier="reach",
            estimated_rank=(max(1, rank - 3000), max(1, rank - 1500)),
            admission_probability=0.28,
            reference_score=score + 12,
            confidence="yellow",
            reason=f"参考位次比你高约 1500-3000，历史近三年录取小年概率提升；专业强、地域优。",
            subject_match=True,
        ),
        RecommendationItem(
            id="reach-02",
            rank=2,
            school_name="浙江大学",
            school_level="985",
            major_name="信息与计算科学",
            city="杭州",
            province="浙江",
            tier="reach",
            estimated_rank=(max(1, rank - 2500), max(1, rank - 800)),
            admission_probability=0.35,
            reference_score=score + 8,
            confidence="yellow",
            reason=f"冷门专业组，近两年断档一次；建议前 3 志愿冲一冲。",
            subject_match=True,
        ),
        # ---- 稳 ----
        RecommendationItem(
            id="match-01",
            rank=3,
            school_name="华南理工大学",
            school_level="985",
            major_name="软件工程",
            city="广州",
            province="广东",
            tier="match",
            estimated_rank=(rank - 500, rank + 500),
            admission_probability=0.72,
            reference_score=score,
            confidence="green",
            reason=f"位次与近三年录取中位数完全吻合，稳档首选；专业实力强。",
            subject_match=True,
        ),
        RecommendationItem(
            id="match-02",
            rank=4,
            school_name="武汉大学",
            school_level="985",
            major_name="电子信息类",
            city="武汉",
            province="湖北",
            tier="match",
            estimated_rank=(rank - 800, rank + 300),
            admission_probability=0.68,
            reference_score=score + 2,
            confidence="green",
            reason=f"招生计划本年扩招 8%，稳档概率提升。",
            subject_match=True,
        ),
        # ---- 保 ----
        RecommendationItem(
            id="safety-01",
            rank=5,
            school_name="西南交通大学",
            school_level="211",
            major_name="交通运输工程",
            city="成都",
            province="四川",
            tier="safety",
            estimated_rank=(rank + 3000, rank + 8000),
            admission_probability=0.94,
            reference_score=score - 15,
            confidence="green",
            reason=f"位次高于录取线 3000+，兜底稳妥；行业特色院校，就业强。",
            subject_match=True,
        ),
        RecommendationItem(
            id="safety-02",
            rank=6,
            school_name="福州大学",
            school_level="211",
            major_name="计算机类",
            city="福州",
            province="福建",
            tier="safety",
            estimated_rank=(rank + 5000, rank + 12000),
            admission_probability=0.97,
            reference_score=score - 25,
            confidence="green",
            reason=f"最后兜底，几乎无风险；建议放在志愿末位。",
            subject_match=True,
        ),
    ]
