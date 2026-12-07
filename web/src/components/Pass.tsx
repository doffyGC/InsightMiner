import { Pencil } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { Column, Dashboard, Lang, Profile, Section } from '../api'
import { formatKpi, formatNumber } from '../format'
import type { Strings } from '../i18n'
import { SECTIONS, SECTION_ICON, sectionColor } from '../sections'
import { Sparkline } from './Chart'
import { Perforation } from './Perforation'

// the pass's scannable block: one bar per column, its pattern set by the column's role
const ROLE_BARS: Record<Column['role'], number[]> = {
  measure: [3, 1, 3],
  dimension: [1, 1, 1, 1, 1],
  time: [5],
  identifier: [1, 2, 1],
  text: [2, 2],
  empty: [],
}

function ScanBlock({ columns, t }: { columns: Column[]; t: Strings }) {
  return (
    <div>
      <p className="label text-muted-foreground">{t.scanLabel}</p>
      <div className="mt-2 flex h-12 items-stretch gap-[3px] overflow-hidden" role="img" aria-label={t.scanLabel}>
        {columns.map((c) => (
          <span key={c.name} className="group relative flex items-stretch gap-[1px]" title={`${c.name} · ${t.roles[c.role]}`}>
            {(ROLE_BARS[c.role].length ? ROLE_BARS[c.role] : [1]).map((w, n) => (
              <span
                key={n}
                className={`${c.role === 'empty' ? 'bg-panel' : 'bg-ink'} transition-colors group-hover:bg-steel`}
                style={{ width: w * 2 }}
              />
            ))}
          </span>
        ))}
      </div>
      <p className="mt-2.5 flex flex-wrap gap-1.5">
        {(['measure', 'dimension', 'time', 'identifier', 'text'] as const)
          .map((role) => [role, columns.filter((c) => c.role === role).length] as const)
          .filter(([, n]) => n > 0)
          .map(([role, n]) => (
            <Badge key={role} variant="secondary" className="tnum rounded-sm px-1.5 font-mono text-[11px] font-normal">
              {n} {t.roles[role]}
            </Badge>
          ))}
      </p>
    </div>
  )
}

/** How the findings split by kind: one segmented bar, each segment named in the legend below it. */
function Distribution({ data, onSection, t }: { data: Dashboard; onSection: (s: Section) => void; t: Strings }) {
  const counts = SECTIONS.map((s) => [s, data.insights.filter((i) => i.section === s).length] as const).filter(([, n]) => n > 0)
  const total = data.insights.length
  if (total === 0) return null
  return (
    <div>
      <div className="flex items-baseline justify-between">
        <p className="label text-muted-foreground">{t.overview}</p>
        <p className="label tnum text-foreground">{t.findingsCount(total)}</p>
      </div>
      <div className="mt-2.5 flex h-3 gap-[2px] overflow-hidden rounded-full">
        {counts.map(([s, n]) => (
          <Tooltip key={s}>
            <TooltipTrigger asChild>
              <button
                type="button"
                onClick={() => onSection(s)}
                className="h-full transition-[filter] first:rounded-l-full last:rounded-r-full hover:brightness-110"
                style={{ width: `${(n / total) * 100}%`, background: sectionColor(s) }}
                aria-label={`${t.sections[s]}: ${n}`}
              />
            </TooltipTrigger>
            <TooltipContent>
              {t.sections[s]} · {t.findingsCount(n)}
            </TooltipContent>
          </Tooltip>
        ))}
      </div>
      <ul className="mt-3 grid grid-cols-2 gap-x-3 gap-y-1.5">
        {counts.map(([s, n]) => {
          const Icon = SECTION_ICON[s]
          return (
            <li key={s}>
              <button
                type="button"
                onClick={() => onSection(s)}
                className="flex w-full items-center gap-2 rounded-sm text-left text-[13px] text-foreground/85 hover:text-foreground"
              >
                <Icon className="size-3.5 shrink-0" style={{ color: sectionColor(s) }} aria-hidden />
                <span className="truncate">{t.sections[s]}</span>
                <span className="tnum ml-auto font-mono text-[12px] text-muted-foreground">{n}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/** Who the board is ordered for, and how the question was understood. */
function ProfileBlock({ profile, onEdit, t }: { profile: Profile; onEdit: () => void; t: Strings }) {
  const empty = profile.goal === 'overview' && !profile.focus.length && !profile.question && profile.role === 'other'
  const asked = [...(profile.asked_columns ?? []), ...(profile.asked_kinds ?? []).map((k) => t.kindNames[k] ?? k)]
  return (
    <div>
      <div className="flex items-center justify-between">
        <p className="label text-muted-foreground">{t.profileTitle}</p>
        <Button variant="ghost" size="sm" className="label -mr-2 h-7 px-2" onClick={onEdit}>
          <Pencil aria-hidden />
          {t.editProfile}
        </Button>
      </div>
      {empty ? (
        <p className="mt-1 text-[13px] text-muted-foreground">{t.noProfile}</p>
      ) : (
        <div className="mt-1.5 flex flex-col gap-2 text-[13.5px]">
          <p>
            {profile.role !== 'other' && <span className="font-medium">{t.roleNames[profile.role]} · </span>}
            {t.goalNames[profile.goal]}
          </p>
          {profile.focus.length > 0 && (
            <p className="flex flex-wrap gap-1">
              {profile.focus.map((c) => (
                <Badge key={c} className="rounded-sm px-1.5 font-mono text-[11px] font-normal">
                  {c}
                </Badge>
              ))}
            </p>
          )}
          {profile.question && (
            <div className="rounded-md bg-muted px-2.5 py-2">
              <p className="leading-snug">“{profile.question}”</p>
              {asked.length > 0 && (
                <p className="mt-1 text-[12px] text-muted-foreground">
                  {t.understood}: <span className="font-mono">{asked.join(', ')}</span>
                  {profile.read_by && <> · {profile.read_by === 'llm' ? t.readByAi : t.readByWords}</>}
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export function Pass({
  data,
  onSection,
  onEditProfile,
  lang,
  t,
}: {
  data: Dashboard
  onSection: (s: Section) => void
  onEditProfile: () => void
  lang: Lang
  t: Strings
}) {
  const { dataset } = data
  const filtered = dataset.filtered_rows !== dataset.rows
  // the row count already has its own cell
  const kpis = data.kpis.filter((k, n) => !(n === 0 && k.aggregation === 'count')).slice(0, 4)
  return (
    <section className="relative rounded-xl bg-card text-card-foreground shadow-[0_18px_40px_-18px_rgba(11,13,16,0.35)]" aria-label={t.dataset}>
      <div className="px-6 pt-5 pb-4">
        <h1
          className="line-clamp-2 font-display text-[2.3rem] leading-[0.95] font-semibold tracking-[0.01em] text-balance uppercase"
          title={dataset.name}
        >
          {dataset.name}
        </h1>
        <p className="mt-2 text-[13.5px] leading-snug text-muted-foreground">
          {dataset.description || dataset.summary}
        </p>
        <p className="mt-3 flex flex-wrap items-center gap-1.5">
          <Badge variant="outline" className="label rounded-sm border-foreground px-1.5 font-normal">
            {dataset.source === 'sample' ? t.synthetic : t.uploaded}
          </Badge>
          <Badge variant="secondary" className="label rounded-sm px-1.5 font-normal">
            {dataset.load?.format ?? 'csv'}
          </Badge>
        </p>
        {dataset.load && t.loadNote(dataset.load) && (
          <p className="mt-2 text-[12.5px] leading-snug text-muted-foreground">{t.loadNote(dataset.load)}</p>
        )}
      </div>
      <Perforation />
      <dl className="grid grid-cols-2 divide-x">
        <div className="px-6 py-4">
          <dt className="label text-muted-foreground">{t.rows}</dt>
          <dd className="tnum mt-1 font-display text-4xl leading-none font-semibold">
            {formatNumber(dataset.filtered_rows, lang)}
            {filtered && (
              <span className="ml-2 align-middle font-sans text-[12px] font-normal text-muted-foreground">
                {t.of} {formatNumber(dataset.rows, lang)}
              </span>
            )}
          </dd>
        </div>
        <div className="px-6 py-4">
          <dt className="label text-muted-foreground">{t.columns}</dt>
          <dd className="tnum mt-1 font-display text-4xl leading-none font-semibold">{dataset.columns}</dd>
        </div>
      </dl>
      {filtered && (
        <p className="mx-6 mb-4 flex flex-wrap gap-x-3 gap-y-1 rounded-sm bg-alert px-2.5 py-1.5 font-mono text-[12px] text-ink">
          <span className="label">{t.filters}</span>
          {Object.entries(data.filters.active).map(([column, values]) => (
            <span key={column} className="tnum">
              {column} = {values.join(', ')}
            </span>
          ))}
        </p>
      )}
      {kpis.length > 0 && (
        <>
          <Perforation />
          <dl className="grid grid-cols-2">
            {kpis.map((k, n) => (
              <div
                key={k.name}
                className={`min-w-0 px-6 pt-3.5 pb-2.5 ${n % 2 ? 'border-l' : ''} ${n > 1 ? 'border-t' : ''} ${
                  n === kpis.length - 1 && n % 2 === 0 ? 'col-span-2' : ''
                }`}
              >
                <dt className="label truncate text-muted-foreground" title={k.description || k.name}>
                  {k.name}
                </dt>
                <dd className="tnum mt-1 truncate font-display text-[1.9rem] leading-none font-semibold" title={String(k.value)}>
                  {formatKpi(k.value, k.aggregation, lang)}
                  {k.unit && <span className="ml-1 font-sans text-[12px] font-normal text-muted-foreground">{k.unit}</span>}
                </dd>
                {k.series.length >= 3 && k.period && (
                  <div className="mt-1.5" title={t.overTime(t.periods[k.period] ?? k.period)}>
                    <Sparkline series={k.series} lang={lang} label={k.name} />
                  </div>
                )}
              </div>
            ))}
          </dl>
        </>
      )}
      <Perforation />
      <div className="px-6 py-5">
        <Distribution data={data} onSection={onSection} t={t} />
      </div>
      <Perforation />
      <div className="px-6 py-4">
        <ProfileBlock profile={data.profile} onEdit={onEditProfile} t={t} />
      </div>
      <Perforation />
      <div className="hidden px-6 pt-4 pb-5 lg:block">
        <ScanBlock columns={data.columns} t={t} />
        <p className="label mt-3 text-muted-foreground">{t.semanticsBy[dataset.semantics_source] ?? dataset.semantics_source}</p>
      </div>
    </section>
  )
}
