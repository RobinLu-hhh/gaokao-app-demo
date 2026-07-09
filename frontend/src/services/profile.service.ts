/**
 * 用户表单档案：与后端 /profile 同步。
 * - 登录成功后调 pullProfile() 从服务器覆盖到 formStore
 * - 每次提交时调 pushProfile() 把 formStore 序列化后写回
 */
import { apiFetch } from './http'
import type { FormState } from '@/types'

export interface FormProfilePayload {
  province: string
  provinceCode: string
  score: number | null
  rank: number | null
  rankConfidence: string
  rankSource: string
  primarySubject: string
  secondarySubjects: string[]
  schoolTypes: string[]
  regions: { label: string; type: 'province' | 'city' }[]
  excludedRegions: string[]
  majors: string[]
  excludedMajors: string[]
  weights: { prestige?: number; location?: number; career?: number }
}

export async function getProfile(): Promise<FormProfilePayload> {
  return apiFetch<FormProfilePayload>('/profile')
}

export async function putProfile(payload: FormProfilePayload): Promise<void> {
  await apiFetch<null>('/profile', {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export function formStateToPayload(f: FormState): FormProfilePayload {
  return {
    province: f.province,
    provinceCode: f.provinceCode,
    score: f.score,
    rank: f.rank,
    rankConfidence: (f.rankConfidence as string) ?? '',
    rankSource: (f.rankSource as string) ?? '',
    primarySubject: f.primarySubject,
    secondarySubjects: [...f.secondarySubjects],
    schoolTypes: [...f.schoolTypes],
    regions: f.regions.map((r) => ({ ...r })),
    excludedRegions: [...f.excludedRegions],
    majors: [...f.majors],
    excludedMajors: [...(f.excludedMajors ?? [])],
    weights: { ...f.weights },
  }
}

/** 是否是"从未填过"的空档案 */
export function isEmptyProfile(p: FormProfilePayload): boolean {
  return !p.province && !p.score && !p.primarySubject && p.regions.length === 0 && p.majors.length === 0
}
