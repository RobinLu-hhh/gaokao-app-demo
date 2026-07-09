export type ProvinceCode = string

export type SubjectMode = 'traditional_arts' | 'traditional_science' | 'new_3plus3' | 'new_3plus1plus2'

export type PrimarySubject = '物理' | '历史' | ''
export type SecondarySubject = '化学' | '生物' | '政治' | '地理'

export interface ProvinceMeta {
  code: string
  name: string
  subjectMode: SubjectMode
  admissionMode: 'professional_parallel' | 'major_group_parallel' | 'school_parallel'
  batchCount: number
  hot?: boolean
}

export type ConfidenceLevel = 'green' | 'yellow' | 'orange' | 'red'

export interface RankLookupResult {
  rank: number
  sameScoreCount?: number
  confidence: ConfidenceLevel
  errorMargin: string
  source: 'exact' | 'interpolated' | 'extrapolated' | 'manual'
}

export type TierKey = 'reach' | 'match' | 'safety' | 'floor'

export interface Weights {
  prestige: number
  location: number
  career: number
}

export interface RegionSelection {
  label: string
  type: 'province' | 'city'
}

export interface RecommendationItem {
  id: string
  rank: number
  schoolName: string
  schoolLevel: '985' | '211' | '双一流' | '公办' | '民办'
  majorName: string
  city: string
  province: string
  tier: TierKey
  estimatedRank: [number, number]
  admissionProbability: number
  referenceScore: number
  confidence: ConfidenceLevel
  reason: string
  subjectMatch: boolean
}

export interface FormState {
  province: string
  provinceCode: string
  score: number | null
  rank: number | null
  rankConfidence: ConfidenceLevel | null
  rankSource: RankLookupResult['source'] | null
  primarySubject: PrimarySubject
  secondarySubjects: SecondarySubject[]
  schoolTypes: string[]
  regions: RegionSelection[]
  excludedRegions: string[]
  majors: string[]
  excludedMajors: string[]
  weights: Weights
  currentStep: number
  lastSavedAt: string | null
}
