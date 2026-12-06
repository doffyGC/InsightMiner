import { AlertTriangle, ArrowLeft, Columns3, LayoutList, LoaderCircle } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { toast } from 'sonner'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Toaster } from '@/components/ui/sonner'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group'
import { TooltipProvider } from '@/components/ui/tooltip'
import { api, type Dashboard, type Filters as FilterState, type Lang, type Profile, type Sample, type Section } from './api'
import { CheckIn, NO_ANSWERS, type Answers } from './components/CheckIn'
import { Board, BoardHeader, type Movement } from './components/Board'
import { ColumnsTable } from './components/ColumnsTable'
import { Filters } from './components/Filters'
import { Pass } from './components/Pass'
import { Start } from './components/Start'
import { SummaryCard } from './components/SummaryCard'
import { strings } from './i18n'
import { SECTIONS, SECTION_ICON, sectionColor } from './sections'

type Tab = 'all' | Section | 'columns'
const EMPTY_MOVEMENT: Movement = { moved: new Map(), fresh: new Set() }

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem('im-lang')
    if (saved === 'pt' || saved === 'en') return saved
  } catch {
    /* storage blocked */
  }
  return navigator.language?.startsWith('pt') ? 'pt' : navigator.language ? 'en' : 'pt'
}

function sampleFromHash() {
  return new URLSearchParams(location.hash.slice(1)).get('sample')
}

function Wordmark({ onHome }: { onHome?: () => void }) {
  const mark = (
    <span className="flex items-center gap-2.5">
      <svg width="22" height="22" viewBox="0 0 32 32" aria-hidden>
        <rect width="32" height="32" rx="5" fill="#0B0D10" />
        <rect x="6" y="8" width="20" height="3" fill="#E6E8EB" />
        <rect x="6" y="14.5" width="20" height="3" fill="#FFD400" />
        <rect x="6" y="21" width="13" height="3" fill="#6B7178" />
      </svg>
      <span className="font-display text-[1.45rem] leading-none font-semibold tracking-[0.14em] uppercase">InsightMiner</span>
    </span>
  )
  return onHome ? (
    <button type="button" onClick={onHome} aria-label="InsightMiner" className="rounded-sm">
      {mark}
    </button>
  ) : (
    mark
  )
}

function LangToggle({ lang, onChange }: { lang: Lang; onChange: (lang: Lang) => void }) {
  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size="sm"
      value={lang}
      onValueChange={(v) => v && onChange(v as Lang)}
      aria-label={strings[lang].lang}
      className="bg-card"
    >
      {(['pt', 'en'] as const).map((l) => (
        <ToggleGroupItem
          key={l}
          value={l}
          className="label w-10 data-[state=on]:bg-primary data-[state=on]:text-primary-foreground"
          aria-label={l === 'pt' ? 'Português' : 'English'}
        >
          {l}
        </ToggleGroupItem>
      ))}
    </ToggleGroup>
  )
}

export default function App() {
  const [lang, setLang] = useState<Lang>(initialLang)
  const t = strings[lang]
  const [samples, setSamples] = useState<Sample[]>([])
  const [session, setSession] = useState<string | null>(null)
  const [data, setData] = useState<Dashboard | null>(null)
  const [filters, setFilters] = useState<FilterState>({})
  const [busy, setBusy] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [tab, setTab] = useState<Tab>('all')
  const [openId, setOpenId] = useState<string | null>(null)
  const [movement, setMovement] = useState<Movement>(EMPTY_MOVEMENT)
  const [gone, setGone] = useState(0)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [checkinOpen, setCheckinOpen] = useState(false)
  const [checkinBusy, setCheckinBusy] = useState(false)
  const request = useRef(0)

  useEffect(() => {
    document.documentElement.lang = lang === 'pt' ? 'pt-BR' : 'en'
    try {
      localStorage.setItem('im-lang', lang)
    } catch {
      /* storage blocked */
    }
    api.samples(lang).then(setSamples).catch(() => setSamples([]))
  }, [lang])

  const fail = useCallback((message: string, retry?: () => void) => {
    toast.error(strings[lang].error, {
      description: message,
      action: retry ? { label: strings[lang].retry, onClick: retry } : undefined,
    })
  }, [lang])

  const load = useCallback(
    async (id: string, nextFilters: FilterState, nextLang: Lang, previous: Dashboard | null, reader: Profile | null) => {
      const ticket = ++request.current
      setPending(true)
      try {
        const next = await api.dashboard(id, nextFilters, nextLang, reader)
        if (ticket !== request.current) return
        if (previous && previous.dataset.name === next.dataset.name && previous.lang === next.lang) {
          // a filter changed: work out what moved on the board so it can stay lit
          const before = new Map(previous.insights.map((i, n) => [i.id, n]))
          const moved = new Map<string, number>()
          const fresh = new Set<string>()
          next.insights.forEach((i, n) => {
            const was = before.get(i.id)
            if (was === undefined) fresh.add(i.id)
            else if (was !== n) moved.set(i.id, was - n)
          })
          const now = new Set(next.insights.map((i) => i.id))
          setGone(previous.insights.filter((i) => !now.has(i.id)).length)
          setMovement({ moved, fresh })
        } else {
          setMovement(EMPTY_MOVEMENT)
          setGone(0)
        }
        setData(next)
        setOpenId((open) => (open && next.insights.some((i) => i.id === open) ? open : (next.insights[0]?.id ?? null)))
      } catch (e) {
        if (ticket === request.current) fail((e as Error).message, () => load(id, nextFilters, nextLang, previous, reader))
      } finally {
        if (ticket === request.current) setPending(false)
      }
    },
    [fail],
  )

  const openSession = useCallback(
    async (open: () => Promise<{ id: string }>, key: string) => {
      setBusy(key)
      try {
        const { id } = await open()
        setSession(id)
        setFilters({})
        setTab('all')
        setData(null)
        setOpenId(null)
        setProfile(null)
        await load(id, {}, lang, null, null)
        setCheckinOpen(true)
      } catch (e) {
        fail((e as Error).message)
      } finally {
        setBusy(null)
      }
    },
    [lang, load, fail],
  )

  const openSample = useCallback(
    (key: string) => {
      history.replaceState(null, '', `#sample=${key}`)
      openSession(() => api.openSample(key, lang), key)
    },
    [lang, openSession],
  )

  useEffect(() => {
    const key = sampleFromHash()
    if (key) openSample(key)
    // only on first load
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const goHome = () => {
    history.replaceState(null, '', location.pathname)
    setSession(null)
    setData(null)
  }

  const changeFilters = (next: FilterState) => {
    const clean = Object.fromEntries(Object.entries(next).filter(([, v]) => v.length))
    setFilters(clean)
    if (session) load(session, clean, lang, data, profile)
  }

  const changeLang = (next: Lang) => {
    setLang(next)
    if (session) load(session, filters, next, null, profile)
  }

  const notice = useCallback((id: string) => {
    setMovement((m) => {
      if (!m.moved.has(id) && !m.fresh.has(id)) return m
      const moved = new Map(m.moved)
      const fresh = new Set(m.fresh)
      moved.delete(id)
      fresh.delete(id)
      return { moved, fresh }
    })
  }, [])

  // the check-in: read the answers once, then rerank the board in place
  const checkIn = async (answers: Answers) => {
    if (!session) return
    setCheckinBusy(true)
    try {
      const reader = await api.checkin(session, answers)
      setProfile(reader)
      setCheckinOpen(false)
      setTab('all')
      await load(session, filters, lang, data, reader)
    } catch (e) {
      fail((e as Error).message)
    } finally {
      setCheckinBusy(false)
    }
  }

  // a related finding or a section on the pass: show it on the board
  const openFinding = (id: string) => {
    setTab('all')
    setOpenId(id)
    requestAnimationFrame(() => document.getElementById(`finding-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' }))
  }
  const showSection = (section: Section) => {
    setTab(section)
    document.getElementById('board')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const rankOf = useMemo(() => new Map((data?.insights ?? []).map((i, n) => [i.id, n + 1])), [data])
  const counts = useMemo(() => {
    const c: Record<string, number> = {}
    for (const i of data?.insights ?? []) c[i.section] = (c[i.section] ?? 0) + 1
    return c
  }, [data])
  const shown = (data?.insights ?? []).filter((i) => tab === 'all' || i.section === tab)
  const lit = movement.moved.size + movement.fresh.size

  const toaster = <Toaster position="bottom-right" richColors={false} />

  if (!session || !data) {
    return (
      <TooltipProvider delayDuration={150}>
        <div className="min-h-dvh">
          <header className="border-b">
            <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 md:px-10">
              <Wordmark />
              <LangToggle lang={lang} onChange={setLang} />
            </div>
          </header>
          <Start
            samples={samples}
            busy={busy}
            onSample={openSample}
            onFile={(f) => openSession(() => api.upload(f, lang), 'upload')}
            lang={lang}
            t={t}
          />
        </div>
        {toaster}
      </TooltipProvider>
    )
  }

  return (
    <TooltipProvider delayDuration={150}>
      <div className="min-h-dvh">
        <header className="sticky top-0 z-20 border-b bg-background">
          <div className="mx-auto flex h-16 max-w-[1440px] items-center gap-4 px-4 md:px-10">
            <Wordmark onHome={goHome} />
            <Button variant="ghost" size="sm" onClick={goHome} className="label ml-1 hidden text-muted-foreground sm:flex">
              <ArrowLeft aria-hidden />
              {t.newAnalysis}
            </Button>
            <span className="label ml-auto hidden items-center gap-2 text-muted-foreground md:flex" aria-live="polite">
              {pending && (
                <>
                  <LoaderCircle className="size-3.5 animate-spin" aria-hidden />
                  {t.loadingBoard}
                </>
              )}
            </span>
            <div className="ml-auto md:ml-0">
              <LangToggle lang={lang} onChange={changeLang} />
            </div>
          </div>
        </header>

        <main className="mx-auto grid max-w-[1440px] gap-6 px-4 pt-6 pb-16 md:px-10 lg:grid-cols-[minmax(0,1fr)_23rem] lg:gap-8">
          <div className="order-2 flex min-w-0 flex-col gap-5 lg:order-1">
            <Filters options={data.filters.options} active={filters} onChange={changeFilters} lang={lang} t={t} />
            <div className={`transition-opacity duration-300 ${pending ? 'opacity-60' : ''}`}>
              <SummaryCard session={session} filters={filters} profile={profile} lang={lang} t={t} />
            </div>

            <Tabs value={tab} onValueChange={(v) => setTab(v as Tab)} className="gap-0">
              <section
                id="board"
                className="dark scroll-mt-20 overflow-hidden rounded-xl bg-background text-foreground shadow-[0_24px_48px_-28px_rgba(11,13,16,0.7)]"
                aria-label={t.board}
              >
                <div className="flex flex-wrap items-center gap-x-5 gap-y-3 px-3 pt-4 pb-3 md:px-5">
                  <h2 className="font-display text-[1.6rem] leading-none font-semibold tracking-[0.02em] uppercase">{t.board}</h2>
                  <TabsList variant="line" className="-mx-1 w-full min-w-0 flex-wrap group-data-[orientation=horizontal]/tabs:h-auto justify-start gap-y-1 sm:w-auto">
                    <TabsTrigger value="all" className="label h-8 flex-none px-2 after:bg-alert">
                      <LayoutList aria-hidden />
                      {t.all}
                      <span className="tnum opacity-60">{data.insights.length}</span>
                    </TabsTrigger>
                    {SECTIONS.filter((s) => counts[s]).map((s) => {
                      const Icon = SECTION_ICON[s]
                      return (
                        <TabsTrigger key={s} value={s} className="label h-8 flex-none px-2 after:bg-alert">
                          <Icon style={{ color: sectionColor(s) }} aria-hidden />
                          {t.sections[s]}
                          <span className="tnum opacity-60">{counts[s]}</span>
                        </TabsTrigger>
                      )
                    })}
                    <TabsTrigger value="columns" className="label h-8 flex-none px-2 after:bg-alert">
                      <Columns3 aria-hidden />
                      {t.columnsTab}
                      <span className="tnum opacity-60">{data.columns.length}</span>
                    </TabsTrigger>
                  </TabsList>
                  <span className="label ml-auto flex items-center gap-2 text-muted-foreground" aria-live="polite">
                    {pending ? (
                      <>
                        <LoaderCircle className="size-3.5 animate-spin" aria-hidden />
                        {t.loadingBoard}
                      </>
                    ) : lit > 0 ? (
                      <Badge className="label rounded-sm bg-alert font-normal text-ink">
                        {t.changedNotice(lit)}
                        {gone > 0 && <span className="opacity-70"> · {t.gone(gone)}</span>}
                      </Badge>
                    ) : gone > 0 ? (
                      t.gone(gone)
                    ) : null}
                  </span>
                </div>
                {data.warnings.map((w) => (
                  <p key={w} className="flex items-start gap-2 border-t bg-muted px-5 py-2.5 text-[13.5px] text-foreground">
                    <AlertTriangle className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                    {w}
                  </p>
                ))}
                <TabsContent value={tab} className="m-0">
                  {tab === 'columns' ? (
                    <ColumnsTable columns={data.columns} lang={lang} t={t} />
                  ) : (
                    <div className={`transition-opacity duration-300 ${pending ? 'opacity-55' : ''}`}>
                      <BoardHeader t={t} />
                      {shown.length > 0 ? (
                        <Board
                          insights={shown}
                          rankOf={rankOf}
                          openId={openId}
                          onToggle={(id) => setOpenId((o) => (o === id ? null : id))}
                          onOpen={openFinding}
                          movement={movement}
                          onNotice={notice}
                          lang={lang}
                          t={t}
                        />
                      ) : (
                        <p className="max-w-[60ch] px-5 py-10 text-[15px] leading-relaxed text-muted-foreground">
                          {data.insights.length === 0 ? t.nothingAtAll : t.nothing}
                        </p>
                      )}
                    </div>
                  )}
                </TabsContent>
              </section>
            </Tabs>
          </div>
          <aside className="order-1 lg:order-2">
            <div className="lg:sticky lg:top-[5.5rem]">
              <Pass data={data} onSection={showSection} onEditProfile={() => setCheckinOpen(true)} lang={lang} t={t} />
            </div>
          </aside>
        </main>
      </div>
      <CheckIn
        open={checkinOpen}
        datasetName={data.dataset.name}
        columns={data.columns}
        initial={profile ? { role: profile.role, goal: profile.goal, focus: profile.focus, question: profile.question } : NO_ANSWERS}
        busy={checkinBusy}
        onSubmit={checkIn}
        onSkip={() => setCheckinOpen(false)}
        t={t}
      />
      {toaster}
    </TooltipProvider>
  )
}
