import { Badge } from '@/components/ui/badge'
import { Progress } from '@/components/ui/progress'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import type { Column, Lang } from '../api'
import { formatFact, formatShare } from '../format'
import type { Strings } from '../i18n'

export function ColumnsTable({ columns, lang, t }: { columns: Column[]; lang: Lang; t: Strings }) {
  return (
    <Table className="min-w-[680px]">
      <TableHeader>
        <TableRow className="label bg-muted text-muted-foreground hover:bg-muted">
          <TableHead className="pl-5 font-normal">{t.columns}</TableHead>
          <TableHead className="font-normal">{t.role}</TableHead>
          <TableHead className="font-normal">{t.aggregation}</TableHead>
          <TableHead className="font-normal">{t.missing}</TableHead>
          <TableHead className="text-right font-normal">{t.distinct}</TableHead>
          <TableHead className="pr-5 font-normal">{t.example}</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {columns.map((c) => (
          <TableRow key={c.name} className="text-[14px]">
            <TableCell className="py-3 pl-5 font-mono text-[13px] text-foreground" title={c.description || undefined}>
              {c.name}
            </TableCell>
            <TableCell>
              <Badge variant={c.role === 'measure' || c.role === 'time' ? 'default' : 'secondary'} className="rounded-sm px-1.5 text-[11.5px] font-medium">
                {t.roles[c.role] ?? c.role}
              </Badge>
            </TableCell>
            <TableCell className="label text-muted-foreground">{c.aggregation ? (t.aggs[c.aggregation] ?? c.aggregation) : '—'}</TableCell>
            <TableCell>
              {c.missing > 0 ? (
                <span className="flex items-center gap-2">
                  <Progress
                    value={Math.max(3, c.missing * 100)}
                    className="h-1 w-14 bg-secondary"
                    indicatorClassName={c.missing > 0.05 ? 'bg-foreground' : 'bg-foreground/50'}
                  />
                  <span className={`tnum font-mono text-[13px] ${c.missing > 0.05 ? 'font-semibold text-foreground' : 'text-muted-foreground'}`}>{formatShare(c.missing, lang)}</span>
                </span>
              ) : (
                <span className="text-muted-foreground">—</span>
              )}
            </TableCell>
            <TableCell className="tnum text-right font-mono text-[13px]">{formatFact(c.distinct, lang)}</TableCell>
            <TableCell className="max-w-[16rem] truncate pr-5 font-mono text-[12.5px] text-muted-foreground" title={String(c.example ?? '')}>
              {formatFact(c.example, lang)}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}
