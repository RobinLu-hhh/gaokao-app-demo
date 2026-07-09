/**
 * 数据源开关：MVP 阶段 = 'mock'（读本地 JSON），后端就绪后切 'api'。
 * 也可通过环境变量 VITE_DATA_SOURCE 覆盖：VITE_DATA_SOURCE=api npm run dev
 */
export type DataSource = 'mock' | 'api'

export const DATA_SOURCE: DataSource =
  (import.meta.env.VITE_DATA_SOURCE as DataSource) || 'mock'

export const API_BASE = import.meta.env.VITE_API_BASE || '/api/v1'
