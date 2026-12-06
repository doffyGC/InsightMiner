import { AlertTriangle, BarChart3, Compass, GitCompareArrows, Layers, LoaderCircle, TrendingUp, type LucideIcon } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import type { Column, Goal, Profile, Role } from '../api'
import type { Strings } from '../i18n'
import { Perforation } from './Perforation'

const ROLES: Role[] = ['manager', 'analyst', 'researcher', 'other']
const GOALS: { goal: Goal; icon: LucideIcon }[] = [
  { goal: 'overview', icon: Compass },
  { goal: 'performance', icon: TrendingUp },
  { goal: 'compare', icon: Layers },
  { goal: 'drivers', icon: GitCompareArrows },
  { goal: 'problems', icon: AlertTriangle },
]
const MAX_FOCUS = 5

export type Answers = Pick<Profile, 'role' | 'goal' | 'focus' | 'question'>
export const NO_ANSWERS: Answers = { role: 'other', goal: 'overview', focus: [], question: '' }

interface Props {
  open: boolean
  datasetName: string
  columns: Column[]
  initial: Answers
  busy: boolean
  onSubmit: (answers: Answers) => void
  onSkip: () => void
  t: Strings
}

/** Three quick answers, framed as checking in for the flight; nothing here changes a number. */
export function CheckIn({ open, datasetName, columns, initial, busy, onSubmit, onSkip, t }: Props) {
  const [answers, setAnswers] = useState<Answers>(initial)
  useEffect(() => {
    if (open) setAnswers(initial)
  }, [open, initial])

  const choosable = columns.filter((c) => c.role === 'measure' || c.role === 'dimension' || c.role === 'time')
  const suggestions = useMemo(() => {
    const measure = columns.find((c) => c.role === 'measure')?.name
    const dimension = columns.find((c) => c.role === 'dimension')?.name
    const time = columns.some((c) => c.role === 'time')
    if (!measure) return []
    return [t.suggestInfluence(measure), ...(time ? [t.suggestTime(measure)] : []), ...(dimension ? [t.suggestGap(measure, dimension)] : [])]
  }, [columns, t])

  const set = (patch: Partial<Answers>) => setAnswers((a) => ({ ...a, ...patch }))
  const toggleFocus = (name: string) =>
    set({
      focus: answers.focus.includes(name)
        ? answers.focus.filter((c) => c !== name)
        : answers.focus.length < MAX_FOCUS
          ? [...answers.focus, name]
          : answers.focus,
    })

  return (
    <Dialog open={open} onOpenChange={(o) => !o && !busy && onSkip()}>
      <DialogContent className="max-h-[92dvh] gap-0 overflow-y-auto p-0 sm:max-w-[640px]">
        <DialogHeader className="px-6 pt-6 pb-5 text-left">
          <p className="label text-muted-foreground">{datasetName}</p>
          <DialogTitle className="font-display text-[2.1rem] leading-none font-semibold tracking-[0.02em] uppercase">
            {t.checkinTitle}
          </DialogTitle>
          <DialogDescription className="max-w-[52ch] text-[14px] leading-relaxed">{t.checkinIntro}</DialogDescription>
        </DialogHeader>
        <Perforation notches={false} />

        <div className="flex flex-col gap-6 px-6 py-6">
          <fieldset>
            <legend className="label mb-2 text-muted-foreground">{t.youAre}</legend>
            <div className="flex flex-wrap gap-1.5" role="radiogroup" aria-label={t.youAre}>
              {ROLES.map((role) => (
                <button
                  key={role}
                  type="button"
                  role="radio"
                  aria-checked={answers.role === role}
                  onClick={() => set({ role })}
                  className={`h-8 rounded-md border px-3 text-[13.5px] transition-colors ${
                    answers.role === role ? 'border-primary bg-primary text-primary-foreground' : 'bg-card hover:border-foreground/40'
                  }`}
                >
                  {t.roleNames[role]}
                </button>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend className="label mb-2 text-muted-foreground">{t.youWant}</legend>
            <div className="grid gap-1.5 sm:grid-cols-2" role="radiogroup" aria-label={t.youWant}>
              {GOALS.map(({ goal, icon: Icon }) => {
                const on = answers.goal === goal
                return (
                  <button
                    key={goal}
                    type="button"
                    role="radio"
                    aria-checked={on}
                    onClick={() => set({ goal })}
                    className={`flex items-start gap-3 rounded-md border px-3 py-2.5 text-left transition-colors ${
                      on ? 'border-primary bg-primary text-primary-foreground' : 'bg-card hover:border-foreground/40'
                    } ${goal === 'overview' ? 'sm:col-span-2' : ''}`}
                  >
                    <Icon className="mt-0.5 size-4 shrink-0" aria-hidden />
                    <span className="min-w-0">
                      <span className="block text-[14px] font-medium">{t.goalNames[goal]}</span>
                      <span className={`block text-[12.5px] leading-snug ${on ? 'opacity-75' : 'text-muted-foreground'}`}>
                        {t.goalHints[goal]}
                      </span>
                    </span>
                  </button>
                )
              })}
            </div>
          </fieldset>

          {choosable.length > 0 && (
            <fieldset>
              <legend className="label mb-2 flex gap-2 text-muted-foreground">
                {t.focusLabel}
                <span className="normal-case tracking-normal opacity-80">· {t.focusHint(MAX_FOCUS)}</span>
              </legend>
              <div className="flex flex-wrap gap-1.5">
                {choosable.map((c) => {
                  const on = answers.focus.includes(c.name)
                  return (
                    <button
                      key={c.name}
                      type="button"
                      aria-pressed={on}
                      onClick={() => toggleFocus(c.name)}
                      disabled={!on && answers.focus.length >= MAX_FOCUS}
                      className={`flex h-7 items-center gap-1.5 rounded-md border px-2 font-mono text-[12px] transition-colors disabled:opacity-40 ${
                        on ? 'border-primary bg-primary text-primary-foreground' : 'bg-card hover:border-foreground/40'
                      }`}
                    >
                      {c.role === 'measure' ? <BarChart3 className="size-3 opacity-60" aria-hidden /> : null}
                      {c.name}
                    </button>
                  )
                })}
              </div>
            </fieldset>
          )}

          <div>
            <label htmlFor="checkin-question" className="label mb-2 block text-muted-foreground">
              {t.questionLabel}
            </label>
            <textarea
              id="checkin-question"
              rows={2}
              maxLength={500}
              value={answers.question}
              onChange={(e) => set({ question: e.target.value })}
              placeholder={t.questionPlaceholder}
              className="w-full resize-none rounded-md border border-input bg-card px-3 py-2 text-[14.5px] leading-snug shadow-xs outline-none placeholder:text-muted-foreground focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/30"
            />
            {suggestions.length > 0 && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span className="label text-muted-foreground">{t.suggestions}</span>
                {suggestions.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => set({ question: s })}
                    className="rounded-md bg-secondary px-2 py-1 text-[12.5px] transition-colors hover:bg-foreground hover:text-background"
                  >
                    {s}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <Perforation notches={false} />
        <DialogFooter className="sticky bottom-0 flex-row items-center justify-between gap-3 bg-background px-6 py-4 sm:justify-between">
          <Button variant="ghost" onClick={onSkip} disabled={busy} className="label">
            {t.skip}
          </Button>
          <Button onClick={() => onSubmit({ ...answers, question: answers.question.trim() })} disabled={busy} className="label h-10 px-4">
            {busy && <LoaderCircle className="animate-spin" aria-hidden />}
            {busy && answers.question.trim() ? t.readingQuestion : t.submitCheckin}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  )
}
