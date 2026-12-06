---
version: 1
slug: "web-src-app-tsx"
primary_target: "web/src/App.tsx"
related_targets: []
---

# Dashboard surface (web app)

Scope: the InsightMiner web app: start screen (sample datasets, CSV upload) and the generated dashboard. Mode: **operate**. Visitors: portfolio evaluators who click a sample and must get it in ~30 s; secondarily people exploring their own CSV. pt-BR default, English toggle.

Unresolved: questionnaire placement (roadmap step 4), chat panel.

## Direction contract

THESIS: The findings ranking is a live departures board: rank orders everything, and filtering reranks the rows in place, with what moved staying lit until noticed. Refuses the admin-template dashboard (sidebar, card grid, a chart per tile).

OWN-WORLD: Ink #0B0D10 board panels on a light paper ground (#ECEDEF / #FFFFFF), slate and steel neutrals, one alert yellow #FFD400 reserved for change and the current selection. Condensed grotesk display for big figures; monospace uppercase labels; tabular figures everywhere. The dataset summary is a segmented boarding pass with dashed perforations and labeled cells. Hairline rules, small radii, no gradients, no glass.

STORY: The visitor sees in one glance what the dataset is (pass), what stands out (board), opens a row to see its chart and the computed evidence, then filters a dimension and watches the board rerank. They believe the numbers because every row carries its test and pandas expression.

FIRST VIEWPORT: Top strip: wordmark, section tabs, filter chips, PT/EN. Left two-thirds: the dark board (rank, kind, finding, columns, score bar), first row expanded with its chart. Right/top: the boarding pass with dataset name, rows, columns, and up to four KPI cells at display scale.

FORM: Boarding pass and gate board (vernacular-ephemera-boarding-pass-and-gate-board), challenger on my ordered list after 7 grounded directions; chosen by the user over the roll. seed:9c5654d2d1d3e820

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
