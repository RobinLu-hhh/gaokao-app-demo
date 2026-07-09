import { defineStore } from 'pinia'
import type { FormState, PrimarySubject, SecondarySubject, RegionSelection, Weights } from '@/types'
import { estimateRank } from '@/utils/rank'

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
      if (score && this.province && this.primarySubject) {
        const result = estimateRank(score, this.province, this.primarySubject)
        if (result.confidence !== 'red') {
          this.rank = result.rank
          this.rankConfidence = result.confidence
          this.rankSource = result.source
        }
      }
    },
    setPrimarySubject(subject: PrimarySubject) {
      this.primarySubject = subject
      if (this.score && this.province) {
        const result = estimateRank(this.score, this.province, subject)
        if (result.confidence !== 'red') {
          this.rank = result.rank
          this.rankConfidence = result.confidence
          this.rankSource = result.source
        }
      }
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
    setRankManually(rank: number) {
      this.rank = rank
      this.rankSource = 'manual'
      this.rankConfidence = 'orange'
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
  },

  persist: {
    key: 'regret-archive-form',
    storage: localStorage,
  },
})
