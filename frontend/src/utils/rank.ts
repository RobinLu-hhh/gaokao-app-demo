import type { RankLookupResult } from '@/types'
import { findAnchorSync } from '@/services/anchor.service'

/**
 * 双锚点线性插值 - 根据分数反查位次
 * 详见 PRD 4.2.1 位次估算算法
 * 锚点数据从 anchor.service 读，未来切远程 API 只改 service 内部。
 */
export function estimateRank(score: number, province: string, primarySubject: string): RankLookupResult {
  const anchor = findAnchorSync(province, primarySubject)

  if (!anchor) {
    return {
      rank: 0,
      confidence: 'red',
      errorMargin: '无数据',
      source: 'manual',
    }
  }

  const { specialLine, specialRank, undergradLine, undergradRank, totalCandidates } = anchor

  if (score >= specialLine) {
    const factor = 0.85
    const estimated = Math.max(1, Math.round(specialRank * (specialLine / score) * factor))
    return {
      rank: estimated,
      sameScoreCount: Math.round(estimated * 0.04),
      confidence: 'orange',
      errorMargin: '±15%',
      source: 'extrapolated',
    }
  }

  if (score >= undergradLine) {
    const scoreRange = specialLine - undergradLine
    const rankRange = undergradRank - specialRank
    const proportion = (specialLine - score) / scoreRange
    const estimated = Math.round(specialRank + proportion * rankRange)
    const margin = Math.round(8 * (1 + proportion * 0.1))
    return {
      rank: estimated,
      sameScoreCount: Math.round(estimated * 0.05),
      confidence: 'yellow',
      errorMargin: `±${margin}%`,
      source: 'interpolated',
    }
  }

  const factor = 1.3
  const perScorePeople = (undergradRank - specialRank) / (specialLine - undergradLine)
  const estimated = Math.min(totalCandidates, Math.round(undergradRank + (undergradLine - score) * perScorePeople * factor))
  return {
    rank: estimated,
    sameScoreCount: Math.round(estimated * 0.06),
    confidence: 'orange',
    errorMargin: '±20%',
    source: 'extrapolated',
  }
}

/**
 * 分数-位次交叉校验 - PRD 3.1.3
 * 判断用户手输位次与预估位次是否偏离过大
 */
export function validateRankVsScore(userRank: number, estimatedRank: number): {
  valid: boolean
  deviation: number
  message?: string
} {
  if (!estimatedRank) return { valid: true, deviation: 0 }
  const deviation = Math.abs(userRank - estimatedRank) / estimatedRank
  if (deviation > 0.3) {
    return {
      valid: false,
      deviation,
      message: `你输入的排名（第 ${userRank.toLocaleString()} 名）与分数预估的排名（约第 ${estimatedRank.toLocaleString()} 名）差距较大，请核对。`,
    }
  }
  return { valid: true, deviation }
}
