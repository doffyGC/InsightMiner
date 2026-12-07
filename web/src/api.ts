export type Lang = 'pt' | 'en'

export type Section = 'time' | 'segments' | 'relations' | 'anomalies' | 'quality'

export type Role = 'manager' | 'analyst' | 'researcher' | 'other'
export type Goal = 'overview' | 'performance' | 'compare' | 'drivers' | 'problems'

/** The check-in answers, plus how the question was read (sent back with every request). */
export interface Profile {
  role: Role
  goal: Goal
  focus: string[]
  question: string
  asked_columns?: string[]
  asked_kinds?: string[]
  read_by?: 'llm' | 'words' | null
}

export interface ChartData {
  kind: 'line' | 'bar' | 'scatter' | 'histogram' | 'heatmap' | 'pareto'
  x: string
  y: string
  rows: Record<string, string | number | null>[]
  x_label: string
  y_label: string
  series: string | null
  marks: Record<string, string | number>
}

export interface Insight {
  id: string
  kind: string
  kind_label: string
  section: Section
  headline: string
  sentence: string
  columns: string[]
  score: number
  relevance: number
  effect: number
  reliability: number
  weight: number
  boost: number
  fit: number
  answers_question: boolean
  facts: Record<string, unknown>
  chart: ChartData | null
  evidence: string
  related: { id: string; headline: string; kind: string }[]
}

export interface KPI {
  name: string
  value: number | null
  aggregation: string
  column: string | null
  unit: string | null
  higher_is_better: boolean | null
  description: string
  series: { period: string; value: number }[]
  period: string | null
}

export interface Column {
  name: string
  role: 'measure' | 'dimension' | 'time' | 'identifier' | 'text' | 'empty'
  aggregation: string | null
  unit: string | null
  higher_is_better: boolean | null
  description: string
  missing: number
  distinct: number
  dtype: string
  example: string | number | null
}

export interface FilterOption {
  column: string
  values: { value: string; rows: number }[]
}

export type Filters = Record<string, string[]>

export interface Dashboard {
  dataset: {
    name: string
    source: 'sample' | 'upload'
    rows: number
    columns: number
    filtered_rows: number
    domain: string
    row_grain: string
    summary: string
    description: string
    semantics_source: string
    load: LoadInfo
  }
  lang: Lang
  profile: Profile
  filters: { active: Filters; options: FilterOption[] }
  kpis: KPI[]
  insights: Insight[]
  columns: Column[]
  notes: string[]
  errors: string[]
  warnings: string[]
}

export interface LoadInfo {
  format: 'csv' | 'excel' | 'parquet' | 'json'
  sheet?: string | null
  sheets?: number
  header_row?: number
  flattened?: boolean
}

export interface Sample {
  key: string
  name: string
  about: string
  icon: string
  rows: number
  columns: number
}

export interface Summary {
  title: string
  paragraphs: string[]
  source: 'llm' | 'template'
  unverified: string[]
  error: string | null
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    let detail = response.statusText
    try {
      detail = (await response.json()).detail ?? detail
    } catch {
      /* not JSON */
    }
    throw new Error(String(detail))
  }
  return response.json() as Promise<T>
}

export const api = {
  samples: (lang: Lang) => request<Sample[]>(`/api/samples?lang=${lang}`),
  openSample: (key: string, lang: Lang) =>
    request<{ id: string }>(`/api/samples/${key}?lang=${lang}`, { method: 'POST' }),
  upload: (file: File, lang: Lang) => {
    const body = new FormData()
    body.append('file', file)
    return request<{ id: string }>(`/api/upload?lang=${lang}`, { method: 'POST', body })
  },
  summary: (id: string, filters: Filters, lang: Lang, llm: boolean, profile: Profile | null) =>
    request<Summary>(`/api/summary/${id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filters, lang, llm, profile }),
    }),
  dashboard: (id: string, filters: Filters, lang: Lang, profile: Profile | null) =>
    request<Dashboard>(`/api/dashboard/${id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filters, lang, profile }),
    }),
  checkin: (id: string, answers: Pick<Profile, 'role' | 'goal' | 'focus' | 'question'>) =>
    request<Profile>(`/api/checkin/${id}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(answers),
    }),
}
