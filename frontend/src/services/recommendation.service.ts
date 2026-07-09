import type { FormState, RecommendationItem } from '@/types'
import mockData from '@/data/recommendations.mock.json'
import { API_BASE, DATA_SOURCE } from './env'

/**
 * 志愿推荐服务
 * - Mock：读 data/recommendations.mock.json（模拟 900ms 延迟）
 * - API： POST {API_BASE}/recommendations，body = 表单快照
 */
export interface RecommendRequest {
  province: string
  provinceCode: string
  score: number
  rank: number
  primarySubject: string
  secondarySubjects: string[]
  schoolTypes: string[]
  regions: { label: string; type: 'province' | 'city' }[]
  excludedRegions: string[]
  majors: string[]
  excludedMajors: string[]
  weights: { prestige: number; location: number; career: number }
}

export function toRequest(form: FormState): RecommendRequest {
  // weights：前端 TriangleWeightPicker 用 0-10 尺度（sum≈10），后端要 [0,1]
  const w = form.weights
  const sum = (w.prestige + w.location + w.career) || 1
  return {
    province: form.province,
    provinceCode: form.provinceCode,
    score: form.score || 0,
    rank: form.rank || 0,
    primarySubject: form.primarySubject,
    secondarySubjects: form.secondarySubjects,
    schoolTypes: form.schoolTypes,
    regions: form.regions,
    excludedRegions: form.excludedRegions,
    majors: form.majors,
    excludedMajors: form.excludedMajors ?? [],
    weights: {
      prestige: +(w.prestige / sum).toFixed(4),
      location: +(w.location / sum).toFixed(4),
      career: +(w.career / sum).toFixed(4),
    },
  }
}

/**
 * 前端锚点缺该省时（如北京不在 anchors.json 里），form.rank 会是 0，
 * 后端 rank>=1 校验直接 422。兜底：调 /rank/lookup 现算一次。
 */
async function ensureRank(form: FormState): Promise<number> {
  if (form.rank && form.rank > 0) return form.rank
  const res = await fetch(`${API_BASE}/rank/lookup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      provinceCode: form.provinceCode,
      primarySubject: form.primarySubject,
      score: form.score || 0,
      year: 2025,
    }),
  })
  if (!res.ok) throw new Error(`位次查询失败：${res.status}`)
  const json = await res.json()
  if (json.code !== 0) throw new Error(`位次查询异常：${json.message}`)
  return json.data.rank as number
}

export async function fetchRecommendations(form: FormState): Promise<RecommendationItem[]> {
  if (DATA_SOURCE === 'api') {
    const rank = await ensureRank(form)
    const payload = { ...toRequest(form), rank }
    const res = await fetch(`${API_BASE}/recommendations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!res.ok) {
      let detail = ''
      try { detail = JSON.stringify((await res.json()).detail).slice(0, 300) } catch {}
      throw new Error(`推荐接口失败：${res.status} ${detail}`)
    }
    const json = await res.json()
    if (json.code !== 0) throw new Error(`推荐接口异常：${json.message}`)
    return json.data as RecommendationItem[]
  }
  await new Promise((r) => setTimeout(r, 800))
  return mockData.items as RecommendationItem[]
}

export function groupByTier(list: RecommendationItem[]) {
  return {
    reach: list.filter((r) => r.tier === 'reach'),
    match: list.filter((r) => r.tier === 'match'),
    safety: list.filter((r) => r.tier === 'safety'),
    floor: list.filter((r) => r.tier === 'floor'),
  }
}
