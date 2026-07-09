/**
 * 统一 HTTP 客户端：
 * - 自动带 Authorization: Bearer <token>
 * - 401 自动清 token 并抛错
 * - 返回后端约定的 { code, message, data }，data 就是 payload
 */
import { API_BASE } from './env'
import { useAuthStore } from '@/stores/auth'

export class ApiError extends Error {
  status: number
  code: number
  detail?: unknown
  constructor(msg: string, status: number, code = -1, detail?: unknown) {
    super(msg)
    this.status = status
    this.code = code
    this.detail = detail
  }
}

interface ApiEnvelope<T> {
  code: number
  message: string
  data: T
}

export async function apiFetch<T = unknown>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const auth = useAuthStore()
  const headers = new Headers(init.headers || {})
  if (!headers.has('Content-Type') && init.body) {
    headers.set('Content-Type', 'application/json')
  }
  if (auth.token) {
    headers.set('Authorization', `Bearer ${auth.token}`)
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers })

  if (res.status === 401) {
    auth.clear()
    throw new ApiError('登录已过期，请重新登录', 401, -1)
  }

  let payload: unknown
  try {
    payload = await res.json()
  } catch {
    throw new ApiError(`请求失败: ${res.status}`, res.status)
  }

  if (!res.ok) {
    const detail = (payload as { detail?: string }).detail
    throw new ApiError(
      typeof detail === 'string' ? detail : `请求失败: ${res.status}`,
      res.status,
      -1,
      payload,
    )
  }

  const envelope = payload as ApiEnvelope<T>
  if (envelope.code !== 0) {
    throw new ApiError(envelope.message || '业务失败', res.status, envelope.code, payload)
  }
  return envelope.data
}
