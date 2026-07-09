import { defineStore } from 'pinia'
import { apiFetch } from '@/services/http'

export interface UserPublic {
  id: number
  email: string
  nickname: string
}

interface AuthState {
  token: string
  user: UserPublic | null
}

interface AuthResult {
  token: string
  user: UserPublic
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    token: '',
    user: null,
  }),

  getters: {
    isLoggedIn: (s) => !!s.token && !!s.user,
  },

  actions: {
    async sendCode(email: string, purpose: 'login' | 'register' | 'reset_password' = 'login') {
      return apiFetch<{ ttl: number }>('/auth/send-code', {
        method: 'POST',
        body: JSON.stringify({ email, purpose }),
      })
    },

    async register(email: string, code: string, password: string, nickname = '') {
      const res = await apiFetch<AuthResult>('/auth/register', {
        method: 'POST',
        body: JSON.stringify({ email, code, password, nickname }),
      })
      this._setSession(res)
      return res
    },

    async loginWithPassword(email: string, password: string) {
      const res = await apiFetch<AuthResult>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      this._setSession(res)
      return res
    },

    async loginWithCode(email: string, code: string) {
      const res = await apiFetch<AuthResult>('/auth/login-code', {
        method: 'POST',
        body: JSON.stringify({ email, code }),
      })
      this._setSession(res)
      return res
    },

    async fetchMe() {
      const user = await apiFetch<UserPublic>('/auth/me')
      this.user = user
      return user
    },

    _setSession(res: AuthResult) {
      this.token = res.token
      this.user = res.user
    },

    clear() {
      this.token = ''
      this.user = null
    },

    logout() {
      this.clear()
    },
  },

  persist: {
    key: 'gaokao-auth',
    storage: localStorage,
  },
})
