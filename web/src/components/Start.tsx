import {
  ArrowRight,
  Cpu,
  Database,
  LoaderCircle,
  MessageSquare,
  Receipt,
  ShieldCheck,
  ShoppingCart,
  Shuffle,
  Stethoscope,
  Truck,
  Upload,
  Users,
  type LucideIcon,
} from 'lucide-react'
import { useRef, useState } from 'react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import type { Lang, Sample } from '../api'
import { formatNumber } from '../format'
import type { Strings } from '../i18n'
import { Perforation } from './Perforation'

const ICONS: Record<string, LucideIcon> = {
  'shopping-cart': ShoppingCart,
  stethoscope: Stethoscope,
  cpu: Cpu,
  users: Users,
  'message-square': MessageSquare,
  truck: Truck,
  receipt: Receipt,
  shuffle: Shuffle,
}

interface Props {
  samples: Sample[]
  busy: string | null // sample key, "upload", or null
  onSample: (key: string) => void
  onFile: (file: File) => void
  lang: Lang
  t: Strings
}

export function Start({ samples, busy, onSample, onFile, lang, t }: Props) {
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  return (
    <main className="mx-auto grid w-full max-w-[1440px] gap-10 px-4 pt-10 pb-16 md:px-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.35fr)] lg:gap-14 lg:pt-16">
      <section className="flex flex-col">
        <h1 className="font-display text-[clamp(2.8rem,6vw,5.25rem)] leading-[0.92] font-semibold tracking-[0.005em] text-balance uppercase">
          {t.tagline}
        </h1>
        <p className="mt-6 max-w-[56ch] text-[16px] leading-relaxed text-foreground/80">{t.intro}</p>
        <p className="mt-6 flex max-w-[56ch] items-start gap-2 border-t pt-4 text-[13px] leading-snug text-muted-foreground">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-foreground" aria-hidden />
          {t.benchmark}
        </p>

        <Card
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            const file = e.dataTransfer.files[0]
            if (file) onFile(file)
          }}
          className={`relative mt-10 gap-0 py-0 shadow-[0_18px_40px_-18px_rgba(11,13,16,0.35)] transition-[outline-color,background-color] ${
            dragging ? 'bg-alert/10 outline-2 outline-alert outline-dashed' : 'outline-2 outline-transparent'
          }`}
        >
          <div className="flex items-start gap-4 px-6 pt-5 pb-5">
            <span className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Upload className="size-5" aria-hidden />
            </span>
            <div className="min-w-0">
              <p className="flex items-center gap-2 font-medium">
                {dragging ? t.dropHere : t.uploadTitle}
                <Badge variant="outline" className="label rounded-sm px-1.5 font-normal">
                  CSV · XLSX · PARQUET · JSON
                </Badge>
              </p>
              <p className="mt-1 text-[14px] leading-relaxed text-muted-foreground">{t.uploadHint}</p>
            </div>
          </div>
          <Perforation />
          <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-4">
            <p className="text-[12.5px] text-muted-foreground">{t.uploadLocal}</p>
            <Button onClick={() => input.current?.click()} disabled={busy !== null} className="label h-10 px-4">
              {busy === 'upload' ? <LoaderCircle className="animate-spin" aria-hidden /> : <Upload aria-hidden />}
              {busy === 'upload' ? t.opening : t.uploadButton}
            </Button>
            <input
              ref={input}
              type="file"
              accept=".csv,.tsv,.txt,.xlsx,.xlsm,.parquet,.pq,.json,.jsonl,.ndjson"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) onFile(file)
                e.target.value = ''
              }}
            />
          </div>
        </Card>
      </section>

      <section className="dark rounded-xl bg-background p-3 text-foreground md:p-4" aria-labelledby="samples-title">
        <div className="flex items-center justify-between px-2 pt-1 pb-3">
          <h2 id="samples-title" className="font-display text-[1.6rem] leading-none font-semibold tracking-[0.02em] uppercase">
            {t.samplesTitle}
          </h2>
          <Badge variant="secondary" className="tnum rounded-sm font-mono">
            {samples.length}
          </Badge>
        </div>
        <ol className="grid gap-2.5 sm:grid-cols-2">
          {samples.length === 0 &&
            Array.from({ length: 6 }, (_, n) => (
              <li key={n}>
                <Skeleton className="h-[8.5rem] rounded-lg" />
              </li>
            ))}
          {samples.map((s) => {
            const Icon = ICONS[s.icon] ?? Database
            const mine = busy === s.key
            return (
              <li key={s.key}>
                <button
                  type="button"
                  onClick={() => onSample(s.key)}
                  disabled={busy !== null}
                  className={`group flex h-full w-full flex-col gap-3 rounded-lg border bg-card p-4 text-left transition-[border-color,background-color,transform] hover:-translate-y-px hover:border-alert/70 hover:bg-accent/60 disabled:cursor-wait disabled:hover:translate-y-0 ${
                    mine ? 'border-alert' : ''
                  }`}
                >
                  <span className="flex items-start gap-3">
                    <span
                      className={`flex size-9 shrink-0 items-center justify-center rounded-md transition-colors ${
                        mine ? 'bg-alert text-ink' : 'bg-secondary text-foreground group-hover:bg-alert group-hover:text-ink'
                      }`}
                    >
                      {mine ? <LoaderCircle className="size-4.5 animate-spin" aria-hidden /> : <Icon className="size-4.5" aria-hidden />}
                    </span>
                    <span className="min-w-0">
                      <span className="block text-[15.5px] leading-snug font-medium">{s.name}</span>
                      <span className="mt-1 line-clamp-2 block text-[13px] leading-snug text-muted-foreground">{s.about}</span>
                    </span>
                  </span>
                  <span className="mt-auto flex items-center gap-1.5">
                    <Badge variant="secondary" className="tnum rounded-sm px-1.5 font-mono text-[11px] font-normal">
                      {formatNumber(s.rows, lang, true)} {t.rowsShort}
                    </Badge>
                    <Badge variant="secondary" className="tnum rounded-sm px-1.5 font-mono text-[11px] font-normal">
                      {s.columns} {t.columnsShort}
                    </Badge>
                    <span className={`label ml-auto flex items-center gap-1 ${mine ? 'text-alert' : 'text-muted-foreground group-hover:text-alert'}`}>
                      {mine ? t.opening : t.open}
                      {!mine && <ArrowRight className="size-3.5 transition-transform group-hover:translate-x-0.5" aria-hidden />}
                    </span>
                  </span>
                </button>
              </li>
            )
          })}
        </ol>
      </section>
    </main>
  )
}
