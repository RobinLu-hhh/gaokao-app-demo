import type { PrimarySubject } from '@/types'
import anchorsData from '@/data/anchors.json'
import { API_BASE, DATA_SOURCE } from './env'

/**
 * 一分一段锚点数据服务
 * - Mock：读 data/anchors.json
 * - API： GET {API_BASE}/anchors?year=YYYY
 */
export interface Anchor {
  province: string
  scienceOrPrimary: 'physics' | 'history' | 'science' | 'arts'
  specialLine: number
  specialRank: number
  undergradLine: number
  undergradRank: number
  totalCandidates: number
}

const PRIMARY_MAP: Record<string, Anchor['scienceOrPrimary']> = {
  物理: 'physics',
  历史: 'history',
  理科: 'science',
  文科: 'arts',
}

let cache: Anchor[] | null = null

async function loadAnchors(): Promise<Anchor[]> {
  if (cache) return cache
  if (DATA_SOURCE === 'api') {
    const res = await fetch(`${API_BASE}/anchors?year=${anchorsData.year}`)
    const json = await res.json()
    cache = json.anchors as Anchor[]
  } else {
    cache = anchorsData.anchors as Anchor[]
  }
  return cache
}

/** 同步查询（Mock 立即返回；API 模式需先 warmupAnchors） */
export function findAnchorSync(province: string, primary: PrimarySubject | string): Anchor | undefined {
  if (!cache) cache = anchorsData.anchors as Anchor[]
  const target = PRIMARY_MAP[primary]
  if (!target) return undefined
  return cache.find((a) => a.province === province && a.scienceOrPrimary === target)
}

/** 应用启动时可预加载（API 模式建议在 main.ts 里 await） */
export async function warmupAnchors(): Promise<void> {
  await loadAnchors()
}

export async function findAnchor(province: string, primary: PrimarySubject | string): Promise<Anchor | undefined> {
  const list = await loadAnchors()
  const target = PRIMARY_MAP[primary]
  if (!target) return undefined
  return list.find((a) => a.province === province && a.scienceOrPrimary === target)
}
