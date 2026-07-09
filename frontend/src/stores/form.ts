import { defineStore } from 'pinia'
import type {
  ConfidenceLevel,
  FormState,
  PrimarySubject,
  RankLookupResult,
  RegionSelection,
  SecondarySubject,
  Weights,
} from '@/types'
import {
  formStateToPayload,
  getProfile,
  isEmptyProfile,
  putProfile,
} from '@/services/profile.service'

const initialState = (): FormState => ({
  province: '',
  provinceCode: '',
  score: null,
  rank: null,
  rankConfidence: null,
  rankSource: null,
  primarySubject: '',
  secondarySubjects: [],
  schoolTypes: [],
  regions: [],
  excludedRegions: [],
  majors: [],
  excludedMajors: [],
  weights: { prestige: 3.3, location: 3.3, career: 3.4 },
  currentStep: 0,
  lastSavedAt: null,
})

export const useFormStore = defineStore('form', {
  state: initialState,

  getters: {
    scoreValid: (s): boolean => !!s.score && s.score >= 100 && s.score <= 750,
    subjectsValid: (s): boolean => !!s.primarySubject && s.secondarySubjects.length === 2,
    progressPercent: (s): number => Math.round((s.currentStep / 7) * 100),
    provinceValid: (s): boolean => !!s.province,
  },

  actions: {
    setProvince(name: string, code = '') {
      this.province = name
      this.provinceCode = code
    },
    setScore(score: number | null) {
      this.score = score
    },
    setPrimarySubject(subject: PrimarySubject) {
      this.primarySubject = subject
    },
    toggleSecondary(subject: SecondarySubject) {
      const idx = this.secondarySubjects.indexOf(subject)
      if (idx >= 0) {
        this.secondarySubjects.splice(idx, 1)
      } else if (this.secondarySubjects.length < 2) {
        this.secondarySubjects.push(subject)
      }
    },
    setSchoolTypes(types: string[]) {
      this.schoolTypes = types
    },
    setRegions(regions: RegionSelection[]) {
      this.regions = regions
    },
    setMajors(majors: string[]) {
      this.majors = majors
    },
    setWeights(weights: Weights) {
      this.weights = weights
    },
    setRankManually(rank: number | null) {
      this.rank = rank
      this.rankSource = rank ? 'manual' : null
      this.rankConfidence = null
    },
    setStep(step: number) {
      this.currentStep = step
    },
    saveDraft() {
      this.lastSavedAt = new Date().toISOString()
    },
    reset() {
      Object.assign(this, initialState())
    },

    /** 登录后从后端拉档案覆盖当前状态；空档案不覆盖，保留本地已填内容。 */
    async hydrateFromServer(): Promise<boolean> {
      try {
        const payload = await getProfile()
        if (isEmptyProfile(payload)) return false
        this.province = payload.province
        this.provinceCode = payload.provinceCode
        this.score = payload.score
        this.rank = payload.rank
        this.rankConfidence = (payload.rankConfidence || null) as ConfidenceLevel | null
        this.rankSource = (payload.rankSource || null) as RankLookupResult['source'] | null
        this.primarySubject = (payload.primarySubject || '') as PrimarySubject
        this.secondarySubjects = [...payload.secondarySubjects] as SecondarySubject[]
        this.schoolTypes = [...payload.schoolTypes]
        this.regions = payload.regions.map((r) => ({ ...r }))
        this.excludedRegions = [...payload.excludedRegions]
        this.majors = [...payload.majors]
        this.excludedMajors = [...payload.excludedMajors]
        if (payload.weights && Object.keys(payload.weights).length > 0) {
          this.weights = {
            prestige: payload.weights.prestige ?? 3.3,
            location: payload.weights.location ?? 3.3,
            career: payload.weights.career ?? 3.4,
          }
        }
        return true
      } catch {
        return false
      }
    },

    /** 把当前 formState 推到后端。忽略网络错误，不阻塞用户流程。 */
    async syncToServer(): Promise<void> {
      try {
        await putProfile(formStateToPayload(this.$state))
        this.lastSavedAt = new Date().toISOString()
      } catch {
        /* 静默失败：本地 persist 依然保留数据 */
      }
    },
  },

  persist: {
    key: 'regret-archive-form',
    storage: localStorage,
  },
})
