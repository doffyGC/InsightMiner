import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Line as RLine,
  LineChart,
  ReferenceLine,
  Scatter,
  ScatterChart,
  XAxis,
  YAxis,
} from 'recharts'
import { ChartContainer, ChartTooltip, ChartTooltipContent, type ChartConfig } from '@/components/ui/chart'
import type { ChartData, Insight, Lang } from '../api'
import { formatDate, formatNumber, formatShare } from '../format'
import type { Strings } from '../i18n'
import { sectionColor } from '../sections'

// on the board: the finding's own hue for what it is about, a quiet steel for context,
// and the alert yellow only for a change
const CONTEXT = '#3a4149'
const ALERT = '#FFD400'
const AXIS = '#9AA0A6'
const SURFACE = '#15181C'
const MONO = 'JetBrains Mono Variable, monospace'
const tick = { fill: AXIS, fontSize: 11, fontFamily: MONO }
const axis = { tickLine: false, axisLine: false, tick }
const barCursor = { fill: 'rgba(230,232,235,0.06)' }

interface Props {
  insight: Insight
  lang: Lang
  t: Strings
}

const isDate = (v: unknown): v is string => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}/.test(v)

/** A tooltip line: muted name on the left, the number in mono on the right. */
function Line({ name, value }: { name: string; value: string }) {
  return (
    <span className="flex w-full justify-between gap-6">
      <span className="text-muted-foreground">{name}</span>
      <span className="tnum font-mono font-medium text-foreground">{value}</span>
    </span>
  )
}

function LineView({ chart, color, lang, t }: { chart: ChartData; color: string; lang: Lang; t: Strings }) {
  const rows = chart.rows
  const monthly = rows.length > 1 && isDate(rows[0].period) && rows.length < 60
  const changeAt = chart.marks.change_at as string | undefined
  const before = chart.marks.before as number | undefined
  const after = chart.marks.after as number | undefined
  const config = { value: { label: chart.y_label, color } } satisfies ChartConfig
  return (
    <ChartContainer config={config} className="aspect-auto h-[280px] w-full">
      <AreaChart data={rows} margin={{ top: 22, right: 28, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis
          dataKey="period"
          {...axis}
          minTickGap={48}
          tickFormatter={(v) => (isDate(v) ? formatDate(v, lang, monthly || rows.length > 120) : String(v))}
        />
        <YAxis {...axis} width={52} tickFormatter={(v) => formatNumber(v, lang, true)} />
        <ChartTooltip
          cursor={{ stroke: AXIS, strokeWidth: 1 }}
          content={
            <ChartTooltipContent
              labelFormatter={(_, payload) => {
                const period = payload?.[0]?.payload?.period
                return isDate(period) ? formatDate(period, lang) : String(period ?? '')
              }}
              formatter={(value) => <Line name={chart.y_label} value={formatNumber(Number(value), lang)} />}
            />
          }
        />
        {changeAt && before !== undefined && (
          <ReferenceLine segment={[{ x: rows[0].period ?? undefined, y: before }, { x: changeAt, y: before }]} stroke={AXIS} strokeDasharray="4 3" />
        )}
        {changeAt && after !== undefined && (
          <ReferenceLine segment={[{ x: changeAt, y: after }, { x: rows[rows.length - 1].period ?? undefined, y: after }]} stroke={ALERT} strokeDasharray="4 3" />
        )}
        {changeAt && (
          <ReferenceLine
            x={changeAt}
            stroke={ALERT}
            label={{ value: `${t.changeAt} · ${formatDate(changeAt, lang)}`, fill: ALERT, fontSize: 11, position: 'insideTopLeft', fontFamily: MONO }}
          />
        )}
        <Area
          type="monotone"
          dataKey="value"
          stroke="var(--color-value)"
          strokeWidth={2}
          fill="var(--color-value)"
          fillOpacity={0.1}
          activeDot={{ r: 4, fill: color, stroke: SURFACE, strokeWidth: 2 }}
          isAnimationActive={false}
        />
      </AreaChart>
    </ChartContainer>
  )
}

function BarView({ insight, chart, color, lang }: { insight: Insight; chart: ChartData; color: string; lang: Lang }) {
  const config = { value: { label: chart.y_label, color } } satisfies ChartConfig
  const tooltip = (
    <ChartTooltip
      cursor={barCursor}
      content={
        <ChartTooltipContent
          labelFormatter={(_, payload) => String(payload?.[0]?.payload?.[chart.x] ?? '')}
          formatter={(value, _, item) => (
            <span className="flex w-full flex-col gap-0.5">
              <Line name={chart.y_label} value={formatNumber(Number(value), lang)} />
              {item.payload.rows !== undefined && <Line name="n" value={formatNumber(item.payload.rows, lang)} />}
            </span>
          )}
        />
      }
    />
  )
  if (chart.x === 'group') {
    // the two groups the finding compares in its hue, the rest as context
    const lead = new Set([insight.facts.high, insight.facts.low])
    return (
      <ChartContainer config={config} className="aspect-auto w-full" style={{ height: Math.max(220, chart.rows.length * 34 + 24) }}>
        <BarChart data={chart.rows} layout="vertical" margin={{ top: 0, right: 64, bottom: 0, left: 0 }} barCategoryGap={6}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="group" {...axis} width={118} interval={0} />
          {tooltip}
          <Bar dataKey="value" maxBarSize={24} radius={[0, 4, 4, 0]} isAnimationActive={false}>
            {chart.rows.map((row, n) => (
              <Cell key={n} fill={lead.has(row.group) ? color : CONTEXT} />
            ))}
            <LabelList
              dataKey="value"
              position="right"
              fill={AXIS}
              fontSize={11}
              fontFamily={MONO}
              formatter={(v) => formatNumber(Number(v), lang)}
            />
          </Bar>
        </BarChart>
      </ChartContainer>
    )
  }
  const peak = chart.rows.reduce((best, row, n) => (Number(row.value) > Number(chart.rows[best].value) ? n : best), 0)
  return (
    <ChartContainer config={config} className="aspect-auto h-[260px] w-full">
      <BarChart data={chart.rows} margin={{ top: 20, right: 8, bottom: 0, left: 0 }} barCategoryGap={3}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey={chart.x} {...axis} interval={chart.rows.length > 12 ? 2 : 0} />
        <YAxis {...axis} width={52} tickFormatter={(v) => formatNumber(v, lang, true)} />
        {tooltip}
        <Bar dataKey="value" maxBarSize={28} radius={[4, 4, 0, 0]} isAnimationActive={false}>
          {chart.rows.map((_, n) => (
            <Cell key={n} fill={n === peak ? color : CONTEXT} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}

function HistogramView({ chart, color, lang, t }: { chart: ChartData; color: string; lang: Lang; t: Strings }) {
  const config = { count: { label: t.chartRows, color } } satisfies ChartConfig
  const last = chart.rows.length - 1
  return (
    <ChartContainer config={config} className="aspect-auto h-[260px] w-full">
      <BarChart data={chart.rows} margin={{ top: 20, right: 8, bottom: 0, left: 0 }} barCategoryGap={1}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="from" {...axis} minTickGap={32} tickFormatter={(v) => formatNumber(v, lang, true)} />
        <YAxis {...axis} width={52} scale="sqrt" tickFormatter={(v) => formatNumber(v, lang, true)} />
        <ChartTooltip
          cursor={barCursor}
          content={
            <ChartTooltipContent
              labelFormatter={(_, payload) => {
                const row = payload?.[0]?.payload
                return row ? `${formatNumber(row.from, lang)} – ${formatNumber(row.to, lang)}` : ''
              }}
              formatter={(value) => <Line name={t.chartRows} value={formatNumber(Number(value), lang)} />}
            />
          }
        />
        <Bar dataKey="count" radius={[2, 2, 0, 0]} isAnimationActive={false} minPointSize={2}>
          {/* the tails, where the extreme values live, in the finding's hue */}
          {chart.rows.map((row, n) => (
            <Cell key={n} fill={n === 0 || n === last || Number(row.count) < 5 ? color : CONTEXT} />
          ))}
        </Bar>
      </BarChart>
    </ChartContainer>
  )
}

function ScatterView({ chart, color, lang }: { chart: ChartData; color: string; lang: Lang }) {
  const config = { y: { label: chart.y_label, color } } satisfies ChartConfig
  return (
    <ChartContainer config={config} className="aspect-auto h-[300px] w-full">
      <ScatterChart margin={{ top: 12, right: 16, bottom: 18, left: 0 }}>
        <CartesianGrid />
        <XAxis
          type="number"
          dataKey="x"
          {...axis}
          domain={['auto', 'auto']}
          tickFormatter={(v) => formatNumber(v, lang, true)}
          label={{ value: chart.x_label, position: 'insideBottom', offset: -12, fill: AXIS, fontSize: 11 }}
        />
        <YAxis type="number" dataKey="y" {...axis} width={52} domain={['auto', 'auto']} tickFormatter={(v) => formatNumber(v, lang, true)} />
        <ChartTooltip
          cursor={false}
          content={
            <ChartTooltipContent
              hideLabel
              formatter={(_, __, item) => (
                <span className="flex w-full flex-col gap-0.5">
                  <Line name={chart.x_label} value={formatNumber(item.payload.x, lang)} />
                  <Line name={chart.y_label} value={formatNumber(item.payload.y, lang)} />
                </span>
              )}
            />
          }
        />
        <Scatter data={chart.rows} fill={color} fillOpacity={0.55} stroke={SURFACE} strokeWidth={1} isAnimationActive={false} />
      </ScatterChart>
    </ChartContainer>
  )
}

function HeatmapView({ insight, chart, color, lang }: { insight: Insight; chart: ChartData; color: string; lang: Lang }) {
  const xs = [...new Set(chart.rows.map((r) => String(r.x)))]
  const ys = [...new Set(chart.rows.map((r) => String(r.y)))]
  const value = new Map(chart.rows.map((r) => [`${r.x}\u0000${r.y}`, Number(r.value)]))
  const max = Math.max(...chart.rows.map((r) => Number(r.value)), 0.0001)
  const lead = (x: string, y: string) => x === String(insight.facts.row) && y === String(insight.facts.col)
  return (
    <div className="overflow-x-auto">
      <div className="grid min-w-max gap-[3px]" style={{ gridTemplateColumns: `minmax(96px,auto) repeat(${ys.length}, minmax(68px,1fr))` }}>
        <span className="label self-end pb-1 text-muted-foreground">
          {chart.x_label} \ {chart.y_label}
        </span>
        {ys.map((y) => (
          <span key={y} className="label truncate self-end pb-1 text-center text-muted-foreground" title={y}>
            {y}
          </span>
        ))}
        {xs.map((x) => (
          <div key={x} className="contents">
            <span className="truncate self-center pr-2 font-mono text-[12px] text-muted-foreground" title={x}>
              {x}
            </span>
            {ys.map((y) => {
              const v = value.get(`${x}\u0000${y}`) ?? 0
              const strength = v / max
              return (
                <div
                  key={y}
                  className="tnum flex h-10 items-center justify-center rounded-sm font-mono text-[12px]"
                  // one hue, from the board surface to the finding's color
                  style={{
                    background: `color-mix(in oklab, ${color} ${Math.round(8 + strength * 82)}%, ${SURFACE})`,
                    color: strength > 0.6 ? '#0B0D10' : '#E6E8EB',
                    outline: lead(x, y) ? `2px solid ${ALERT}` : undefined,
                    outlineOffset: -2,
                  }}
                  title={`${x} · ${y}: ${formatShare(v, lang)}`}
                >
                  {formatShare(v, lang)}
                </div>
              )
            })}
          </div>
        ))}
      </div>
    </div>
  )
}

function ParetoView({ chart, color, lang, t }: { chart: ChartData; color: string; lang: Lang; t: Strings }) {
  const rows = chart.rows.slice(0, 40)
  const cut = rows.findIndex((r) => Number(r.cumulative_share) >= 0.5)
  const config = { value: { label: chart.y_label, color } } satisfies ChartConfig
  return (
    <ChartContainer config={config} className="aspect-auto h-[260px] w-full">
      <BarChart data={rows} margin={{ top: 20, right: 8, bottom: 0, left: 0 }} barCategoryGap={2}>
        <CartesianGrid vertical={false} />
        <XAxis dataKey="entity" {...axis} interval="preserveStartEnd" minTickGap={24} />
        <YAxis {...axis} width={52} tickFormatter={(v) => formatNumber(v, lang, true)} />
        <ChartTooltip
          cursor={barCursor}
          content={
            <ChartTooltipContent
              labelFormatter={(_, payload) => String(payload?.[0]?.payload?.entity ?? '')}
              formatter={(value, _, item) => (
                <span className="flex w-full flex-col gap-0.5">
                  <Line name={chart.y_label} value={formatNumber(Number(value), lang)} />
                  <Line name={t.cumulative} value={formatShare(item.payload.cumulative_share, lang)} />
                </span>
              )}
            />
          }
        />
        <Bar dataKey="value" maxBarSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false}>
          {rows.map((_, n) => (
            <Cell key={n} fill={cut < 0 || n <= cut ? color : CONTEXT} />
          ))}
        </Bar>
        {cut >= 0 && (
          <ReferenceLine
            x={String(rows[cut].entity)}
            stroke={AXIS}
            strokeDasharray="4 3"
            label={{ value: t.halfTotal, fill: AXIS, fontSize: 11, position: 'insideTopRight', fontFamily: MONO }}
          />
        )}
      </BarChart>
    </ChartContainer>
  )
}

export function Chart({ insight, lang, t }: Props) {
  const chart = insight.chart
  if (!chart || chart.rows.length === 0) return null
  const color = sectionColor(insight.section)
  return (
    <figure className="w-full" aria-label={chart.y_label}>
      {chart.kind !== 'heatmap' && <figcaption className="label mb-3 text-muted-foreground">{chart.y_label}</figcaption>}
      {chart.kind === 'line' && <LineView chart={chart} color={color} lang={lang} t={t} />}
      {chart.kind === 'bar' && <BarView insight={insight} chart={chart} color={color} lang={lang} />}
      {chart.kind === 'histogram' && <HistogramView chart={chart} color={color} lang={lang} t={t} />}
      {chart.kind === 'scatter' && <ScatterView chart={chart} color={color} lang={lang} />}
      {chart.kind === 'heatmap' && <HeatmapView insight={insight} chart={chart} color={color} lang={lang} />}
      {chart.kind === 'pareto' && <ParetoView chart={chart} color={color} lang={lang} t={t} />}
    </figure>
  )
}

/** A KPI's evolution: a thin ink line with no axes (a line, so it need not start at zero); hovering gives the numbers. */
export function Sparkline({ series, lang, label }: { series: { period: string; value: number }[]; lang: Lang; label: string }) {
  const config = { value: { label, color: 'var(--foreground)' } } satisfies ChartConfig
  return (
    <ChartContainer config={config} className="aspect-auto h-8 w-full">
      <LineChart data={series} margin={{ top: 3, right: 3, bottom: 3, left: 3 }}>
        <YAxis hide domain={['dataMin', 'dataMax']} />
        <XAxis dataKey="period" hide />
        <ChartTooltip
          cursor={{ stroke: AXIS, strokeWidth: 1 }}
          content={
            <ChartTooltipContent
              hideIndicator
              labelFormatter={(_, payload) => formatDate(String(payload?.[0]?.payload?.period ?? ''), lang)}
              formatter={(value) => <span className="tnum font-mono font-medium">{formatNumber(Number(value), lang)}</span>}
            />
          }
        />
        <RLine type="monotone" dataKey="value" stroke="var(--color-value)" strokeWidth={1.25} dot={false} activeDot={{ r: 2.5, strokeWidth: 0 }} isAnimationActive={false} />
      </LineChart>
    </ChartContainer>
  )
}
