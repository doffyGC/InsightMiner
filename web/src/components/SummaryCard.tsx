import { AlertTriangle, ChevronDown, FileText, LoaderCircle, RotateCcw, ShieldCheck, Sparkles } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type Filters, type Lang, type Profile, type Summary } from '../api'
import type { Strings } from '../i18n'

/** **bold** in the summary marks the key facts; everything else is plain text. */
function Rich({ text }: { text: string }) {
  return (
    <>
      {text.split(/(\*\*[^*]+\*\*)/g).map((part, n) =>
        part.startsWith('**') && part.endsWith('**') ? <strong key={n}>{part.slice(2, -2)}</strong> : <span key={n}>{part}</span>,
      )}
    </>
  )
}

/** The AI opens with what the pass already says; its second paragraph is where the findings connect. */
const lead = (s: Summary) => (s.source === 'llm' && s.paragraphs.length > 2 ? 1 : 0)

interface Props {
  session: string
  filters: Filters
  profile: Profile | null
  lang: Lang
  t: Strings
}

/**
 * A prose reading of the whole board. The version assembled from the findings shows at once;
 * the AI's version replaces it when it arrives, after its numbers are checked against the facts.
 */
export function SummaryCard({ session, filters, profile, lang, t }: Props) {
  const [summary, setSummary] = useState<Summary | null>(null)
  const [writing, setWriting] = useState(false)
  const [full, setFull] = useState(false)
  const ticket = useRef(0)
  const key = JSON.stringify({ filters, profile })

  const run = useCallback(
    async (withTemplate: boolean) => {
      const mine = ++ticket.current
      const { filters: active, profile: reader } = JSON.parse(key) as { filters: Filters; profile: Profile | null }
      if (withTemplate) {
        setSummary(null)
        try {
          const quick = await api.summary(session, active, lang, false, reader)
          if (mine === ticket.current) setSummary(quick)
        } catch {
          /* the board shows its own error */
        }
      }
      setWriting(true)
      try {
        const written = await api.summary(session, active, lang, true, reader)
        if (mine === ticket.current) setSummary(written)
      } catch {
        /* keep the assembled version */
      } finally {
        if (mine === ticket.current) setWriting(false)
      }
    },
    [session, key, lang],
  )

  useEffect(() => {
    run(true)
  }, [run])

  const fromAi = summary?.source === 'llm'
  return (
    <Card className="gap-0 overflow-hidden py-0 shadow-[0_18px_40px_-24px_rgba(11,13,16,0.5)]" aria-busy={writing}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-5 py-3.5 md:px-7">
        <h2 className="font-display text-[1.55rem] leading-none font-semibold tracking-[0.02em] uppercase">{t.summaryTitle}</h2>
        {summary && (
          <Badge variant={fromAi ? 'default' : 'outline'} className="label h-auto max-w-full rounded-sm text-left whitespace-normal">
            {fromAi ? <Sparkles aria-hidden /> : <FileText aria-hidden />}
            {fromAi ? t.summaryLlm : t.summaryTemplate}
          </Badge>
        )}
        <span className="label ml-auto flex items-center gap-2 text-muted-foreground" aria-live="polite">
          {writing ? (
            <>
              <LoaderCircle className="size-3.5 animate-spin" aria-hidden />
              {t.summaryWriting}
            </>
          ) : (
            summary &&
            !fromAi && (
              <Button variant="ghost" size="sm" className="label h-7" onClick={() => run(false)}>
                <RotateCcw aria-hidden />
                {t.aiRetry}
              </Button>
            )
          )}
        </span>
      </div>
      <div className="px-5 py-5 md:px-7">
        <AnimatePresence mode="wait" initial={false}>
          {summary ? (
            <motion.div
              key={`${summary.source}-${summary.title}`}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
              className="min-w-0"
            >
              <div className={`prose-summary max-w-[64ch] text-foreground/90 transition-opacity ${writing ? "opacity-70" : ""} ${full ? "" : "[&_p]:line-clamp-5"}`}>
                {(full ? summary.paragraphs : [summary.paragraphs[lead(summary)]]).map((p, n) => (
                  <p key={n}>
                    <Rich text={p} />
                  </p>
                ))}
              </div>
              {summary.paragraphs.length > 1 && (
                <Button variant="link" size="sm" className="label mt-2 h-7 px-0 text-muted-foreground hover:text-foreground" onClick={() => setFull((f) => !f)} aria-expanded={full}>
                  <ChevronDown className={`transition-transform ${full ? 'rotate-180' : ''}`} aria-hidden />
                  {full ? t.readLess : t.readFull}
                </Button>
              )}
              {summary.unverified.length > 0 && (
                <p className="mt-4 flex items-start gap-2 rounded-md border border-destructive/40 bg-destructive/5 px-3 py-2 text-[13px]">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0 text-destructive" aria-hidden />
                  {t.summaryUnverified(summary.unverified.join(', '))}
                </p>
              )}
            </motion.div>
          ) : (
            <motion.div key="skeleton" exit={{ opacity: 0 }} className="flex max-w-[64ch] flex-col gap-2.5">
              <Skeleton className="h-5 w-2/3" />
              {[100, 96, 92, 98, 60].map((w, n) => (
                <Skeleton key={n} className="h-3.5" style={{ width: `${w}%` }} />
              ))}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
      <p className="flex items-center gap-2 border-t bg-muted/50 px-5 py-2.5 text-[12.5px] text-muted-foreground md:px-7">
        <ShieldCheck className="size-3.5 shrink-0" aria-hidden />
        {t.summaryHint}
      </p>
    </Card>
  )
}
