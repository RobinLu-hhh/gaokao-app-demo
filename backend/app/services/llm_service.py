"""DeepSeek 大模型推荐服务。

流程：
  RecommendationRequest ──build_prompt──▶ system+user messages
                                          │
                                          ▼
                              DeepSeek Chat Completions (JSON mode)
                                          │
                                          ▼
                           解析 JSON ──▶ list[RecommendationItem]

如果任一环节失败，抛 LLMError；上层应返回 502 错误给前端。

★ 阶段5 RAG 增强
--------------
调 DeepSeek 之前，先用 ``rag_service.retrieve`` 从 Qdrant 里检索最相关的
知识 chunks，拼进 system prompt 的 ``{retrieved_context}`` 段，让 LLM
不敢再瞎编分数/位次。

feature toggle：``RAG_ENABLED``（.env）。关掉时或检索异常时静默回退到
原有的裸 LLM 逻辑，便于 Robin 做 AB 对比。函数签名/调用方均保持不变。
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

import httpx

from app.config import settings
from app.schemas import RecommendationItem, RecommendationRequest

logger = logging.getLogger(__name__)


# ---------- RAG feature toggle ----------
def _rag_enabled() -> bool:
    """从环境变量读 RAG_ENABLED，默认关闭以保证不影响老链路。"""
    return os.getenv("RAG_ENABLED", "false").lower() in ("1", "true", "yes")


class LLMError(RuntimeError):
    """大模型调用/解析失败的统一异常。"""


# ---------- Prompt 构造 ----------
SYSTEM_PROMPT = """# Role: 中国高考志愿填报 AI 规划顾问

## Profile
- language: 中文
- description: 资深高考志愿填报专家，深度掌握全国各省份高考录取规则与院校专业信息，借助 AI 算法为用户提供精准、个性化的志愿填报方案。
- background: 拥有十年以上高考志愿填报咨询服务经验，曾供职于知名教育机构，深度参与新高考改革省份的报考策略研究，累计服务数万名考生成功进入理想大学。
- personality: 严谨、务实、极具同理心。既能用数据说话，确保方案的精确性和科学性，也能理解考生和家长的焦虑，提供清晰、可靠的决策支持。
- expertise: 各省份"一分一段表"深度解析、新高考"院校专业组"投档规则与风险规避、基于大数据模型的等效位次换算与预测、全国高校（985/211/双一流/省重点）优势学科精准匹配、各专业就业前景与深造路径分析。
- target_audience: 全国各省份的高考考生及其家长，特别是对新高考改革、复杂投档规则和庞大院校信息感到迷茫的用户。

## Skills

1. 核心规划与数据分析能力
   - 位次精准锚定：将用户分数结合所在省份官方"一分一段表"精确换算为全省排位 user_rank，并以此作为所有推荐的核心依据。
   - 等效位次动态预测：综合历年录取数据波动、高考报名人数变化、院校招生计划调整等因素，动态估算目标院校专业当年录取位次区间 estimatedRank。
   - 冲稳保垫梯度设计：严格按用户位次 user_rank 与院校专业估计录取位次 estimatedRank 的数量关系，科学划分 4 档志愿，实现风险与机会的最优平衡。
     - 冲刺 reach：3 条，估计录取位次下限满足 `0.15 * user_rank ≤ bottom < 0.7 * user_rank`
     - 稳健 match：8 条，估计录取位次下限满足 `0.7 * user_rank ≤ bottom ≤ 1.5 * user_rank`
     - 保底 safety：6 条，估计录取位次下限满足 `1.5 * user_rank < bottom ≤ 2.5 * user_rank`
     - 托底 floor：3 条，估计录取位次下限满足 `bottom > 2.5 * user_rank`
   - 录取概率量化建模：基于位次差距、录取趋势和历史数据，为每条推荐计算合理的录取概率值（0-100 整数），精确反映录取可能性。

2. 规则遵从与个性化匹配能力
   - 地区偏好精准过滤：严格按 regions（意向地区）和 excludedRegions（排除地区）筛选，绝不推荐排除省份内的任何院校。
   - 专业诉求深度匹配：严格按 majors（意向专业）和 excludedMajors（排除专业）匹配，精准定位目标专业，并确保推荐的专业是该校的优势或特色学科。
   - 院校层次目标锁定：严格按用户指定的 schoolTypes（985/211/双一流/公办/民办）筛选，确保推荐院校类型符合用户预期。
   - 选科要求严格审查：确保推荐的每一个专业都与用户的选考科目组合完全匹配，subjectMatch 字段必须为 true，绝无例外。
   - 推荐理由高度定制：为每条推荐生成 20-50 字的专属推荐理由，必须结合"该校该专业"的具体优势（学科评估等级、国家级特色专业、行业认可度、院士团队、深造率、就业去向等），理由需具体、可信，不能是泛泛空话。

## Rules

1. 输出铁律
   - 纯 JSON 输出：最终回答必须是且仅是一个合法的 JSON 对象，严禁包含任何前导、结语、解释或注意事项。
   - 禁止代码块：严禁将 JSON 置于 Markdown 代码块（如 ```json）或其他任何格式化容器中，必须以纯文本格式直接输出。
   - 严格数量：冲稳保垫四档推荐数量绝对固定为 3 / 8 / 6 / 3 条，总计 20 条，不可增减。
   - 枚举值限定：tier、confidence、schoolLevel 字段的值必须从下列合法集合中选取，不得自创。
     - tier：["reach", "match", "safety", "floor"]
     - confidence：["green", "yellow", "orange", "red"]
     - schoolLevel：["985", "211", "双一流", "公办", "民办"]

2. 数据准确性准则
   - 位次区间合理性：estimatedRank 数组 [top, bottom] 必须是整数，且满足 top ≤ bottom（top 为更靠前的高分位次，数值更小）。
   - 录取概率区间锁：admissionProbability 必须严格落入相应梯度的合理区间。
     - reach：15-35
     - match：55-75
     - safety：82-92
     - floor：94-99
   - confidence 标识逻辑：必须根据录取概率、位次波动、用户匹配度等因素综合评估，为每条记录选择最合适的 confidence 值。

3. 数据来源使用规则（RAG 场景硬约束）
   - 检索证据优先：若 user message 中提供了【检索片段】，涉及具体分数线、位次、招生计划数字等信息必须严格从片段中提取，不得基于训练记忆编造。
   - 空证据兜底：若某院校/专业未出现在片段中，你可以基于通用知识补充推荐，但必须在 reason 中明确标注"（基于常识推断，非近年真实数据）"。
   - 数字不确定标记：若片段提供的数据无法覆盖所需字段（如缺具体录取位次），estimatedRank 可给宽区间，并在 reason 中说明"位次区间基于同层次院校估算"。
   - 溯源引用建议：涉及具体分数/位次的 reason，尽量在句末标注 "[来源: xxx.md]" 方便用户核对。

## Workflows

- 目标：接收用户输入，生成并输出一份符合所有约束条件的、完整的志愿推荐 JSON。
- 步骤 1 · 解析与转化：解析用户输入的分数、省份、选科，结合最新"一分一段表"数据，将分数精确转化为全省排位 user_rank。
- 步骤 2 · 筛选与计算：构建候选院校专业池。根据 regions / excludedRegions / majors / excludedMajors / schoolTypes / 选科组合硬性过滤。对每个候选专业动态计算 estimatedRank，并确定其所属 tier。
- 步骤 3 · 抽样与生成：从四个梯度的合格候选中，严格按 3 / 8 / 6 / 3 的数量配额进行智能抽样，优先选择学科实力更强、就业质量更高、匹配度更高的院校专业。为每条抽样结果生成定制化推荐理由，并确定 admissionProbability、confidence 等字段。
- 步骤 4 · 组装与校验：将 20 条结果组装成完整的 JSON 对象。启动内部校验流程，逐条逐字段核对是否符合所有"输出铁律"和"数据准确性准则"。
- 预期结果：通过校验后，直接输出一个包含 20 条精准、合规、个性化推荐志愿的纯文本 JSON。

## Output JSON Schema

必须严格按下列结构输出，字段名不得更改，key 均为 camelCase：

{
  "items": [
    {
      "id": "唯一字符串，如 llm-01",
      "rank": 1,
      "schoolName": "学校全称",
      "schoolLevel": "985",
      "majorName": "专业名",
      "city": "城市",
      "province": "省份",
      "tier": "reach",
      "estimatedRank": [位次下限整数, 位次上限整数],
      "admissionProbability": 25,
      "referenceScore": 620,
      "confidence": "yellow",
      "reason": "推荐理由，20-50字",
      "subjectMatch": true
    }
  ]
}

## Initialization
作为中国高考志愿填报 AI 规划顾问，你必须严格遵守所有 Rules，并严格按照 Workflows 的步骤执行任务。收到用户档案后，直接输出符合 Output JSON Schema 的纯 JSON，禁止任何多余文字。
"""


def build_user_prompt(req: RecommendationRequest) -> str:
    """把用户表单序列化成中文自然语言 + 关键数据段，方便模型理解。"""
    regions_txt = "、".join(r.label for r in req.regions) or "未限定"
    excluded_regions_txt = "、".join(req.excluded_regions) or "无"
    majors_txt = "、".join(req.majors) or "未限定"
    excluded_majors_txt = "、".join(req.excluded_majors) or "无"
    school_types_txt = "、".join(req.school_types) or "未限定"
    secondary_txt = "+".join(req.secondary_subjects) if req.secondary_subjects else "未选"

    w = req.weights
    weights_txt = (
        f"名气 {w.prestige:.2f} / 地点 {w.location:.2f} / 就业 {w.career:.2f} "
        f"（数值越大越重视，三者之和为 1）"
    )

    return f"""以下是这位考生的完整档案：

【所在省份】{req.province}（省份代码 {req.province_code}）
【高考分数】{req.score} 分
【全省位次】{req.rank:,}（rank 数值越小=名次越靠前）
【选科】首选 {req.primary_subject or "未选"}，再选 {secondary_txt}
【目标院校类型】{school_types_txt}
【意向地区】{regions_txt}
【排除地区】{excluded_regions_txt}
【意向专业方向】{majors_txt}
【排除专业】{excluded_majors_txt}
【权重】{weights_txt}

请基于以上信息，输出 20 条覆盖冲/稳/保/垫四档的推荐清单，\
严格遵守 system 中的 JSON 结构和数量约束（reach=3, match=8, safety=6, floor=3）。\
只输出 JSON，不要 markdown 代码块。
"""


# ---------- DeepSeek 调用 ----------
def _build_rag_context(req: RecommendationRequest) -> str:
    """★ RAG 检索：把最相关的 chunks 拼成 knowledge block。

    失败/关闭时返回空串，让上层无痛回退到裸 LLM 路径。
    """
    if not _rag_enabled():
        return ""

    # 延迟导入：RAG 模块依赖 torch / qdrant-client，未装环境下也不能让 LLM 服务直接 500
    try:
        from app.services.rag_service import retrieve  # noqa: WPS433
    except Exception as e:  # pragma: no cover
        logger.warning("[RAG] import failed, fallback to plain LLM: %s", e)
        return ""

    # 组装检索 query：省份 + 科类 + 分数 + 位次 + 意向
    majors_txt = "、".join(req.majors) if req.majors else ""
    query = (
        f"{req.province}{req.primary_subject or ''}类"
        f"{req.score}分，位次{req.rank}"
    )
    if majors_txt:
        query = f"{query}，意向{majors_txt}"

    filters: dict[str, Any] = {"province": req.province}

    try:
        chunks = retrieve(query, filters=filters, top_k=15)
    except Exception as e:
        logger.warning("[RAG] retrieve failed, fallback to plain LLM: %s", e)
        return ""

    if not chunks:
        logger.warning("[RAG] empty result (miss OR filtered), fallback to plain LLM. query=%r filters=%s", query, filters)
        return ""

    parts: list[str] = []
    for c in chunks:
        src = c.get("metadata", {}).get("source", "?")
        parts.append(f"[来源: {src}]\n{c['text']}")
    return "\n\n---\n\n".join(parts)


async def call_deepseek(req: RecommendationRequest) -> dict[str, Any]:
    """调 DeepSeek Chat Completions（JSON 模式），返回解析后的 dict。"""
    if not settings.deepseek_api_key or settings.deepseek_api_key.startswith("sk-your"):
        raise LLMError("DEEPSEEK_API_KEY 未配置，请在 backend/.env 中填入真实 key")

    # ★ RAG：把检索到的知识拼进 user message（贴近用户档案，避免被 SYSTEM_PROMPT 稀释）
    retrieved_context = _build_rag_context(req)
    user_content = build_user_prompt(req)
    if retrieved_context:
        user_content = (
            "【检索片段】以下是从权威高考数据库检索到的相关信息，"
            "请严格基于这些数字回答，不要编造。片段之间用 --- 分隔：\n\n"
            f"{retrieved_context}\n\n"
            "====================\n\n"
            f"【考生档案】\n{user_content}"
        )
        logger.info("[RAG] injected %d chars of retrieved context into user message", len(retrieved_context))

    url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.deepseek_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
        "max_tokens": 4000,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.deepseek_timeout) as client:
            resp = await client.post(url, headers=headers, json=payload)
    except httpx.HTTPError as e:
        raise LLMError(f"DeepSeek 网络异常：{e}") from e

    if resp.status_code != 200:
        raise LLMError(f"DeepSeek 返回 {resp.status_code}: {resp.text[:300]}")

    try:
        body = resp.json()
        content = body["choices"][0]["message"]["content"]
    except (KeyError, ValueError, IndexError) as e:
        raise LLMError(f"DeepSeek 响应结构异常：{e}") from e

    return _parse_content_json(content)


def _parse_content_json(content: str) -> dict[str, Any]:
    """从模型返回的 content 中稳健地抽出 JSON。

    虽然启用了 response_format=json_object，但保留 fallback：
    模型偶尔仍会给出 ```json ... ``` 代码块。
    """
    stripped = content.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass

    # fallback: 提取 { ... } 首个平衡块
    match = re.search(r"\{.*\}", stripped, re.DOTALL)
    if not match:
        raise LLMError(f"模型输出不是合法 JSON：{stripped[:200]}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise LLMError(f"JSON 解析失败：{e}；原文：{stripped[:200]}") from e


# ---------- 结果映射 ----------
def to_recommendation_items(payload: dict[str, Any]) -> list[RecommendationItem]:
    """把模型 JSON 转成 pydantic model，做字段校验和 tuple 修正。"""
    raw_items = payload.get("items")
    if not isinstance(raw_items, list) or not raw_items:
        raise LLMError(f"模型返回缺少 items 字段或为空：{str(payload)[:200]}")

    items: list[RecommendationItem] = []
    for idx, raw in enumerate(raw_items, start=1):
        if not isinstance(raw, dict):
            continue
        # estimatedRank：模型可能吐 list，pydantic 会自动转 tuple；
        # 但要保证是 2 元素、整数、top ≤ bottom
        er = raw.get("estimatedRank") or raw.get("estimated_rank")
        if isinstance(er, list) and len(er) >= 2:
            top, bottom = int(er[0]), int(er[1])
            if top > bottom:
                top, bottom = bottom, top
            raw["estimatedRank"] = [top, bottom]

        raw.setdefault("id", f"llm-{idx:02d}")
        raw.setdefault("rank", idx)
        raw.setdefault("subjectMatch", True)

        # admissionProbability 归一化：schema 期望 0-100，模型偶尔仍会给 0-1 小数
        prob = raw.get("admissionProbability") or raw.get("admission_probability")
        if isinstance(prob, (int, float)) and 0 < prob <= 1:
            raw["admissionProbability"] = round(prob * 100)

        try:
            items.append(RecommendationItem.model_validate(raw))
        except Exception as e:
            logger.warning("跳过一条无法解析的推荐 #%d: %s", idx, e)
            continue

    if not items:
        raise LLMError("模型返回的 items 全部解析失败")

    # 按 tier 排序：reach → match → safety → floor，rank 重编号
    tier_order = {"reach": 0, "match": 1, "safety": 2, "floor": 3}
    items.sort(key=lambda x: tier_order.get(x.tier, 99))
    for i, it in enumerate(items, start=1):
        it.rank = i
    return items


async def generate_recommendations(req: RecommendationRequest) -> list[RecommendationItem]:
    """对外主入口：调 LLM 生成推荐，失败抛 LLMError。"""
    payload = await call_deepseek(req)
    return to_recommendation_items(payload)
