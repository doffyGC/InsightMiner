---
name: InsightMiner
description: Any CSV becomes a ranked board of findings you can check.
colors:
  alert: "#ffd400"
  time: "#257de0"
  segments: "#f47230"
  relations: "#00b894"
  anomalies: "#6a4ce2"
  quality: "#ee7fac"
  time-board: "#338ced"
  segments-board: "#e76624"
  relations-board: "#00a888"
  anomalies-board: "#9887ef"
  quality-board: "#e24d8b"
  ink: "#0b0d10"
  paper: "#ecedef"
  surface: "#ffffff"
  panel: "#e6e8eb"
  muted-ink: "#5d636a"
  rule: "#d5d8dc"
  input-rule: "#c9cdd2"
  steel: "#6b7178"
  board-card: "#15181c"
  slate: "#1c2127"
  slate-2: "#262c33"
  board-input: "#343b44"
  board-lit: "#20242a"
  chart-context: "#3a4149"
  fog: "#9aa0a6"
  danger: "#d93036"
  danger-board: "#eb6263"
typography:
  display:
    fontFamily: "Barlow Condensed, Inter Variable, sans-serif"
    fontSize: "clamp(2.8rem, 6vw, 5.25rem)"
    fontWeight: 600
    lineHeight: 0.92
    letterSpacing: "0.005em"
  headline:
    fontFamily: "Barlow Condensed, Inter Variable, sans-serif"
    fontSize: "2.3rem"
    fontWeight: 600
    lineHeight: 0.95
    letterSpacing: "0.01em"
  figure:
    fontFamily: "Barlow Condensed, Inter Variable, sans-serif"
    fontSize: "2.25rem"
    fontWeight: 600
    lineHeight: 1
    fontFeature: "\"tnum\" 1"
  title:
    fontFamily: "Barlow Condensed, Inter Variable, sans-serif"
    fontSize: "1.6rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.02em"
  row:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 500
    lineHeight: 1.375
  prose:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.7
  body:
    fontFamily: "Inter Variable, ui-sans-serif, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.625
  data:
    fontFamily: "JetBrains Mono Variable, ui-monospace, monospace"
    fontSize: "13.5px"
    fontWeight: 400
    lineHeight: 1.4
    fontFeature: "\"tnum\" 1"
  label:
    fontFamily: "JetBrains Mono Variable, ui-monospace, monospace"
    fontSize: "0.6875rem"
    fontWeight: 400
    lineHeight: "1rem"
    letterSpacing: "0.08em"
rounded:
  sm: "4px"
  md: "6px"
  lg: "8px"
  xl: "10px"
  full: "9999px"
spacing:
  gutter-sm: "16px"
  gutter: "40px"
  stack: "20px"
  column-gap: "32px"
  board-x: "20px"
  board-row-y: "14px"
  pass-cell-x: "24px"
  pass-cell-y: "16px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 16px"
    height: "40px"
  button-ghost:
    textColor: "{colors.muted-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "0 8px"
    height: "28px"
  filter-trigger:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.data}"
    rounded: "{rounded.md}"
    padding: "0 10px"
    height: "32px"
  filter-trigger-active:
    backgroundColor: "{colors.alert}"
    textColor: "{colors.ink}"
  board-tab:
    textColor: "{colors.fog}"
    typography: "{typography.label}"
    padding: "0 8px"
    height: "32px"
  board-tab-active:
    textColor: "{colors.panel}"
  lang-toggle-active:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.surface}"
    typography: "{typography.label}"
    height: "32px"
    width: "40px"
  board:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.panel}"
    rounded: "{rounded.xl}"
  board-header:
    backgroundColor: "{colors.slate}"
    textColor: "{colors.fog}"
    typography: "{typography.label}"
    padding: "10px 20px"
  board-row:
    textColor: "{colors.panel}"
    typography: "{typography.row}"
    padding: "14px 20px"
  board-row-lit:
    backgroundColor: "{colors.board-lit}"
  kind-badge:
    textColor: "{colors.panel}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
  column-badge:
    backgroundColor: "{colors.slate-2}"
    textColor: "{colors.panel}"
    rounded: "{rounded.sm}"
    padding: "2px 6px"
  pass:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.xl}"
    padding: "20px 24px"
  summary-card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    typography: "{typography.prose}"
    rounded: "{rounded.xl}"
    padding: "20px 28px"
  sample-tile:
    backgroundColor: "{colors.board-card}"
    textColor: "{colors.panel}"
    rounded: "{rounded.lg}"
    padding: "16px"
  fact-tile:
    textColor: "{colors.panel}"
    typography: "{typography.data}"
    rounded: "{rounded.md}"
    padding: "8px 10px"
  code-well:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.panel}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
---

# Design System: InsightMiner

## Overview

**Creative North Star: "The Departures Board"**

InsightMiner is a boarding pass and a live gate board set on a light paper ground. The board is an ink panel where every finding is a ranked row: rank, kind, the finding in plain words, its columns, and a relevance bar. The pass is a white paper ticket beside it that says what the dataset is: name at display scale, rows, columns, up to four KPI cells with sparklines, how the findings split by kind, and the column scan code, all divided by dashed perforations with punched notches. Above the board, a summary card reads the whole board in prose. Change and current selection are the only things that get yellow; when a filter reranks the board, the rows that moved stay lit until noticed.

Components are shadcn/ui (new-york, Radix) themed by two scopes rather than two modes: `:root` is the paper scope (ticket, summary, filters, header), and `.dark` is the board scope, applied only to the board section and the start-screen samples panel. The page is always light; the dark is an object on it. Each kind of finding carries a hue, but a hue never travels alone: it always comes with its lucide icon and its name.

Density is operational: hairline rules, small radii, monospace uppercase labels, tabular figures in every number, and a condensed grotesk reserved for things read from across the room. No sidebar, no card grid, no chart per tile; a chart lives inside an expanded row next to the computed evidence and the pandas expression that reproduces it. No gradients, no glow.

**Key Characteristics:**
- Ink board on paper ground; one alert yellow for change, current selection, active filters and the board's focus ring.
- Five validated section hues, light and board steps, always paired with icon and label.
- Barlow Condensed 600 uppercase for display figures; Inter for reading; JetBrains Mono for labels and data.
- Tabular figures everywhere; ranks zero-padded (01, 02).
- Small radii (4 to 10px); full curves only for notches, progress tracks and the distribution bar.
- Motion is the board flipping: rows slide to their new rank, lit rows hold until noticed.

## Colors

A cold, nearly achromatic transit palette with one signal yellow and a five-hue set that names kinds of findings.

### Primary
- **Signal Yellow** (alert): lit rows (1px inset ring at 80%), rank of a lit or open row, the "moved" badge and NEW tag, active filter triggers and the pass's active-filter strip, the active tab underline, the board's focus ring and row focus outline, the opening sample tile, the upload drop target, the change-point line and after-level in charts, the lead heatmap cell outline, text selection, the check inside a selected filter option.

### Secondary (section hues)
- **Time Blue** (time / time-board), **Segment Orange** (segments / segments-board), **Relation Green** (relations / relations-board), **Anomaly Violet** (anomalies / anomalies-board), **Quality Pink** (quality / quality-board). The light steps live in the paper scope (pass distribution bar and legend); the board steps replace them inside `.dark`. Used for tab icons, kind badges (14% fill, 45% border, hue icon, foreground text), relevance progress fill, chart lead marks, and the pass distribution bar. Validated as a set for color-vision deficiency.

### Neutral
- **Board Ink** (ink): the board and samples panel ground, primary buttons, active language toggle, paper-scope focus ring, text on paper.
- **Paper** (paper): page ground and the color of the punched notches, so they read as holes.
- **Ticket White** (surface): the pass, summary card, upload card, filter triggers, popovers, toasts.
- **Board White** (panel): text on the board; secondary and muted fills on paper (row dividers inside the pass use the rule color).
- **Muted Ink** (muted-ink): secondary text and labels on paper.
- **Rule** (rule) / **Input Rule** (input-rule): hairlines and control borders on paper.
- **Steel** (steel): the 1px underline under key facts in the summary, scrollbar thumb, scan-code hover.
- **Board Card** (board-card): sample tiles and popovers inside the board scope; the heatmap's empty end.
- **Slate** (slate): board column header strip, fact tiles (at 50%), warning strips.
- **Slate Rule** (slate-2): board hairlines, column badges, progress tracks, row hover (60%) and open (40%) tints.
- **Lit Row** (board-lit): background of a moved or new row, always with the yellow ring.
- **Chart Context** (chart-context): every chart mark that is not the finding.
- **Fog** (fog): secondary text on the board, chart ticks and labels, perforation dashes.
- **Danger** (danger / danger-board): the unverified-number warning in the summary (40% border, 5% fill, icon).

### Named Rules
**The One Signal Rule.** Yellow means "this changed" or "this is selected". If a yellow element does not mark change, current or about-to-be-chosen selection, an active filter or focus on the board, it is wrong. Warnings are not yellow.

**The Hue Travels With Its Name Rule.** A section hue never appears without that section's icon and label nearby. A bar, badge or chart mark in a hue must be readable without seeing color.

**The Finding Hue Rule.** In a chart, the marks the finding is about take its section hue; everything else is chart context steel. Yellow appears only for a change point. Fills are flat (area at 10%, scatter at 55%); never gradients.

## Typography

**Display Font:** Barlow Condensed 600 (with Inter Variable, sans-serif)
**Body Font:** Inter Variable (with ui-sans-serif, system-ui)
**Label/Mono Font:** JetBrains Mono Variable (with ui-monospace)

**Character:** A departures-board grotesk for big figures over a quiet humanist sans for sentences, with every label and number in a monospace that lines up like a printed timetable. All three are self-hosted through fontsource.

### Hierarchy
- **Display** (600, clamp(2.8rem, 6vw, 5.25rem), 0.92, uppercase, balanced): the start-screen tagline only.
- **Headline** (600, 2.3rem, 0.95, uppercase, max two lines): the dataset name on the pass.
- **Figure** (600, 2.25rem, 1, tabular): rows and columns cells; KPI cells at 1.9rem. Units and "of N" sit beside it in 12px Inter muted.
- **Title** (600, 1.6rem, 1, 0.02em, uppercase): board, samples and summary titles (summary 1.55rem); the wordmark at 1.45rem with 0.14em tracking.
- **Row** (Inter 500, 15px mobile / 16px desktop, 1.375): finding headlines; sample names at 15.5px.
- **Prose** (Inter 400, 16px, 1.7, max 64ch): the summary. Key facts are semibold with a 1px steel underline, 3px offset. The lead paragraph clamps at five lines behind a "read full" disclosure.
- **Body** (Inter 400, 15px, 1.625, max 56 to 60ch): intro, finding sentence, empty states. Secondary lines 12.5 to 13.5px.
- **Data** (JetBrains Mono, 11 to 15px, tabular): ranks (15px), relevance (14px medium), fact values (13.5px), column names and badges (11 to 13px), the pandas expression (12.5px).
- **Label** (JetBrains Mono, 11px, 0.08em, uppercase): field labels, tabs, column headers, button text, the source badge.

### Named Rules
**The Timetable Rule.** Every number is tabular and set in mono or the condensed display. Ranks are two digits, zero-padded.

**The Shouting Is For Figures Rule.** The condensed uppercase display is for names, titles and figures read at a glance, never for sentences or buttons.

## Layout

A 1440px max container with 16px gutters on mobile and 40px from 768px, under a 64px header. The start screen is two columns from 1024px (copy and upload card at 1fr, samples panel at 1.35fr, 56px gap); sample tiles are a two-column grid from 640px with 10px gaps. The dashboard is a flexible column (filters, summary card, board, stacked 20px apart) plus a fixed 23rem pass column at a 32px gap; the pass is sticky 5.5rem from the top. Below 1024px the pass comes first.

Board rows share one grid with the header: rank 3.75rem, kind 9rem, finding flexible, columns 12rem (from 1280px), relevance 8.5rem. On mobile it collapses to rank (3rem), finding with a compact kind badge beneath, and relevance (4.75rem). An expanded row indents to the finding column and splits 1.6fr chart to 1fr evidence from 1024px. Inside the pass, figure cells are a two-column grid at 24 by 16px with 1px dividers; an odd last KPI spans both columns. Elsewhere spacing runs on Tailwind's 4px step.

## Elevation & Depth

Hybrid and literal: objects lying on the paper ground cast one soft, low shadow; nothing inside the board casts. Depth inside the board comes from tone alone (ink, slate header, slate-2 tints, board-card tiles).

### Shadow Vocabulary
- **Ticket lift** (`box-shadow: 0 18px 40px -18px rgba(11,13,16,0.35)`): the pass and the upload card.
- **Summary lift** (`box-shadow: 0 18px 40px -24px rgba(11,13,16,0.5)`): the summary card.
- **Board lift** (`box-shadow: 0 24px 48px -28px rgba(11,13,16,0.7)`): the board panel itself.
- **Popover / tooltip**: shadcn defaults (`shadow-md` popovers, `shadow-xl` chart tooltips).

### Named Rules
**The Objects Lift, The Board Interior Sits Rule.** A shadow belongs to a whole object on the paper. Rows, tiles, badges and charts inside the board stay flat.

## Shapes

Small, consistent radii from one 6px base: panels (pass, board, summary card, samples panel) at 10px, sample tiles and chart tooltips at 8px, controls (buttons, filter triggers, popovers, fact tiles, code well, toggle) at 6px, badges and the filter checkbox at 4px. Full curves are functional only: the 20px punched notches at both ends of every perforation, progress tracks, and the pass distribution bar. Chart bars have 4px ends (2px for histograms); heatmap cells 4px. Ticket segments are divided by dashed perforations (1px fog, 8px period, inset 16px from the edges); board rows by solid 1px slate-2 hairlines.

## Components

### Brand mark
- **The gem:** a cut gem built from the ranking. The crown is finding no. 1 in three flat yellow facets (#FFE46B, #FFD400, #E3B500); below it, two rows cut by the pavilion facets (ink on paper, board white on ink), a steel tip, and a four-point glint (ink on paper, yellow on ink). It's drawn on a 32-unit grid, and `docs/brand/build.py` generates every file from that geometry.
- **Lockup:** the gem beside INSIGHTMINER in Barlow Condensed 600 at 0.14em tracking. The gem's body spans the cap height, and its glint rises above it. The README and the GitHub files use the outlined SVGs (`docs/brand/logo.svg`, `logo-dark.svg`), so they don't depend on the font being installed.
- **App icon / favicon:** the board-white gem at 80% inside a 32-unit ink tile, with a 6.5 radius and a 1px #343B44 rule (`docs/brand/icon.svg`, `web/public/favicon.svg`).
- **Header:** the `GemMark` component at 28px with `currentColor` rows, next to the wordmark at 1.45rem.
- **Social preview:** `docs/brand/social-preview.png` (1280×640) is rendered from `social.html`. The headline is in display type with the claim underlined in yellow, and a real dashboard capture is set as an object lifted off the paper.
- The yellow crown is the one place yellow appears without marking change or selection. It stands for the top finding, the same idea as a lit rank. Don't recolor the gem, add gradients to it or place it on yellow.

### Buttons
- **Primary:** ink fill, ticket-white mono label with a 16px lucide icon, 6px radius, 40px tall ("Escolher CSV"). Hover at 90%.
- **Ghost:** muted label with icon, no frame, 28 to 32px tall ("Nova análise", "Limpar", "Copiar", "Tentar de novo"); hover fills accent.
- **Link:** the summary's "read full" disclosure, muted mono label with a rotating chevron.

### Filters
- **Trigger:** 32px outline button on ticket white, mono 12px: uppercase column at 70%, then the value (or "todos" muted), then a chevron. Active flips to solid yellow with ink text; multiple values show an ink count badge with yellow digits.
- **Popover:** shadcn Command list (search input above 8 values) with a group heading, a 16px checkbox (ink with a yellow check when on), a 40px row-share bar, and a mono row count. A footer with the selection count and a clear action appears when active.

### Section tabs
- Line-variant tabs in the board header: mono labels with the section icon in its hue and a dimmed count. The active tab brightens to board white with a 2px yellow underline. Sections with zero findings are hidden; "Columns" switches the board to the columns table.

### Language toggle
- Outline toggle group of two 40×32 cells (PT/EN) on ticket white; the active one is solid ink.

### The Board (signature)
- A `.dark` ink panel with 10px corners and the board lift: title, tabs, live status (spinner, or a yellow "moved" badge), optional warning strips, a slate column header, then ranked rows.
- **Row:** a focusable `div[role=button]`: rank (fog, yellow when lit or open, with a movement arrow and delta), kind badge, headline, up to three column badges in mono, relevance as a 56×6px hue-filled progress with a two-digit score, then a chevron. Hover tints slate-2; focus draws a 2px yellow outline inset 2px.
- **Relevance tooltip:** the full score arithmetic (effect × reliability × weight [× boost] = score → relevance) in mono.
- **Lit row:** board-lit background with a 1px inset yellow ring at 80%; stays lit until clicked or hovered for 1.4s. New rows carry a yellow NEW tag.
- **Expanded detail:** chart beside the evidence: the finding sentence, fact tiles (mono label over value in bordered 6px tiles), effect and reliability as thin bars, the score line, the pandas expression in a bordered code well with a copy action, and related-finding links.

### The Pass (signature)
- Ticket-white card at 10px with the ticket lift: dataset name in headline type, description, an outline source badge (synthetic or uploaded); perforation; rows and columns figures; a yellow active-filter strip when filtered; perforation; up to four KPI cells, each with a thin ink sparkline (1.25px, no axes, tooltip on hover); perforation; the findings distribution as a rounded segmented bar in section hues with an icon-and-name legend, both clicking through to that board tab; perforation; the column scan code (bar pattern per role), role tally badges and the semantics source (desktop only).

### Summary card
- Ticket-white card above the board: condensed title, a source badge (ink with a sparkle icon when AI-written and checked, outline with a document icon when assembled from findings), live "writing" status, and the prose. Numbers the check could not verify surface as a danger-bordered warning. A muted footer strip states where the numbers come from. Skeleton lines hold its place while loading; versions crossfade (350ms).

### Start screen
- Display tagline and intro on paper; an upload card built like a ticket (icon block, perforation, primary button) that takes a dashed 2px yellow outline and a 10% yellow wash on drag-over. Beside it, a `.dark` samples panel of card tiles: icon block, name, two-line description, mono row and column badges, and an "Open" label. Hover lifts the tile 1px and lights its border and icon block yellow; the opening tile stays yellow with a spinner.

### Columns table
- shadcn Table inside the board: slate header row of labels, mono column names, role badges (ink for measures and time, secondary otherwise), mono counts and examples, missing share as a thin bar.

### Charts
- shadcn ChartContainer over Recharts 3, drawn on the board: horizontal gridlines only, fog mono 11px ticks, no tick or axis lines, finding hue for lead marks against chart-context steel, yellow only for the change point and after-level (dashed). Heatmaps run one hue from board card to the finding hue via `color-mix`, with the lead cell outlined in yellow. No chart animates.

### Toasts
- Sonner, light theme, bottom right, popover colors and the base radius; errors carry a retry action.

## Do's and Don'ts

### Do:
- **Do** keep alert yellow (#ffd400) to change, current or about-to-be-chosen selection, active filters and focus on the board.
- **Do** scope dark with `.dark` on a board-like object only; the page stays paper.
- **Do** pair every section hue with its lucide icon and its name.
- **Do** put new findings on the board as ranked rows on the shared row grid, with rank, kind, finding, columns and relevance.
- **Do** set every number tabular, in JetBrains Mono or Barlow Condensed 600; zero-pad ranks.
- **Do** divide ticket segments with the dashed perforation and notch the edges at the tear line; divide board rows with 1px hairlines.
- **Do** animate reranks as position slides (600ms, cubic-bezier(0.16, 1, 0.3, 1)), detail expansion at 350ms on the same curve, exits as a 180ms fade, and honor reduced motion.
- **Do** carry each finding's evidence, score arithmetic and reproducible pandas expression with its chart.

### Don't:
- **Don't** build an admin-template dashboard: no sidebar, no card grid of charts, no chart per tile.
- **Don't** use yellow for warnings, status or decoration.
- **Don't** color chart series categorically or add a hue beyond the finding's own; context is steel.
- **Don't** add gradients, glass or glow, or shadows inside the board.
- **Don't** set sentences or buttons in the condensed display face.
- **Don't** round past 10px except for notches, progress tracks and the distribution bar.
