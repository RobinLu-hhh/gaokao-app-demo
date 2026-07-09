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
  score: number
  rank: number
  primarySubject: string
  secondarySubjects: string[]
  schoolTypes: string[]
  regions: { label: string; type: 'province' | 'city' }[]
  majors: string[]
  weights: { prestige: number; location: number; career: number }
}

export function toRequest(form: FormState): RecommendRequest {
  return {
    province: form.province,
    score: form.score || 0,
    rank: form.rank || 0,
    primarySubject: form.primarySubject,
    secondarySubjects: form.secondarySubjects,
    schoolTypes: form.schoolTypes,
    regions: form.regions,
    majors: form.majors,
    weights: form.weights,
  }
}

export async function fetchRecommendations(form: FormState): Promise<RecommendationItem[]> {
  if (DATA_SOURCE === 'api') {
    const res = await fetch(`${API_BASE}/recommendations`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(toRequest(form)),
    })
    if (!res.ok) throw new Error(`推荐接口失败：${res.status}`)
    const json = await res.json()
    return json.items as RecommendationItem[]
  }
  // Mock：模拟网络延迟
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
