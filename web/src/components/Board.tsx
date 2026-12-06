import { ArrowDown, ArrowUp, Check, ChevronDown, ChevronsUp, Copy, CornerDownRight, MessageCircleQuestion } from 'lucide-react'
import { AnimatePresence, LayoutGroup, motion } from 'motion/react'
import { useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Progress } from '@/components/ui/progress'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip'
import type { Insight, Lang } from '../api'
import { formatFact, formatNumber, formatShare } from '../format'
import type { Strings } from '../i18n'
import { SECTION_ICON, sectionColor } from '../sections'
import { Chart } from './Chart'

export interface Movement {
  moved: Map<string, number> // id -> places gained (positive) or lost
  fresh: Set<string> // ids that were not on the previous board
}

interface Props {
  insights: Insight[]
  rankOf: Map<string, number>
  openId: string | null
  onToggle: (id: string) => void
  onOpen: (id: string) => void
  movement: Movement
  onNotice: (id: string) => void
  lang: Lang
  t: Strings
}

const ROW_GRID =
  'grid grid-cols-[3rem_minmax(0,1fr)_4.75rem] md:grid-cols-[3.75rem_9rem_minmax(0,1fr)_8.5rem] xl:grid-cols-[3.75rem_9rem_minmax(0,1fr)_12rem_8.5rem]'

/** The kind of finding: its hue always comes with its icon and its name. */
export function KindBadge({ insight, compact = false }: { insight: Insight; compact?: boolean }) {
  const Icon = SECTION_ICON[insight.section]
  return (
    <Badge
      variant="outline"
      className="max-w-full rounded-sm border-[color-mix(in_oklab,var(--kind)_45%,transparent)] bg-[color-mix(in_oklab,var(--kind)_14%,transparent)] px-1.5 text-[11.5px] font-medium text-foreground"
      style={{ '--kind': sectionColor(insight.section) } as React.CSSProperties}
    >
      <Icon className="text-[var(--kind)]" aria-hidden />
      <span className="truncate">{compact ? insight.kind_label.split(' ')[0] : insight.kind_label}</span>
    </Badge>
  )
}

function Relevance({ insight, t, lang }: { insight: Insight; t: Strings; lang: Lang }) {
  const value = insight.relevance
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span className="flex items-center justify-end gap-2.5" tabIndex={-1}>
          <Progress
            value={Math.max(4, value * 100)}
            className="hidden h-1.5 w-14 bg-secondary md:block"
            indicatorClassName="bg-[var(--kind)]"
            style={{ '--kind': sectionColor(insight.section) } as React.CSSProperties}
            aria-label={`${t.relevance} ${Math.round(value * 100)}`}
          />
          <span className="tnum w-7 text-right font-mono text-[14px] font-medium text-foreground">{Math.round(value * 100)}</span>
        </span>
      </TooltipTrigger>
      <TooltipContent side="left" className="max-w-60">
        <p className="font-medium">{t.howScored}</p>
        <p className="mt-0.5 opacity-80">{t.scoreFormula}</p>
        <p className="tnum mt-1.5 font-mono">{scoreLine(insight, lang, t)}</p>
      </TooltipContent>
    </Tooltip>
  )
}

/** The whole product behind the relevance number, so the arithmetic can be checked. */
function scoreLine(i: Insight, lang: Lang, t: Strings) {
  const f = (v: number) => formatNumber(v, lang)
  const parts = [i.effect, i.reliability, i.weight, ...(i.boost !== 1 ? [i.boost] : [])].map(f).join(' × ')
  const fit = i.fit !== 1 ? ` × ${f(i.fit)} ${t.profileFactor}` : ''
  return `${parts}${fit} = ${f(i.score * i.fit)} → ${Math.round(i.relevance * 100)} (${t.relativeTop})`
}

const isShare = (key: string) => key.includes('share') || key === 'change' || key === 'eta_squared'

function Evidence({ insight, onOpen, lang, t }: { insight: Insight; onOpen: (id: string) => void; lang: Lang; t: Strings }) {
  const [copied, setCopied] = useState(false)
  const facts = Object.entries(insight.facts).filter(([, v]) => v !== null && v !== '')
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(insight.evidence)
      setCopied(true)
      setTimeout(() => setCopied(false), 1600)
    } catch {
      /* clipboard blocked: the expression stays selectable */
    }
  }
  return (
    <div className="flex min-w-0 flex-col gap-5">
      <p className="max-w-[60ch] text-[15px] leading-relaxed text-foreground">{insight.sentence}</p>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-2 2xl:grid-cols-3">
        {facts.map(([key, value]) => (
          <div key={key} className="min-w-0 rounded-md border bg-muted/50 px-2.5 py-2">
            <dt className="label truncate text-muted-foreground">{t.facts[key] ?? key}</dt>
            <dd className="tnum mt-0.5 font-mono text-[13.5px] break-words text-foreground">
              {isShare(key) ? formatShare(value as number, lang) : formatFact(value, lang)}
            </dd>
          </div>
        ))}
      </dl>
      <div className="grid grid-cols-2 gap-4">
        {(
          [
            [t.effect, insight.effect],
            [t.reliability, insight.reliability],
          ] as const
        ).map(([label, value]) => (
          <div key={label}>
            <div className="label flex justify-between text-muted-foreground">
              <span>{label}</span>
              <span className="tnum text-foreground">{formatNumber(value, lang)}</span>
            </div>
            <Progress value={Math.min(100, value * 100)} className="mt-1.5 h-1 bg-secondary" indicatorClassName="bg-foreground/80" />
          </div>
        ))}
      </div>
      <p className="-mt-2 text-[12.5px] leading-snug text-muted-foreground">
        <span className="text-foreground">{t.score}:</span> <span className="tnum font-mono">{scoreLine(insight, lang, t)}</span>
        <br />
        {t.scoreFormula}
      </p>
      {insight.evidence && (
        <div>
          <div className="flex items-center justify-between">
            <p className="label text-muted-foreground">{t.reproduce}</p>
            <Button variant="ghost" size="sm" className="label h-7 px-2" onClick={copy}>
              {copied ? <Check aria-hidden /> : <Copy aria-hidden />}
              {copied ? t.copied : t.copy}
            </Button>
          </div>
          <code className="mt-1.5 block overflow-x-auto rounded-md border bg-background px-3 py-2.5 font-mono text-[12.5px] leading-relaxed break-normal whitespace-pre-wrap text-foreground/90">
            {/* wrap only after . ( , so no name is split */}
            {insight.evidence.split(/(?<=[.(,])/).map((part, n) => (
              <span key={n}>
                {part}
                <wbr />
              </span>
            ))}
          </code>
        </div>
      )}
      {insight.related.length > 0 && (
        <div>
          <p className="label text-muted-foreground">{t.sameStory}</p>
          <ul className="mt-1.5 flex flex-col">
            {insight.related.map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  onClick={() => onOpen(r.id)}
                  className="group flex w-full items-start gap-2 rounded-md px-1.5 py-1.5 text-left text-[13.5px] leading-snug text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
                  title={t.openFinding}
                >
                  <CornerDownRight className="mt-0.5 size-3.5 shrink-0 opacity-60" aria-hidden />
                  {r.headline}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

export function Board({ insights, rankOf, openId, onToggle, onOpen, movement, onNotice, lang, t }: Props) {
  return (
    <LayoutGroup>
      <ol className="flex flex-col">
        <AnimatePresence initial={false} mode="popLayout">
          {insights.map((insight) => {
            const rank = rankOf.get(insight.id) ?? 0
            const delta = movement.moved.get(insight.id)
            const fresh = movement.fresh.has(insight.id)
            const lit = delta !== undefined || fresh
            const open = openId === insight.id
            return (
              <motion.li
                key={insight.id}
                id={`finding-${insight.id}`}
                layout="position"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0, transition: { duration: 0.18 } }}
                transition={{ layout: { duration: 0.6, ease: [0.16, 1, 0.3, 1] } }}
                className={`relative border-b ${lit ? 'bg-board-lit ring-1 ring-alert/80 ring-inset' : ''}`}
                onPointerEnter={() => lit && setTimeout(() => onNotice(insight.id), 1400)}
              >
                <div
                  role="button"
                  tabIndex={0}
                  aria-expanded={open}
                  onClick={() => {
                    onToggle(insight.id)
                    if (lit) onNotice(insight.id)
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      onToggle(insight.id)
                      if (lit) onNotice(insight.id)
                    }
                  }}
                  className={`${ROW_GRID} w-full cursor-pointer items-center gap-x-3 px-3 py-3.5 text-left transition-colors hover:bg-accent/60 focus-visible:bg-accent/60 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-alert md:gap-x-4 md:px-5 ${open ? 'bg-accent/40' : ''}`}
                >
                  <span className={`tnum flex flex-col font-mono text-[15px] leading-tight ${lit || open ? 'text-alert' : 'text-muted-foreground'}`}>
                    {String(rank).padStart(2, '0')}
                    {delta !== undefined && (
                      <span className="flex items-center text-[11px]" aria-label={`${t.moved}: ${delta > 0 ? '+' : ''}${delta}`}>
                        {delta > 0 ? <ArrowUp size={11} aria-hidden /> : <ArrowDown size={11} aria-hidden />}
                        {Math.abs(delta)}
                      </span>
                    )}
                  </span>
                  <span className="hidden min-w-0 md:block">
                    <KindBadge insight={insight} />
                  </span>
                  <span className="min-w-0">
                    <span className="block text-[15px] leading-snug font-medium text-foreground md:text-base">{insight.headline}</span>
                    <span className="mt-1.5 flex flex-wrap items-center gap-1.5 md:hidden">
                      <KindBadge insight={insight} compact />
                    </span>
                    {(fresh || insight.answers_question || insight.fit > 1) && (
                      <span className="mt-1.5 flex flex-wrap gap-1.5">
                        {fresh && <span className="label inline-block rounded-sm bg-alert px-1.5 text-ink">{t.newRow}</span>}
                        {insight.answers_question ? (
                          <Badge variant="outline" className="rounded-sm px-1.5 text-[11.5px] font-normal">
                            <MessageCircleQuestion aria-hidden />
                            {t.answersQuestion}
                          </Badge>
                        ) : (
                          insight.fit > 1 && (
                            <Badge variant="outline" className="rounded-sm px-1.5 text-[11.5px] font-normal text-muted-foreground">
                              <ChevronsUp aria-hidden />
                              {t.forYou}
                            </Badge>
                          )
                        )}
                      </span>
                    )}
                  </span>
                  <span className="hidden min-w-0 flex-wrap gap-1 xl:flex" title={insight.columns.join(' · ')}>
                    {insight.columns.slice(0, 3).map((c) => (
                      <Badge key={c} variant="secondary" className="max-w-full rounded-sm px-1.5 font-mono text-[11px] font-normal">
                        <span className="truncate">{c}</span>
                      </Badge>
                    ))}
                  </span>
                  <span className="flex items-center justify-end gap-2" onClick={(e) => e.stopPropagation()}>
                    <Relevance insight={insight} t={t} lang={lang} />
                    <ChevronDown
                      size={15}
                      className={`hidden shrink-0 text-muted-foreground transition-transform duration-300 md:block ${open ? 'rotate-180' : ''}`}
                      aria-hidden
                    />
                  </span>
                </div>
                <AnimatePresence initial={false}>
                  {open && (
                    <motion.div
                      key="detail"
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: 'auto', opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
                      className="overflow-hidden"
                    >
                      <div className="grid gap-6 px-3 pt-1 pb-6 md:px-5 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:gap-8 lg:pl-[calc(3.75rem+1.25rem+1rem)]">
                        <div className="min-w-0 self-start pt-1">
                          <Chart insight={insight} lang={lang} t={t} />
                        </div>
                        <Evidence insight={insight} onOpen={onOpen} lang={lang} t={t} />
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.li>
            )
          })}
        </AnimatePresence>
      </ol>
    </LayoutGroup>
  )
}

export function BoardHeader({ t }: { t: Strings }) {
  return (
    <div className={`${ROW_GRID} label gap-x-3 border-y bg-muted px-3 py-2.5 text-muted-foreground md:gap-x-4 md:px-5`}>
      <span>{t.rank}</span>
      <span className="hidden md:block">{t.kind}</span>
      <span>{t.finding}</span>
      <span className="hidden xl:block">{t.columns}</span>
      <span className="text-right">{t.relevance}</span>
    </div>
  )
}
