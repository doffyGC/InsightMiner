import { AlertTriangle, GitCompareArrows, Layers, ShieldCheck, TrendingUp, type LucideIcon } from 'lucide-react'
import type { Section } from './api'

/** Each kind of finding has a hue (validated as a set) and always travels with its icon and name. */
export const SECTIONS: Section[] = ['time', 'segments', 'relations', 'anomalies', 'quality']

export const SECTION_ICON: Record<Section, LucideIcon> = {
  time: TrendingUp,
  segments: Layers,
  relations: GitCompareArrows,
  anomalies: AlertTriangle,
  quality: ShieldCheck,
}

export const sectionColor = (section: Section) => `var(--section-${section})`
