import type { TierKey } from '@/types'
import { tierConfig } from '@/config'

/**
 * 冲稳保垫梯度计算 - PRD 4.2.2
 * 输入考生位次 -> 输出各梯度对应的位次区间
 * 所有系数与省份修正读自 config/tier.json，不写死。
 */
export interface TierRange {
  key: TierKey
  label: string
  emotionalLabel: string
  probabilityLabel: string
  rankMin: number
  rankMax: number
  color: string
}

export function calculateTiers(candidateRank: number, province = ''): TierRange[] {
  const adjust = tierConfig.provinceAdjust[province] || {}
  const tighten = adjust.tighten || 0
  const loosen = adjust.loosen || 0
  const base = tierConfig.baseCoefficients

  const outerShift = (key: TierKey) => {
    if (key === 'reach') return tighten - loosen
    if (key === 'floor') return -tighten + loosen
    return 0
  }

  return tierConfig.labels.map((meta) => {
    const range = base[meta.key]
    const shift = outerShift(meta.key)
    return {
      key: meta.key,
      label: meta.label,
      emotionalLabel: meta.emotionalLabel,
      probabilityLabel: meta.probabilityLabel,
      rankMin: Math.round(candidateRank * (range.min + shift)),
      rankMax: Math.round(candidateRank * (range.max + shift)),
      color: meta.color,
    }
  })
}

/**
 * 后悔风险指数 - PRD 3.2.4
 * 基于三维权重的分布计算风险等级，阈值读自 config/tier.json。
 */
export function calculateRegretRisk(weights: { prestige: number; location: number; career: number }): {
  level: 'low' | 'medium' | 'high'
  label: string
  reachableCount: number
} {
  const values = [weights.prestige, weights.location, weights.career].map((w) => (w / 10) * 100)
  const max = Math.max(...values)
  const spread = max - Math.min(...values)
  const { highThreshold, mediumThreshold } = tierConfig.regretRisk

  if (max > highThreshold.max || spread > highThreshold.spread) {
    return { level: 'high', label: '🔴 高风险 · 极端偏好', reachableCount: 18 }
  }
  if (max > mediumThreshold.max || spread > mediumThreshold.spread) {
    return { level: 'medium', label: '🟡 中等 · 某维度突出', reachableCount: 87 }
  }
  return { level: 'low', label: '🟢 低风险 · 选择面广', reachableCount: 156 }
}
