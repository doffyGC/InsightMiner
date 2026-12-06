import { Check, ChevronDown, ListFilter, X } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Command, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from '@/components/ui/command'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import type { FilterOption, Filters as FilterState, Lang } from '../api'
import { formatNumber } from '../format'
import type { Strings } from '../i18n'

function FilterControl({
  option,
  selected,
  onChange,
  lang,
  t,
}: {
  option: FilterOption
  selected: string[]
  onChange: (values: string[]) => void
  lang: Lang
  t: Strings
}) {
  const active = selected.length > 0
  const toggle = (value: string) => onChange(selected.includes(value) ? selected.filter((v) => v !== value) : [...selected, value])
  const max = Math.max(...option.values.map((v) => v.rows), 1)
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="sm"
          className={`h-8 max-w-[16rem] gap-2 rounded-md px-2.5 font-mono text-[12px] font-normal shadow-none ${
            active ? 'border-alert bg-alert text-ink hover:bg-alert/85 hover:text-ink' : 'bg-card'
          }`}
        >
          <span className="uppercase opacity-70">{option.column}</span>
          {active ? (
            selected.length === 1 ? (
              <span className="truncate font-medium">{selected[0]}</span>
            ) : (
              <Badge className="h-4.5 rounded-sm bg-ink px-1.5 font-mono text-[11px] text-alert">{selected.length}</Badge>
            )
          ) : (
            <span className="text-muted-foreground">{t.allValues}</span>
          )}
          <ChevronDown className="size-3.5 opacity-60" aria-hidden />
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-72 p-0" align="start">
        <Command>
          {option.values.length > 8 && <CommandInput placeholder={t.search} />}
          <CommandList>
            <CommandEmpty>{t.noValue}</CommandEmpty>
            <CommandGroup heading={option.column}>
              {option.values.map(({ value, rows }) => {
                const on = selected.includes(value)
                return (
                  <CommandItem key={value} value={value} onSelect={() => toggle(value)} className="gap-2.5">
                    <span
                      className={`flex size-4 shrink-0 items-center justify-center rounded-[4px] border ${
                        on ? 'border-primary bg-primary text-alert' : 'border-input'
                      }`}
                    >
                      {on && <Check className="size-3 text-alert" strokeWidth={3} aria-hidden />}
                    </span>
                    <span className="min-w-0 flex-1 truncate">{value}</span>
                    {/* how much of the data each value holds, before choosing it */}
                    <span className="h-1 w-10 overflow-hidden rounded-full bg-muted" aria-hidden>
                      <span className="block h-full bg-foreground/40" style={{ width: `${(rows / max) * 100}%` }} />
                    </span>
                    <span className="tnum w-12 text-right font-mono text-[11px] text-muted-foreground">{formatNumber(rows, lang, true)}</span>
                  </CommandItem>
                )
              })}
            </CommandGroup>
          </CommandList>
          {active && (
            <div className="flex items-center justify-between border-t px-3 py-2">
              <span className="label text-muted-foreground">{t.selected(selected.length)}</span>
              <Button variant="ghost" size="sm" className="label h-7 px-2" onClick={() => onChange([])}>
                <X aria-hidden />
                {t.clear}
              </Button>
            </div>
          )}
        </Command>
      </PopoverContent>
    </Popover>
  )
}

export function Filters({
  options,
  active,
  onChange,
  lang,
  t,
}: {
  options: FilterOption[]
  active: FilterState
  onChange: (filters: FilterState) => void
  lang: Lang
  t: Strings
}) {
  if (options.length === 0) return null
  const any = Object.values(active).some((v) => v.length)
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="label mr-1 flex items-center gap-1.5 text-muted-foreground">
        <ListFilter className="size-3.5" aria-hidden />
        {t.filters}
      </span>
      {options.map((option) => (
        <FilterControl
          key={option.column}
          option={option}
          selected={active[option.column] ?? []}
          onChange={(values) => onChange({ ...active, [option.column]: values })}
          lang={lang}
          t={t}
        />
      ))}
      {any && (
        <Button variant="ghost" size="sm" className="label h-8 px-2 text-muted-foreground" onClick={() => onChange({})}>
          <X aria-hidden />
          {t.clear}
        </Button>
      )}
    </div>
  )
}
