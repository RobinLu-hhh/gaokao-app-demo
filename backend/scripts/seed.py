"""种子数据灌入脚本。

从 app.mock_data 复用已有的省份 / 一分一段 / 冲稳保样本，写入 MySQL。
为幂等：每次执行先清空三张表再插入。

用法（在 backend/ 目录下）：
    python -m scripts.seed
"""
from __future__ import annotations

import asyncio
import sys

sys.path.insert(0, ".")

from sqlalchemy import delete  # noqa: E402

from app.db.base import SessionLocal, engine  # noqa: E402
from app.db.models import AdmissionRecord, Province, RankLookup  # noqa: E402
from app.mock_data import PROVINCES, _RANK_TABLE  # noqa: E402


# ---------- 冲稳保种子（面向广东 2025 年 8200 位次的典型考生）----------
# 参考位次为绝对值（数值小=名次靠前）。tier 已由业务预标注。
ADMISSION_SEED: list[dict] = [
    dict(
        id="sjtu-cs-44-2025", tier="reach", display_order=1,
        school_name="上海交通大学", school_level="985",
        major_name="计算机科学与技术", city="上海", province="上海",
        estimated_rank_top=5200, estimated_rank_bottom=6700,
        reference_score=632, admission_probability=0.28, confidence="yellow",
        reason="参考位次比典型考生高约 1500-3000，历史近三年录取小年概率提升；专业强、地域优。",
        subject_match=True,
    ),
    dict(
        id="zju-info-44-2025", tier="reach", display_order=2,
        school_name="浙江大学", school_level="985",
        major_name="信息与计算科学", city="杭州", province="浙江",
        estimated_rank_top=5700, estimated_rank_bottom=7400,
        reference_score=628, admission_probability=0.35, confidence="yellow",
        reason="冷门专业组，近两年断档一次；建议前 3 志愿冲一冲。",
        subject_match=True,
    ),
    dict(
        id="scut-se-44-2025", tier="match", display_order=3,
        school_name="华南理工大学", school_level="985",
        major_name="软件工程", city="广州", province="广东",
        estimated_rank_top=7700, estimated_rank_bottom=8700,
        reference_score=620, admission_probability=0.72, confidence="green",
        reason="位次与近三年录取中位数完全吻合，稳档首选；专业实力强。",
        subject_match=True,
    ),
    dict(
        id="whu-ei-44-2025", tier="match", display_order=4,
        school_name="武汉大学", school_level="985",
        major_name="电子信息类", city="武汉", province="湖北",
        estimated_rank_top=7400, estimated_rank_bottom=8500,
        reference_score=622, admission_probability=0.68, confidence="green",
        reason="招生计划本年扩招 8%，稳档概率提升。",
        subject_match=True,
    ),
    dict(
        id="swjtu-tp-44-2025", tier="safety", display_order=5,
        school_name="西南交通大学", school_level="211",
        major_name="交通运输工程", city="成都", province="四川",
        estimated_rank_top=11200, estimated_rank_bottom=16200,
        reference_score=605, admission_probability=0.94, confidence="green",
        reason="典型考生位次高于录取线 3000+，兜底稳妥；行业特色院校，就业强。",
        subject_match=True,
    ),
    dict(
        id="fzu-cs-44-2025", tier="safety", display_order=6,
        school_name="福州大学", school_level="211",
        major_name="计算机类", city="福州", province="福建",
        estimated_rank_top=13200, estimated_rank_bottom=20200,
        reference_score=595, admission_probability=0.97, confidence="green",
        reason="最后兜底，几乎无风险；建议放在志愿末位。",
        subject_match=True,
    ),
]


async def seed() -> None:
    async with SessionLocal() as session:
        # ---- 清空 ----
        print("🧹 清空旧数据 ...")
        await session.execute(delete(AdmissionRecord))
        await session.execute(delete(RankLookup))
        await session.execute(delete(Province))
        await session.commit()

        # ---- 省份 ----
        print(f"📍 插入 {len(PROVINCES)} 条省份元数据 ...")
        session.add_all(
            [
                Province(
                    code=p.code,
                    name=p.name,
                    subject_mode=p.subject_mode,
                    admission_mode=p.admission_mode,
                    batch_count=p.batch_count,
                    hot=bool(p.hot),
                )
                for p in PROVINCES
            ]
        )

        # ---- 一分一段 ----
        rank_rows: list[RankLookup] = []
        for (prov, subj), table in _RANK_TABLE.items():
            for score, cumulative in table:
                rank_rows.append(
                    RankLookup(
                        province_code=prov,
                        year=2025,
                        primary_subject=subj,
                        score=score,
                        cumulative_rank=cumulative,
                    )
                )
        print(f"📊 插入 {len(rank_rows)} 条一分一段记录 ...")
        session.add_all(rank_rows)

        # ---- 冲稳保样本 ----
        print(f"🎯 插入 {len(ADMISSION_SEED)} 条录取记录（广东 2025）...")
        session.add_all(
            [
                AdmissionRecord(target_province_code="44", year=2025, **row)
                for row in ADMISSION_SEED
            ]
        )

        await session.commit()
        print("✅ 种子数据灌入完成")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
