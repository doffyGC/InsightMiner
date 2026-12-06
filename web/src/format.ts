import type { Lang } from './api'

const locale = (lang: Lang) => (lang === 'pt' ? 'pt-BR' : 'en-US')

/** Numbers as people read them: 2.500 / 537 mil / 3,74 in Portuguese. */
export function formatNumber(value: number | null | undefined, lang: Lang, compact = false): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  const abs = Math.abs(value)
  if (compact && abs >= 10_000) {
    return new Intl.NumberFormat(locale(lang), { notation: 'compact', maximumFractionDigits: 1 }).format(value)
  }
  const digits = abs >= 1000 ? 0 : abs >= 100 ? 1 : 2
  return new Intl.NumberFormat(locale(lang), { maximumFractionDigits: digits }).format(value)
}

export function formatShare(value: number | null | undefined, lang: Lang): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return '—'
  return new Intl.NumberFormat(locale(lang), {
    style: 'percent',
    maximumFractionDigits: Math.abs(value) < 0.1 ? 1 : 0,
  }).format(value)
}

export function formatDate(iso: string, lang: Lang, monthly = false): string {
  const date = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso)
  if (Number.isNaN(date.getTime())) return iso
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat(locale(lang), { day: '2-digit', month: 'short', year: '2-digit' })
      .formatToParts(date)
      .map((p) => [p.type, p.value.replace('.', '')]),
  )
  // "jan/25", "12 jan 25": compact, no "de"
  return monthly ? `${parts.month}/${parts.year}` : `${parts.day} ${parts.month} ${parts.year}`
}

/** A KPI value: shares as percentages, everything else as a number. */
export function formatKpi(value: number | null, aggregation: string, lang: Lang): string {
  return aggregation === 'share' ? formatShare(value, lang) : formatNumber(value, lang, true)
}

export function formatFact(value: unknown, lang: Lang): string {
  if (typeof value === 'number') return formatNumber(value, lang)
  if (Array.isArray(value)) return value.map((v) => formatFact(v, lang)).join(', ')
  if (value === null || value === undefined) return '—'
  return String(value)
}
