<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo-dark.svg">
    <img src="docs/brand/logo.svg" alt="InsightMiner" height="56">
  </picture>
</p>

<p align="center"><b>Any dataset becomes a ranked board of findings you can check.</b><br>
Statistical tests find them, code computes every number, and the LLM only narrates.</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/python-3.13-0B0D10?style=flat-square">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0B0D10?style=flat-square">
  <img alt="React 19" src="https://img.shields.io/badge/React_19-0B0D10?style=flat-square">
  <img alt="DuckDB" src="https://img.shields.io/badge/DuckDB-0B0D10?style=flat-square">
  <img alt="Benchmark: 34 of 34 planted insights found" src="https://img.shields.io/badge/benchmark-34%2F34_planted_insights-FFD400?style=flat-square&labelColor=0B0D10">
</p>

![The InsightMiner dashboard on a sample e-commerce dataset: summary, ranked findings and the dataset pass](docs/screenshots/dashboard.png)

# InsightMiner
An AI-powered data analysis agent that explores datasets, generates insights, creates charts and answers questions in natural language. Designed to simplify data understanding by combining autonomous agents with interactive analysis.

Built with [Agno](https://github.com/agno-agi/agno) and [Groq](https://groq.com) (`openai/gpt-oss-120b`).

## How it works
The agent has a set of tools over a pandas DataFrame:

| Tool | What it does |
|---|---|
| `load_dataset_tool` | Loads a CSV, Excel, Parquet or JSON file and returns its shape, columns and types |
| `describe_data_tool` | Returns `df.describe()` statistics |
| `generate_insights_tool` | Profiles every column and runs the [insight engine](#insight-engine): trends, level shifts, recurring peaks, group differences, concentration, relationships, outliers and data quality, ranked by relevance |
| `query_data_tool` | Runs a pandas expression written by the agent over the **full** dataset, in the [sandbox](#sandbox) |
| `query_sql_tool` | Runs a DuckDB `SELECT` over the dataset (table `df`), for joins of groups, window functions and other questions that read better in SQL |
| `create_chart_tool` | Saves a bar, line, histogram or scatter chart (optionally filtered) as PNG in `outputs/` and returns the plotted numbers |
| `generate_report_tool` | Builds a shareable HTML report of the whole dataset (see [Reports](#reports)) |

To answer a question, the agent writes a pandas expression such as
`df[df["Status"] == "CONFIRMADA"].groupby("Tipo de Vacina").size()`, runs it with `query_data_tool`
and answers based on the result, so numbers come from the data instead of being guessed.
Insights work the same way: `generate_insights_tool` computes the facts with pandas and the LLM
only summarizes them, calling `query_data_tool` for anything beyond the profile.

Charts follow the same idea: the agent only picks the chart type, columns and aggregation, and the
tool draws it with a fixed, colorblind-safe style. The tool also returns the numbers it plotted, so the
agent describes the chart from data, not from guessing what the image looks like.

## Setup
Requires Python 3.13+.

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in the project root with your [Groq API key](https://console.groq.com/keys):

```
GROQ_API_KEY=your_key_here
```

## Usage
```bash
python -m app.cli                   # start the chat
python -m app.cli data/vendas.csv   # start the chat with a dataset loaded
```

The CLI is a chat: ask for insights, questions and charts in natural language, in the same
conversation. The agent remembers the last messages, so follow-ups work:

```
> qual a receita total por região?
> e só no canal Online?
> faz um gráfico de barras disso
> agora mostra como isso evoluiu mês a mês
```

Charts are saved in `outputs/` and opened automatically. When a chart is about a subset of the
data, the filter is shown under its title.

| Command | What it does |
|---|---|
| `/load <path>` | Loads a CSV, Excel, Parquet or JSON file (you can also just ask the agent to load a file) |
| `/report [pt]` | Generates an HTML report, in English or in Portuguese with `pt` (you can also ask the agent for one) |
| `/new` | Starts a new conversation, keeping the loaded dataset |
| `/help` | Shows examples and commands |
| `/exit` | Quits |

The conversation is kept in memory, like the loaded dataset, so both end when the CLI closes.

Sample datasets are available in `data/`:
- `relatorio-notificacoes.csv`: vaccination notifications (categorical and date columns)
- `vendas.csv`: synthetic sales data (numeric columns, missing values, outliers and duplicated rows)

More examples:
- *Quantas doses de Covid-19 foram confirmadas ou enviadas?* (`relatorio-notificacoes.csv`)
- *Como a receita evoluiu ao longo do ano em cada região?* (`vendas.csv`)
- *Existe relação entre quantidade e receita?* (`vendas.csv`)

> The CSV separator (`;`, `,`, tab or `|`) and encoding (UTF-8 or Latin-1) are detected automatically.
> Excel files (`.xlsx`) use the sheet with the most data and skip title rows above the header; JSON
> can be a list of records, records inside an object (`{"data": [...]}`) or JSON Lines, and nested
> fields become `parent.child` columns. Whatever the loader chose is reported to the agent and on the page.

## Reports
`/report` (or asking the agent for a report) builds a single self-contained HTML file in `outputs/`,
with the charts embedded, ready to send to someone:

- **Key numbers**: rows, columns, missing cells and duplicated rows.
- **Summary** written by the LLM, plus a short caption under each chart.
- **Up to 6 charts**, chosen by rules from what the data shows: activity over time, the strongest
  correlation, the measure that differs the most between groups, categories that combine unevenly,
  category distributions and the distribution of a skewed numeric column. Each one has its data table.
- **Columns table** with type, missing values, distinct values and value ranges.
- **All computed facts** the text is based on.

Facts and charts are computed in code, so the same data always gives the same report. The LLM only
writes the text, and every number it writes is checked against the facts. If it uses a number that
isn't there (a new total or percentage, for example), it is asked to rewrite once; anything still
unmatched is listed in a warning on the report.

Reports are in English by default; `/report pt` writes them in Portuguese.

## Web dashboard
A web app turns any spreadsheet (CSV, Excel, Parquet or JSON) into a dashboard with no configuration: pick one of the sample datasets or drop
your own file, and the findings appear on a board ranked by relevance, the way a departures board ranks
flights. Opening a row shows its chart, the numbers behind it and the pandas expression that reproduces
them. Filtering a dimension reruns the whole analysis on the filtered rows; rows that changed place
move in place and stay highlighted until you look at them. The interface is in Portuguese by default,
with an English toggle.

Above the board, KPI cards show each headline number with its evolution over time (when the dataset
has a time axis), and an **analysis summary** reads the whole board as prose: what the data is, how
the findings connect, what to be careful about (missing data, extreme values, correlation is not
causation) and which questions to ask next. The summary assembled from the findings appears at once;
the LLM's version replaces it when ready, after every number in it is checked against the facts
(one rewrite if any doesn't match; leftovers are flagged on screen). Without an LLM, the assembled
version stays.

**Check-in.** Each analysis opens with three quick, skippable questions: who is reading
(manager, analyst, researcher), what for (overview, performance, comparing groups, what drives a
measure, finding problems), which columns matter, and an optional question in their own words. The
answers reorder the board and steer the summary; they never change a number. Each finding's score is
multiplied by a `fit` computed by code (`app/insights/profile.py`) and shown in its arithmetic:

    fit = goal weight of the kind x focus boost x question boost

The free-text question is read once at check-in: the LLM proposes which columns and kinds of finding
it is about ("who misses appointments?" → `compareceu`, segment differences) and code keeps only
existing columns and known kinds; without an LLM, words are matched to column names and keywords.
Findings about the question are marked on the board, and the summary opens by answering it.

```bash
python -m uvicorn app.api.server:app --port 8000   # API
cd web && npm install && npm run dev               # front end on http://localhost:5173
```

`http://localhost:5173/#sample=ecommerce_orders` opens a sample directly.

- **Backend** (`app/api`, FastAPI): loads the file with the same loader as the CLI, infers the
  [semantics](#semantic-layer), runs the [insight engine](#insight-engine) and returns the whole
  dashboard as JSON: KPIs, ranked insights with chart data, filter options and the column table.
  The headline and sentence of each insight are written in Portuguese or English from its facts,
  so every number on screen comes from code. Datasets stay in memory while the server runs.
- **Front end** (`web/`, Vite + React 19 + TypeScript + Tailwind CSS v4 + shadcn/ui + Recharts +
  Motion): only draws what the API sends; it never computes a number.
- `POST /api/checkin/{id}` validates the check-in and reads the question; the page sends the result
  back as `profile` with each dashboard and summary request.
- `POST /api/summary/{id}` returns the summary for the current filters and language; `llm=false`
  gives the assembled version instantly. Summaries are cached per session, filters and language.

The semantic step uses heuristics by default, so a sample opens in about a second; `?llm=true` on
`/api/samples/{key}` or `/api/upload` asks the LLM instead (needs `GROQ_API_KEY`, about 20 s).

## Tests
```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests cover file loading (CSV separator and encoding, Excel sheets and title rows, Parquet, JSON), the sandbox, the tools, the semantic layer, the insight
engine, the benchmark and the API. They don't call the LLM, so they run offline and don't need a Groq API key.

## Evaluating the agent
The tests above check the code; the evaluation checks the **LLM**: does it get the answers right,
and does it invent numbers? It runs the real agent on questions whose correct answers are computed
with pandas:

```bash
python -m app.evals                                  # all cases with the default model
python -m app.evals --model openai/gpt-oss-20b       # compare another model
python -m app.evals --repeat 3                       # run each case 3 times to measure flakiness
python -m app.evals --case chart                     # only cases whose name contains "chart"
python -m app.evals --list                           # list the cases
```

Each case checks that the right numbers appear in the answer (in any format), that the right category
is named, that charts are called with the right columns and filters, and that every number in the
answer comes from a tool result. There are plain questions, follow-ups that need the conversation
memory, chart requests and traps: a question about a column that doesn't exist, and a correlation
hidden by outliers.

It prints a line per run and a summary (pass rate, answers without invented numbers, time and tokens
per run), and saves every answer and tool call to `outputs/evals/` for inspection. Run it before
switching models: it calls the real API and uses tokens, and if the provider's rate limit is reached
it stops and lists the cases that didn't run instead of counting them as failures.

## Semantic layer
Before analyzing a dataset, the engine works out what each column **means**, not only its type:

| Role | Examples | Used as |
|---|---|---|
| `measure` | revenue, temperature, NPS | aggregated, by `sum` (revenue, quantities) or `mean` (prices, rates, readings) |
| `dimension` | region, status, yes/no | to group and compare |
| `time` | dates, timestamps, a year column | for trends and seasonality |
| `identifier` | order id, customer code, zip code | counted, never summed |
| `text` | comments | not aggregated |

For each measure it also records the unit and whether higher is better, and it proposes the dataset's
**KPIs** (total revenue, no-show rate, average waiting time...). The LLM proposes all of this from the
column names and sample values, optionally guided by what the user said about their goal, and code
checks it against the data. A role the values can't support falls back to a name-and-shape heuristic,
and a KPI is kept only if code can compute it (no summing temperatures). Every rejection is recorded
in `notes`.

```python
from app.semantic import infer_semantics
semantics = infer_semantics(df, context="I manage the clinic and want fewer no-shows", language="pt")
semantics.measures, semantics.kpis, semantics.notes
```

## Insight engine
`app/insights` is a catalog of detectors. Each one computes one kind of finding with pandas, checks it
with a statistical test, and returns a structured `Insight`: a title with the key numbers, the facts
behind them, an effect size, a reliability, the data for its chart (ready for a front end to draw) and
a pandas expression that reproduces it.

| Kind | Example | Check |
|---|---|---|
| `trend` | revenue per day went up 137% over 18 months | Spearman of the series against time, ≥ 10% change |
| `change_point` | waiting time shifted from 37 to 52 min in July | a two-level step beats a straight line, Welch t-test |
| `seasonality` | rides peak at 18h; passengers peak in July | Kruskal-Wallis on the detrended series |
| `segment_gap` | freight is 3.3x higher for trucks than vans | Kruskal-Wallis, share of variance explained |
| `pareto` | 20% of customers hold 67% of revenue | share of the top 20% |
| `correlation` | longer routes arrive later | Spearman (Pearson only to flag distortions) |
| `association` | late deliveries concentrate in the north | chi-square, Cramér's V |
| `outliers` | 14 temperature spikes, extreme for their location | 3 IQR, globally or within the group that explains the measure |
| `missing`, `duplicates` | rating missing in 7% of rows | data quality section |

Detectors only use columns whose [role](#semantic-layer) fits: no trend of a zip code, no sum of a
temperature. Findings are ranked by effect × reliability × weight of the kind, with a boost for KPI
columns. Findings that tell the same story are folded under the strongest one (rows, quantity and
revenue all growing; a diamond's carat, width and depth all correlating with price), and relations that
are just a lookup table (a fixed price per plan) are stated but ranked low.

```python
from app.insights import find_insights
analysis = find_insights(df)              # or find_insights(df, semantics)
analysis.insights[0].title, analysis.insights[0].chart.rows
[i.to_dict() for i in analysis.insights]  # JSON for the dashboard
```

## Benchmark across domains
`app/bench` generates six seeded datasets from different domains (e-commerce, HR, IoT sensors,
satisfaction survey, clinic appointments, and a legacy logistics export with abbreviated headers like
`vl_frete`). Each one has **insights planted on purpose** (a trend, a weekday peak, a level shift, a
segment that differs, a Pareto concentration...) and the expected meaning of every column. They are
written the way real exports look (US or Brazilian dates, `;` and decimal commas) and read back through
the real loader.

```bash
python -m app.bench                      # heuristics only, offline
python -m app.bench --llm -v             # with the LLM semantic layer, showing KPIs and notes
python -m app.bench --export data/bench  # write the CSVs to try them in the chat
```

It reports how many column roles, aggregations and "higher is better" flags were right, which planted
insights the engine found or missed, and how many patterns it reported in a seventh dataset of pure
noise (every one a false positive). `--engine profile` runs the old profile for comparison. Results are
saved to `outputs/bench/`.

| Engine | Planted insights found | False patterns in noise |
|---|---|---|
| Old profile (`generate_insights`, before the loader fixes) | 12/29 | — |
| Insight engine | 34/34 | 0 |

The engine was also checked on public datasets it was not built against (seaborn's tips, titanic,
flights, diamonds, taxis and penguins), which is where the year + month time axis, the detrended
seasonality and the grouping of near-identical measures came from.

## Project structure
```
app/
├── agents/     # Agno agent definition
├── api/        # HTTP API for the web dashboard: dashboard JSON, pt/en text, samples, summary
├── bench/      # Cross-domain benchmark: datasets with planted insights, scoring
├── cli/        # Interactive CLI (entry point)
├── core/       # LLM configuration
├── evals/      # Agent evaluation: cases with computed answers, checks, runner
├── insights/   # Insight engine: detectors, statistical checks, ranking, chart data
├── semantic/   # Column roles, units and KPIs: LLM proposal checked against the data
├── report/     # HTML report: chart selection, LLM text with number checks, rendering
├── sandbox/    # Isolated process that runs model-written pandas and SQL queries
├── services/   # DataFrame state and file loaders (CSV, Excel, Parquet, JSON)
└── tools/      # Tools available to the agent
data/           # Sample datasets
docs/brand/     # Logo, app icon and social preview (python docs/brand/build.py regenerates the SVGs)
outputs/        # Generated charts and reports (not versioned)
tests/          # pytest suite
web/            # Web dashboard (Vite + React)
```

## Sandbox
The queries the model writes (`query_data_tool`, `query_sql_tool` and the filters of
`create_chart_tool`) never run with more access than reading the loaded table needs. Three layers,
each tested on its own (`tests/test_sandbox.py`):

1. **Policy** (`app/sandbox/policy.py`): the code must parse as a single expression and uses only
   allowed syntax, the names `df`, `pd`, `np` and a short list of builtins. Attributes that write or
   read files (`to_csv`, `read_*`, `np.save`), private names (`_*`), `inplace=` and `query`/`eval`
   strings with `@` variables are refused with a message the model can act on. SQL must be one
   `SELECT` (or `WITH ... SELECT`).
2. **Separate process** (`app/sandbox/worker.py`): queries run in a worker that holds its own copy of
   the DataFrame and a DuckDB connection with external access disabled and a memory limit. A query
   that runs past 15 s is killed and the worker restarts on the next one, so a runaway expression
   cannot hang the chat or the API.
3. **Audit hook** (PEP 578) inside the worker: writing files, reading outside the Python
   installation, opening sockets, starting processes and loading native code raise `PermissionError`,
   whatever path a query found around the policy.

It is meant for an app that runs on your own machine; it is not a boundary for running untrusted users'
code on a shared server, which would call for OS-level isolation (a container or a VM).
