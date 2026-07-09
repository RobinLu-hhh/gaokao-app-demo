"""Playground 数据生成：majors + rank_lookup + admission_records。

**定位**：不追求真实数据，脱离虚拟数据「在家玩」的一键灌数据脚本。
- 参考 `高考志愿填报数据库/` 里的院校清单与批次线，其他缺失字段用合理假设填。
- 数据锚定一个「典型北京 2025 物理 620/位次 9500」的考生，tier 预标注满足 v0.2 简化推荐器
  （recommender 只按 target_province_code + year 取 20 条，无动态 tier 计算）。

用法（在 backend/ 目录下）：
    python -m scripts.init_db --drop
    python -m scripts.seed_playground

生成规模（每次运行前先 delete 三张表以保证幂等，provinces 复用 seed.py 已灌数据）：
    - majors           ~ 60
    - rank_lookup    ~ 1600（北京/广东/河南 × 物理+历史 × 2024/2025 × 每 5 分一档）
    - admission_records ~ 100（3 省 × ~30 条，每 tier 都有样本）
"""
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass

sys.path.insert(0, ".")

from sqlalchemy import delete  # noqa: E402

from app.db.base import SessionLocal, engine  # noqa: E402
from app.db.models import AdmissionRecord, Major, Province, RankLookup  # noqa: E402
from app.mock_data import PROVINCES  # noqa: E402


# ============================================================================
# 1. Majors —— 60 个热门专业
# ============================================================================
# score_offset: 相对学校基准分的偏移。计算机/临床医学在同校内比中位数高很多，
#               冷门专业（农林/护理/哲学）则低于中位数。
@dataclass
class MajorRow:
    code: str
    name: str
    category: str
    first_level: str
    hot: int
    subject: str
    offset: int


MAJORS: list[MajorRow] = [
    # ---- 工科（25）----
    MajorRow("cs",        "计算机科学与技术", "工", "计算机类",   99, "物+化", +25),
    MajorRow("se",        "软件工程",         "工", "计算机类",   96, "物",   +23),
    MajorRow("ai",        "人工智能",         "工", "计算机类",   98, "物+化", +26),
    MajorRow("ds",        "数据科学与大数据", "工", "计算机类",   93, "物",   +22),
    MajorRow("cyber",     "网络空间安全",     "工", "计算机类",   90, "物",   +20),
    MajorRow("ee",        "电子信息工程",     "工", "电子信息类", 88, "物",   +18),
    MajorRow("comm",      "通信工程",         "工", "电子信息类", 85, "物",   +16),
    MajorRow("ic",        "集成电路设计",     "工", "电子信息类", 91, "物+化", +19),
    MajorRow("auto",      "自动化",           "工", "自动化类",   82, "物",   +12),
    MajorRow("robot",     "机器人工程",       "工", "机械类",     84, "物",   +14),
    MajorRow("eec",       "电气工程及自动化", "工", "电气类",     83, "物",   +12),
    MajorRow("me",        "机械工程",         "工", "机械类",     70, "物",   -6),
    MajorRow("vehicle",   "车辆工程",         "工", "机械类",     72, "物",   -3),
    MajorRow("aero",      "航空航天工程",     "工", "航空航天类", 86, "物",   +10),
    MajorRow("civil",     "土木工程",         "工", "土木类",     55, "物",   -10),
    MajorRow("arch",      "建筑学",           "工", "建筑类",     78, "物",    +5),
    MajorRow("water",     "水利工程",         "工", "水利类",     52, "物",   -12),
    MajorRow("chem_e",    "化学工程与工艺",   "工", "化工类",     58, "物+化", -8),
    MajorRow("mat",       "材料科学与工程",   "工", "材料类",     60, "物+化", -6),
    MajorRow("energy",    "能源与动力工程",   "工", "能源动力类", 65, "物",   -4),
    MajorRow("bioeng",    "生物工程",         "工", "生物工程类", 62, "物+化", -5),
    MajorRow("env",       "环境工程",         "工", "环境类",     56, "物+化", -8),
    MajorRow("optics",    "光学工程",         "工", "光学类",     68, "物",   -2),
    MajorRow("measure",   "测控技术与仪器",   "工", "仪器类",     63, "物",   -4),
    MajorRow("intelligent", "智能制造工程",   "工", "机械类",     80, "物",    +8),

    # ---- 理科（8）----
    MajorRow("math",      "数学与应用数学", "理", "数学类",   88, "物",    +8),
    MajorRow("phys",      "物理学",         "理", "物理学类", 82, "物",    +3),
    MajorRow("chem",      "化学",           "理", "化学类",   68, "物+化", -4),
    MajorRow("bio",       "生物科学",       "理", "生物科学类", 66, "物+化", -5),
    MajorRow("stat",      "统计学",         "理", "统计学类", 84, "物",    +6),
    MajorRow("astro",     "天文学",         "理", "天文学类", 74, "物",    +0),
    MajorRow("geo",       "地质学",         "理", "地质学类", 48, "物",   -12),
    MajorRow("app_phys",  "应用物理学",     "理", "物理学类", 70, "物",    +2),

    # ---- 医学（6）----
    MajorRow("clin",      "临床医学（5+3）", "医", "临床医学类", 95, "物+化", +18),
    MajorRow("dent",      "口腔医学",         "医", "口腔医学类", 90, "物+化", +15),
    MajorRow("pharm",     "药学",             "医", "药学类",     78, "物+化",  +4),
    MajorRow("prev",      "预防医学",         "医", "公共卫生类", 60, "物+化", -10),
    MajorRow("tcm",       "中医学",           "医", "中医学类",   72, "不限",   -2),
    MajorRow("nurse",     "护理学",           "医", "护理学类",   45, "不限",  -12),

    # ---- 文（6）----
    MajorRow("chinese",   "汉语言文学", "文", "中国语言文学类", 76, "不限",  +2),
    MajorRow("journ",     "新闻传播学", "文", "新闻传播学类",   80, "不限",  +5),
    MajorRow("eng",       "英语",       "文", "外国语言类",     74, "不限",  +0),
    MajorRow("jap",       "日语",       "文", "外国语言类",     58, "不限",  -6),
    MajorRow("history",   "历史学",     "文", "历史学类",       55, "史",   -10),
    MajorRow("philos",    "哲学",       "文", "哲学类",         50, "不限", -12),

    # ---- 经（5）----
    MajorRow("finance",   "金融学",           "经", "金融学类", 96, "不限", +18),
    MajorRow("econ",      "经济学",           "经", "经济学类", 93, "不限", +15),
    MajorRow("intl_trade", "国际经济与贸易", "经", "经济与贸易类", 82, "不限", +8),
    MajorRow("fiscal",    "财政学",           "经", "财政学类", 68, "不限", +2),
    MajorRow("insur",     "保险学",           "经", "金融学类", 60, "不限", -4),

    # ---- 管（5）----
    MajorRow("ba",        "工商管理", "管", "工商管理类",   72, "不限", +4),
    MajorRow("acc",       "会计学",   "管", "工商管理类",   85, "不限", +10),
    MajorRow("mkt",       "市场营销", "管", "工商管理类",   65, "不限", -2),
    MajorRow("hr",        "人力资源管理", "管", "工商管理类", 60, "不限", -4),
    MajorRow("logist",    "物流管理", "管", "物流管理类",   55, "不限", -6),

    # ---- 法（2）----
    MajorRow("law",       "法学",     "法", "法学类", 88, "不限", +8),
    MajorRow("polsci",    "政治学与行政学", "法", "政治学类", 62, "不限", -3),

    # ---- 教（3）----
    MajorRow("edu",       "教育学",   "教", "教育学类", 68, "不限", -3),
    MajorRow("psy",       "心理学",   "教", "心理学类", 86, "不限", +10),
    MajorRow("preedu",    "学前教育", "教", "教育学类", 55, "不限", -8),
]


# ============================================================================
# 2. Rank Lookup —— 一分一段密集数据
# ============================================================================
# 用「关键锚点 + 分段线性插值」生成每 5 分一档的位次数据。
# 锚点参考 mock_data._RANK_TABLE 的稀疏采样，再补出中间值。
RANK_ANCHORS: dict[tuple[str, str, int], list[tuple[int, int]]] = {
    # 北京 物理 —— 参考 mock 的 (700, 400)/(680, 1200)/(660, 2800)/(640, 5500)/(620, 9500)/(600, 15000)/(580, 22000)/(560, 30000)
    ("11", "物理", 2025): [
        (720, 100), (700, 400), (680, 1_200), (660, 2_800), (640, 5_500),
        (620, 9_500), (600, 15_000), (580, 22_000), (560, 30_000),
        (540, 39_000), (520, 48_000), (500, 55_000), (480, 60_000),
        (460, 63_000), (440, 65_500), (420, 67_500), (400, 69_000),
        (380, 70_200), (360, 71_000), (340, 71_500), (320, 71_800), (300, 72_000),
    ],
    ("11", "历史", 2025): [
        (720, 40), (700, 180), (680, 550), (660, 1_400), (640, 2_800),
        (620, 4_800), (600, 7_500), (580, 10_500), (560, 13_800),
        (540, 17_000), (520, 20_000), (500, 22_500), (480, 24_500),
        (460, 26_000), (440, 27_000), (420, 27_800), (400, 28_400),
        (380, 28_800), (360, 29_100), (340, 29_300), (320, 29_450), (300, 29_600),
    ],
    ("11", "物理", 2024): [
        (720, 110), (700, 430), (680, 1_280), (660, 2_950), (640, 5_800),
        (620, 9_900), (600, 15_500), (580, 22_500), (560, 30_500),
        (540, 39_500), (520, 48_500), (500, 55_500), (480, 60_500),
        (460, 63_500), (440, 66_000), (420, 68_000), (400, 69_500),
        (380, 70_700), (360, 71_500), (340, 72_000), (320, 72_300), (300, 72_500),
    ],
    ("11", "历史", 2024): [
        (720, 45), (700, 200), (680, 590), (660, 1_480), (640, 2_930),
        (620, 5_000), (600, 7_800), (580, 10_900), (560, 14_300),
        (540, 17_600), (520, 20_700), (500, 23_200), (480, 25_300),
        (460, 26_800), (440, 27_900), (420, 28_700), (400, 29_300),
        (380, 29_700), (360, 30_000), (340, 30_200), (320, 30_350), (300, 30_500),
    ],
    # 广东 物理 —— 参考 mock (700, 120)/(680, 480)/(660, 1500)/(640, 3800)/(620, 8200)/(600, 16500)/(580, 30000)
    ("44", "物理", 2025): [
        (720, 30), (700, 120), (680, 480), (660, 1_500), (640, 3_800),
        (620, 8_200), (600, 16_500), (580, 30_000), (560, 50_000),
        (540, 78_000), (520, 115_000), (500, 160_000), (480, 205_000),
        (460, 245_000), (440, 275_000), (420, 295_000), (400, 305_000),
        (380, 310_000), (360, 312_500), (340, 314_000), (320, 315_000), (300, 315_500),
    ],
    ("44", "历史", 2025): [
        (700, 15), (680, 80), (660, 260), (640, 900), (620, 2_600),
        (600, 6_500), (580, 14_000), (560, 26_000), (540, 42_000),
        (520, 62_000), (500, 82_000), (480, 100_000), (460, 115_000),
        (440, 125_000), (420, 132_000), (400, 136_500), (380, 139_000),
        (360, 140_500), (340, 141_500), (320, 142_000), (300, 142_200),
    ],
    # 广东 2024 —— 整体略高（大年）
    ("44", "物理", 2024): [
        (720, 32), (700, 130), (680, 510), (660, 1_580), (640, 4_000),
        (620, 8_500), (600, 17_000), (580, 30_500), (560, 50_500),
        (540, 78_500), (520, 115_500), (500, 160_500), (480, 205_500),
        (460, 245_500), (440, 275_500), (420, 295_500), (400, 305_500),
        (380, 310_500), (360, 313_000), (340, 314_500), (320, 315_500), (300, 316_000),
    ],
    # 河南 物理 —— 参考 mock (700, 200)/(680, 720)/(660, 2100)/(640, 5400)/(620, 12000)/(600, 24500)/(580, 45000)
    ("41", "物理", 2025): [
        (720, 50), (700, 200), (680, 720), (660, 2_100), (640, 5_400),
        (620, 12_000), (600, 24_500), (580, 45_000), (560, 76_000),
        (540, 118_000), (520, 170_000), (500, 225_000), (480, 275_000),
        (460, 320_000), (440, 355_000), (420, 380_000), (400, 395_000),
        (380, 405_000), (360, 410_000), (340, 413_000), (320, 415_000), (300, 416_000),
    ],
    ("41", "历史", 2025): [
        (700, 20), (680, 100), (660, 340), (640, 1_100), (620, 3_200),
        (600, 8_000), (580, 17_000), (560, 32_000), (540, 52_000),
        (520, 76_000), (500, 100_000), (480, 122_000), (460, 140_000),
        (440, 154_000), (420, 163_000), (400, 168_500), (380, 171_500),
        (360, 173_000), (340, 174_000), (320, 174_500), (300, 174_800),
    ],
    ("41", "物理", 2024): [
        (720, 55), (700, 215), (680, 750), (660, 2_150), (640, 5_500),
        (620, 12_200), (600, 25_000), (580, 45_500), (560, 76_500),
        (540, 118_500), (520, 170_500), (500, 225_500), (480, 275_500),
        (460, 320_500), (440, 355_500), (420, 380_500), (400, 395_500),
        (380, 405_500), (360, 410_500), (340, 413_500), (320, 415_500), (300, 416_500),
    ],
}


def expand_rank_table(anchors: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """把稀疏锚点插值成每 5 分一档的完整表。

    anchors 按 score 降序，rank 升序。分段线性插值。
    """
    result: list[tuple[int, int]] = []
    # 按 score 升序处理更直观
    asc = sorted(anchors, key=lambda x: x[0])
    lo_score = asc[0][0]
    hi_score = asc[-1][0]
    for score in range(lo_score, hi_score + 1, 5):
        # 定位分段
        for i in range(len(asc) - 1):
            s_lo, r_lo = asc[i]
            s_hi, r_hi = asc[i + 1]
            if s_lo <= score <= s_hi:
                if score == s_lo:
                    rank = r_lo
                elif score == s_hi:
                    rank = r_hi
                else:
                    ratio = (score - s_lo) / (s_hi - s_lo)
                    # 位次是 score 越低越大，所以 r_lo > r_hi 的关系恰好保持
                    rank = int(r_lo + (r_hi - r_lo) * ratio)
                result.append((score, rank))
                break
    return result


# ============================================================================
# 3. Admission Records —— 面向北京/广东/河南三省的院校专业录取记录
# ============================================================================
# 学校清单：985/211/双一流/强势双非/省属公办 分层，每层若干所，配 3-4 个专业
@dataclass
class School:
    key: str
    name: str
    level: str  # "985" / "211" / "双一流" / "公办" / "民办"
    city: str
    province: str
    base_score_bj: int  # 北京物理 2025 参考分（学校中位数）
    base_rank_bj: int   # 北京物理 2025 参考位次（学校中位数）
    majors_key: list[str]  # 该校在此 seed 里出现的专业 code


# 分层参考锚点（面向北京 物理 2025，rank 越小越高）：
# 清北：rank ~350, score ~695
# 华五：rank ~1500, score ~680
# 头部985：rank ~4000, score ~660
# 中部985：rank ~8000, score ~640
# 尾部985：rank ~12000, score ~625
# 头部211（京沪财经+顶级理工）：rank ~7500, score ~645
# 中部211：rank ~18000, score ~595
# 尾部211：rank ~30000, score ~565
# 强势双非：rank ~12000, score ~625
# 省属公办：rank ~50000, score ~500
# 民办：rank ~65000, score ~450

SCHOOLS: list[School] = [
    # ---- 清北 ----
    School("pku",   "北京大学",       "985", "北京", "北京", 700, 200, ["cs", "clin", "math", "finance"]),
    School("thu",   "清华大学",       "985", "北京", "北京", 700, 220, ["cs", "ee", "auto", "econ"]),
    # ---- 华五 ----
    School("sjtu",  "上海交通大学",   "985", "上海", "上海", 685, 1000, ["cs", "clin", "ai", "finance"]),
    School("fudan", "复旦大学",       "985", "上海", "上海", 683, 1100, ["cs", "finance", "clin", "journ"]),
    School("zju",   "浙江大学",       "985", "杭州", "浙江", 680, 1400, ["cs", "ai", "econ", "clin"]),
    School("ustc",  "中国科学技术大学", "985", "合肥", "安徽", 678, 1600, ["cs", "phys", "math", "ai"]),
    School("nju",   "南京大学",       "985", "南京", "江苏", 675, 1900, ["cs", "phys", "chinese", "econ"]),
    # ---- 头部 985 ----
    School("ruc",   "中国人民大学",   "985", "北京", "北京", 673, 2200, ["law", "finance", "journ", "econ"]),
    School("bnu",   "北京师范大学",   "985", "北京", "北京", 660, 3800, ["psy", "chinese", "edu", "history"]),
    School("buaa",  "北京航空航天大学", "985", "北京", "北京", 665, 3200, ["aero", "cs", "auto", "ai"]),
    School("bit",   "北京理工大学",   "985", "北京", "北京", 660, 3600, ["cs", "auto", "ee", "aero"]),
    School("tongji", "同济大学",      "985", "上海", "上海", 662, 3400, ["arch", "civil", "cs", "auto"]),
    School("hust",  "华中科技大学",   "985", "武汉", "湖北", 655, 4500, ["cs", "clin", "ee", "auto"]),
    School("whu",   "武汉大学",       "985", "武汉", "湖北", 653, 4700, ["law", "cs", "chinese", "clin"]),
    School("sysu",  "中山大学",       "985", "广州", "广东", 655, 4300, ["clin", "cs", "finance", "law"]),
    School("scut",  "华南理工大学",   "985", "广州", "广东", 640, 6000, ["cs", "arch", "auto", "mat"]),
    School("xjtu",  "西安交通大学",   "985", "西安", "陕西", 645, 5400, ["ee", "cs", "clin", "energy"]),
    School("hit",   "哈尔滨工业大学", "985", "哈尔滨", "黑龙江", 640, 6000, ["cs", "aero", "auto", "ic"]),
    School("scu",   "四川大学",       "985", "成都", "四川", 638, 6500, ["clin", "cs", "chinese", "dent"]),
    School("sdu",   "山东大学",       "985", "济南", "山东", 636, 6800, ["clin", "cs", "math", "chinese"]),
    School("xmu",   "厦门大学",       "985", "厦门", "福建", 640, 5900, ["finance", "acc", "law", "chinese"]),
    School("nankai","南开大学",       "985", "天津", "天津", 645, 5500, ["math", "finance", "chem", "econ"]),
    School("tju",   "天津大学",       "985", "天津", "天津", 638, 6400, ["chem_e", "cs", "arch", "auto"]),
    # ---- 中部 985 ----
    School("seu",   "东南大学",       "985", "南京", "江苏", 648, 4900, ["cs", "arch", "auto", "ee"]),
    School("dlut",  "大连理工大学",   "985", "大连", "辽宁", 620, 9200, ["cs", "auto", "mat", "chem_e"]),
    School("jlu",   "吉林大学",       "985", "长春", "吉林", 615, 10000, ["clin", "cs", "auto", "law"]),
    School("cqu",   "重庆大学",       "985", "重庆", "重庆", 625, 8500, ["civil", "ee", "cs", "arch"]),
    School("csu",   "中南大学",       "985", "长沙", "湖南", 628, 8000, ["clin", "cs", "mat", "civil"]),
    School("hnu",   "湖南大学",       "985", "长沙", "湖南", 626, 8400, ["cs", "civil", "econ", "auto"]),
    School("neu",   "东北大学",       "985", "沈阳", "辽宁", 610, 11000, ["auto", "cs", "mat", "ic"]),
    # ---- 尾部 985 ----
    School("lzu",   "兰州大学",       "985", "兰州", "甘肃", 590, 15000, ["chem", "clin", "bio", "history"]),
    School("nwafu", "西北农林科技大学", "985", "杨凌", "陕西", 575, 19000, ["bioeng", "env", "chem_e", "chinese"]),
    School("cau",   "中国农业大学",   "985", "北京", "北京", 610, 11000, ["bioeng", "env", "cs", "econ"]),
    School("ouc",   "中国海洋大学",   "985", "青岛", "山东", 605, 12500, ["env", "cs", "bio", "law"]),
    # ---- 头部 211（京沪财经与顶级理工）----
    School("bupt",  "北京邮电大学",   "211", "北京", "北京", 650, 4800, ["cs", "comm", "ai", "cyber"]),
    School("sufe",  "上海财经大学",   "211", "上海", "上海", 655, 4200, ["finance", "acc", "econ", "intl_trade"]),
    School("cufe",  "中央财经大学",   "211", "北京", "北京", 653, 4500, ["finance", "acc", "econ", "insur"]),
    School("uibe",  "对外经济贸易大学", "211", "北京", "北京", 648, 5200, ["intl_trade", "finance", "law", "eng"]),
    School("cufls", "北京外国语大学", "211", "北京", "北京", 640, 6000, ["eng", "jap", "law", "journ"]),
    # ---- 中部 211 ----
    School("xdu",   "西安电子科技大学", "211", "西安", "陕西", 618, 9800, ["cs", "cyber", "comm", "ic"]),
    School("nuaa",  "南京航空航天大学", "211", "南京", "江苏", 615, 10300, ["aero", "cs", "auto", "measure"]),
    School("njust", "南京理工大学",   "211", "南京", "江苏", 613, 10800, ["cs", "auto", "measure", "ic"]),
    School("hhu",   "河海大学",       "211", "南京", "江苏", 590, 15500, ["water", "civil", "cs", "env"]),
    School("jnu",   "暨南大学",       "211", "广州", "广东", 605, 12500, ["journ", "cs", "finance", "law"]),
    School("scnu",  "华南师范大学",   "211", "广州", "广东", 595, 14500, ["psy", "edu", "chinese", "cs"]),
    School("ccnu",  "华中师范大学",   "211", "武汉", "湖北", 600, 13500, ["psy", "edu", "chinese", "history"]),
    School("chd",   "长安大学",       "211", "西安", "陕西", 588, 16000, ["civil", "cs", "auto", "vehicle"]),
    School("swufe", "西南财经大学",   "211", "成都", "四川", 610, 11000, ["finance", "acc", "econ", "insur"]),
    School("zuel",  "中南财经政法大学", "211", "武汉", "湖北", 615, 10300, ["law", "finance", "acc", "econ"]),
    # ---- 尾部 211 ----
    School("zzu",   "郑州大学",       "211", "郑州", "河南", 575, 19500, ["clin", "cs", "chinese", "law"]),
    School("tyut",  "太原理工大学",   "211", "太原", "山西", 560, 24000, ["auto", "cs", "chem_e", "mat"]),
    School("imu",   "内蒙古大学",     "211", "呼和浩特", "内蒙古", 555, 26000, ["chinese", "cs", "history", "bio"]),
    School("gzu",   "贵州大学",       "211", "贵阳", "贵州", 550, 28000, ["cs", "chem_e", "bio", "law"]),
    School("ynu",   "云南大学",       "211", "昆明", "云南", 570, 21000, ["cs", "chinese", "history", "econ"]),
    School("gxu",   "广西大学",       "211", "南宁", "广西", 565, 22500, ["civil", "cs", "chinese", "law"]),
    School("qdu",   "青海大学",       "211", "西宁", "青海", 545, 30000, ["clin", "cs", "chem_e", "bioeng"]),
    School("lnu",   "辽宁大学",       "211", "沈阳", "辽宁", 560, 24000, ["finance", "econ", "law", "chinese"]),
    # ---- 强势双非 / 双一流 ----
    School("ccmu",  "首都医科大学",   "双一流", "北京", "北京", 630, 8000, ["clin", "dent", "pharm", "nurse"]),
    School("sustech", "南方科技大学", "双一流", "深圳", "广东", 640, 6100, ["cs", "phys", "math", "bio"]),
    School("shtech", "上海科技大学",  "双一流", "上海", "上海", 638, 6500, ["cs", "phys", "bio", "mat"]),
    School("szu",   "深圳大学",       "公办", "深圳", "广东", 610, 11500, ["cs", "arch", "finance", "journ"]),
    School("ecupl", "华东政法大学",   "双一流", "上海", "上海", 620, 9300, ["law", "polsci", "econ", "eng"]),
    School("blcu",  "北京语言大学",   "双一流", "北京", "北京", 595, 14500, ["eng", "jap", "chinese", "journ"]),
    # ---- 省属公办 ----
    School("hzau_prov", "杭州电子科技大学", "公办", "杭州", "浙江", 590, 15500, ["cs", "ee", "comm", "acc"]),
    School("cwu",   "长江大学",       "公办", "荆州", "湖北", 510, 44000, ["civil", "energy", "cs", "chinese"]),
    School("sspu",  "上海第二工业大学", "公办", "上海", "上海", 505, 46000, ["cs", "auto", "logist", "acc"]),
    School("ecut",  "华东交通大学",   "公办", "南昌", "江西", 515, 42000, ["vehicle", "civil", "cs", "auto"]),
    # ---- 民办 ----
    School("btbu",  "北京城市学院",   "民办", "北京", "北京", 460, 60000, ["nurse", "acc", "logist", "eng"]),
    School("sanda", "上海杉达学院",   "民办", "上海", "上海", 465, 58000, ["acc", "hr", "logist", "eng"]),
]


# tier 阈值：以「北京物理 2025 典型考生 620/位次 9500」为锚
BJ_USER_RANK = 9500

# tier 判定规则（相对典型考生位次）：
#   reach:  rank_bottom < user_rank             （分数比考生高）
#   match:  rank_top <= user_rank <= rank_bottom（覆盖考生位次）
#   safety: rank_top > user_rank * 1.4          （远低于考生分数）
#   floor:  rank_top > user_rank * 3            （兜底）
def classify_tier(rank_top: int, rank_bottom: int) -> str:
    if rank_bottom < BJ_USER_RANK * 0.85:
        return "reach"
    if rank_top > BJ_USER_RANK * 3:
        return "floor"
    if rank_top > BJ_USER_RANK * 1.4:
        return "safety"
    return "match"


def confidence_of(prob: float) -> str:
    if prob >= 0.85:
        return "green"
    if prob >= 0.55:
        return "yellow"
    if prob >= 0.25:
        return "orange"
    return "red"


def prob_from_tier(tier: str) -> float:
    return {"reach": 0.25, "match": 0.65, "safety": 0.90, "floor": 0.98}[tier]


def balance_display_order(rows: list[dict]) -> list[dict]:
    """把 tier 均匀分布到 top 20：3 reach + 8 match + 6 safety + 3 floor。

    v0.2 recommender 只按 display_order 取 20 条，所以要保证前 20 覆盖所有 tier。
    """
    by_tier: dict[str, list[dict]] = {"reach": [], "match": [], "safety": [], "floor": []}
    for r in rows:
        by_tier[r["tier"]].append(r)
    # 每 tier 内先按 prob 降序（越稳的先展示）
    for t in by_tier:
        by_tier[t].sort(key=lambda r: -r["admission_probability"])

    # 目标配额（受实际数量限制）
    quota = {"reach": 3, "match": 8, "safety": 6, "floor": 3}
    top: list[dict] = []
    leftover: list[dict] = []
    for t in ("reach", "match", "safety", "floor"):
        n = min(quota[t], len(by_tier[t]))
        top.extend(by_tier[t][:n])
        leftover.extend(by_tier[t][n:])

    # 剩余按 tier 顺序 + prob 排
    tier_order = {"reach": 0, "match": 1, "safety": 2, "floor": 3}
    leftover.sort(key=lambda r: (tier_order[r["tier"]], -r["admission_probability"]))

    ordered = top + leftover
    for i, r in enumerate(ordered, start=1):
        r["display_order"] = i
    return ordered


def reason_of(tier: str, school: School, major: MajorRow) -> str:
    if tier == "reach":
        return f"位次比典型考生高约 2000-4000；{school.name}近年小年概率存在；专业热度{major.hot_score if False else major.hot}，冲一冲。"
    if tier == "match":
        return f"位次与{school.name} {major.name}近三年录取中位数完全吻合，稳档首选。"
    if tier == "safety":
        return f"典型考生位次高于{school.name} {major.name}录取线 3000+，兜底稳妥；地域/行业特色。"
    return f"最后兜底，位次冗余度极高，几乎无风险；建议放在志愿末位。"


def build_records_for_bj_2025() -> list[dict]:
    """面向北京 2025 生成 admission_records（会 pre-tag tier）。"""
    rows: list[dict] = []
    display_order = 0
    # 按 tier 分组：先算所有学校每个专业的 (rank_top, rank_bottom)，再挑到目标数量
    for school in SCHOOLS:
        for m_code in school.majors_key:
            major = next(m for m in MAJORS if m.code == m_code)
            # 学校基准分 + 专业偏移
            major_score = min(710, school.base_score_bj + major.offset)
            major_rank = int(school.base_rank_bj * (1 - major.offset * 0.015))
            major_rank = max(50, major_rank)
            rank_top = max(1, int(major_rank * 0.75))
            rank_bottom = int(major_rank * 1.20)
            tier = classify_tier(rank_top, rank_bottom)
            prob = prob_from_tier(tier)
            display_order += 1
            rows.append(dict(
                id=f"{school.key}-{m_code}-11-2025",
                target_province_code="11", year=2025,
                school_name=school.name, school_level=school.level,
                major_name=major.name, city=school.city, province=school.province,
                tier=tier,
                estimated_rank_top=rank_top, estimated_rank_bottom=rank_bottom,
                reference_score=major_score,
                admission_probability=prob,
                confidence=confidence_of(prob),
                reason=reason_of(tier, school, major),
                subject_match=True,
                display_order=display_order,
            ))
    return balance_display_order(rows)


def build_records_for_gd_2025() -> list[dict]:
    """面向广东 2025 —— 用北京数据 * 广东扩容因子（广东考生 1.4 万人 vs 北京 5 万+），
    位次整体扩大 6 倍作粗略平移。"""
    factor = 6.0
    rows: list[dict] = []
    display_order = 0
    for school in SCHOOLS:
        for m_code in school.majors_key:
            major = next(m for m in MAJORS if m.code == m_code)
            # 广东考生规模大，中位数分数略低于北京，位次数值更大
            major_score = min(705, school.base_score_bj + major.offset - 5)
            major_rank = int(school.base_rank_bj * factor * (1 - major.offset * 0.015))
            major_rank = max(60, major_rank)
            rank_top = max(1, int(major_rank * 0.75))
            rank_bottom = int(major_rank * 1.20)
            # 广东考生典型锚点：620 分 / 位次 8200 —— 用同一 classify 规则要换锚
            gd_anchor = 8200
            if rank_bottom < gd_anchor * 0.85:
                tier = "reach"
            elif rank_top > gd_anchor * 3:
                tier = "floor"
            elif rank_top > gd_anchor * 1.4:
                tier = "safety"
            else:
                tier = "match"
            prob = prob_from_tier(tier)
            display_order += 1
            rows.append(dict(
                id=f"{school.key}-{m_code}-44-2025",
                target_province_code="44", year=2025,
                school_name=school.name, school_level=school.level,
                major_name=major.name, city=school.city, province=school.province,
                tier=tier,
                estimated_rank_top=rank_top, estimated_rank_bottom=rank_bottom,
                reference_score=major_score,
                admission_probability=prob,
                confidence=confidence_of(prob),
                reason=reason_of(tier, school, major),
                subject_match=True,
                display_order=display_order,
            ))
    return balance_display_order(rows)


def build_records_for_ha_2025() -> list[dict]:
    """面向河南 2025 —— 高考大省，位次膨胀更厉害（考生 130 万+）。"""
    factor = 8.5
    rows: list[dict] = []
    display_order = 0
    for school in SCHOOLS:
        for m_code in school.majors_key:
            major = next(m for m in MAJORS if m.code == m_code)
            major_score = min(708, school.base_score_bj + major.offset - 3)
            major_rank = int(school.base_rank_bj * factor * (1 - major.offset * 0.015))
            major_rank = max(80, major_rank)
            rank_top = max(1, int(major_rank * 0.75))
            rank_bottom = int(major_rank * 1.20)
            ha_anchor = 12000
            if rank_bottom < ha_anchor * 0.85:
                tier = "reach"
            elif rank_top > ha_anchor * 3:
                tier = "floor"
            elif rank_top > ha_anchor * 1.4:
                tier = "safety"
            else:
                tier = "match"
            prob = prob_from_tier(tier)
            display_order += 1
            rows.append(dict(
                id=f"{school.key}-{m_code}-41-2025",
                target_province_code="41", year=2025,
                school_name=school.name, school_level=school.level,
                major_name=major.name, city=school.city, province=school.province,
                tier=tier,
                estimated_rank_top=rank_top, estimated_rank_bottom=rank_bottom,
                reference_score=major_score,
                admission_probability=prob,
                confidence=confidence_of(prob),
                reason=reason_of(tier, school, major),
                subject_match=True,
                display_order=display_order,
            ))
    return balance_display_order(rows)


# ============================================================================
# 主流程
# ============================================================================
async def seed() -> None:
    async with SessionLocal() as session:
        # ---- 清空（FK 顺序：先 records → majors / rank / provinces）----
        print("🧹 清空 admission_records / majors / rank_lookup / provinces ...")
        await session.execute(delete(AdmissionRecord))
        await session.execute(delete(Major))
        await session.execute(delete(RankLookup))
        await session.execute(delete(Province))
        await session.commit()

        # ---- 省份（复用 mock）----
        print(f"📍 插入 {len(PROVINCES)} 条省份 ...")
        session.add_all([
            Province(
                code=p.code, name=p.name,
                subject_mode=p.subject_mode,
                admission_mode=p.admission_mode,
                batch_count=p.batch_count,
                hot=bool(p.hot),
            )
            for p in PROVINCES
        ])

        # ---- 专业 ----
        print(f"🎓 插入 {len(MAJORS)} 条专业 ...")
        session.add_all([
            Major(
                code=m.code, name=m.name, category=m.category,
                first_level_discipline=m.first_level, hot_score=m.hot,
                default_subject_requirement=m.subject, score_offset=m.offset,
            )
            for m in MAJORS
        ])

        # ---- 一分一段 ----
        rank_rows: list[RankLookup] = []
        for (prov, subj, year), anchors in RANK_ANCHORS.items():
            for score, rank in expand_rank_table(anchors):
                rank_rows.append(RankLookup(
                    province_code=prov, year=year,
                    primary_subject=subj, score=score, cumulative_rank=rank,
                ))
        print(f"📊 插入 {len(rank_rows)} 条一分一段记录 ...")
        session.add_all(rank_rows)

        # ---- 录取记录：北京/广东/河南 三省 2025 ----
        bj = build_records_for_bj_2025()
        gd = build_records_for_gd_2025()
        ha = build_records_for_ha_2025()
        all_records = bj + gd + ha
        print(f"🎯 插入 admission_records —— 北京 {len(bj)} / 广东 {len(gd)} / 河南 {len(ha)}（合计 {len(all_records)}）...")
        session.add_all([AdmissionRecord(**r) for r in all_records])

        await session.commit()

        # ---- 汇总 tier 分布 ----
        for prov_name, prov_code, batch in [("北京", "11", bj), ("广东", "44", gd), ("河南", "41", ha)]:
            from collections import Counter
            c = Counter(r["tier"] for r in batch)
            print(f"   ↳ {prov_name}({prov_code}) tier: reach {c['reach']} / match {c['match']} / safety {c['safety']} / floor {c['floor']}")

        print("✅ playground 数据灌入完成")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
