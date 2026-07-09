import type { RankLookupResult } from '@/types'
import { findAnchorSync } from '@/services/anchor.service'

const FULL_SCORE = 750
const HIGH_TAIL_EXPONENT = 2.8

/**
 * 4 段分位插值 + 高分幂律尾部 - 根据分数反查位次
 * 详见 PRD 4.2.1 位次估算算法
 *
 * 分布假设：高考分数近似正态分布，特招线上/本科线上/本科线下三个区间的斜率完全不同：
 * 头部（>特招线）rank 随分数升高呈幂律衰减（尾部越靠满分越稀疏）；
 * 中段（本科~特招）近似线性；
 * 尾部（<本科线）线性收敛到全省最后一名。
 *
 * 4 个锚点：满分 750→rank 1、特招线→specialRank、本科线→undergradRank、300 分→total*0.995。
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

  if (score >= FULL_SCORE) {
    return {
      rank: 1,
      sameScoreCount: 1,
      confidence: 'orange',
      errorMargin: '±30%',
      source: 'extrapolated',
    }
  }

  if (score >= specialLine) {
    // 高分尾部：rank = specialRank * ((750-score)/(750-specialLine))^k
    // k=2.8 近似正态分布右尾在批次线以上的衰减速率
    const deltaTop = FULL_SCORE - specialLine
    const deltaNow = FULL_SCORE - score
    const ratio = Math.max(0, deltaNow / deltaTop)
    const estimated = Math.max(1, Math.round(specialRank * Math.pow(ratio, HIGH_TAIL_EXPONENT)))
    return {
      rank: estimated,
      sameScoreCount: Math.max(1, Math.round(estimated * 0.04)),
      confidence: 'orange',
      errorMargin: '±20%',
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

  // 本科线下：线性收敛到全省最末（total * 0.995），300 分作为下锚
  const bottomAnchorScore = 300
  const bottomAnchorRank = Math.round(totalCandidates * 0.995)
  const scoreRange = undergradLine - bottomAnchorScore
  const rankRange = bottomAnchorRank - undergradRank
  const proportion = Math.min(1, Math.max(0, (undergradLine - score) / scoreRange))
  const estimated = Math.min(totalCandidates, Math.round(undergradRank + proportion * rankRange))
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
