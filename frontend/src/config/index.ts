/**
 * config/*.json 的统一出口
 * 视图 / 组件 / algo 层通过这里读静态配置，未来若切成远程配置只改此文件。
 */
import provincesRaw from '@/config/provinces.json'
import subjectsRaw from '@/config/subjects.json'
import tierRaw from '@/config/tier.json'
import optionsRaw from '@/config/options.json'
import copyRaw from '@/config/copy.json'
import type { ProvinceMeta, PrimarySubject, SecondarySubject, SubjectMode, TierKey, Weights } from '@/types'

// ========== Provinces ==========
export const provinces = provincesRaw.provinces as ProvinceMeta[]
export const provinceCityMap = provincesRaw.provinceCityMap as Record<string, string[]>
export const hotCities = provincesRaw.hotCities as string[]
export const regionGroups = provincesRaw.regionGroups as Array<{ key: string; title: string; names: string[] }>

export function getProvinceByName(name: string): ProvinceMeta | undefined {
  return provinces.find((p) => p.name === name)
}

// ========== Subjects ==========
export interface CombinationEntry {
  primary: PrimarySubject
  secondary: [SecondarySubject, SecondarySubject]
  coverage: number
  desc: string
}
export const combinations312 = subjectsRaw.combinations312 as CombinationEntry[]

export function findCombination(primary: PrimarySubject, secondary: SecondarySubject[]): CombinationEntry | null {
  if (!primary || secondary.length !== 2) return null
  const sorted = [...secondary].sort()
  return (
    combinations312.find(
      (c) => c.primary === primary && [...c.secondary].sort().join() === sorted.join(),
    ) || null
  )
}

export function inferSubjectMode(province: string): SubjectMode {
  const map = subjectsRaw.modeByProvince as Record<string, string[]>
  if (map.new_3plus3?.includes(province)) return 'new_3plus3'
  if (map.new_3plus1plus2?.includes(province)) return 'new_3plus1plus2'
  return 'traditional_science'
}

// ========== Tier config ==========
export const tierConfig = {
  baseCoefficients: tierRaw.baseCoefficients as Record<TierKey, { min: number; max: number }>,
  provinceAdjust: tierRaw.provinceAdjust as Record<string, { tighten?: number; loosen?: number }>,
  labels: tierRaw.labels as Array<{
    key: TierKey
    label: string
    emotionalLabel: string
    probabilityLabel: string
    color: string
  }>,
  regretRisk: tierRaw.regretRisk as {
    highThreshold: { max: number; spread: number }
    mediumThreshold: { max: number; spread: number }
  },
}

// ========== Option lists ==========
export const schoolTypeOptions = optionsRaw.schoolTypes as string[]
export const majorOptions = optionsRaw.majors as string[]
export const weightPresets = optionsRaw.weightPresets as Array<{
  key: string
  label: string
  weights: Weights
}>

// ========== UI Copy ==========
export const copy = copyRaw as {
  splash: {
    brandIcon: string
    brandTitle: string
    brandTag: string
    features: string[]
  }
  triangleWeightQuotes: Record<'default' | 'prestige' | 'location' | 'career', string>
  confidenceMeta: Record<'green' | 'yellow' | 'orange' | 'red', { text: string; color: string; hint: string }>
  tierBadge: Record<TierKey, { text: string; className: string }>
  subjectModeLabel: Record<string, string>
  disclaimer: string
}
