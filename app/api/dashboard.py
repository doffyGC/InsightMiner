"""
The dashboard spec: everything the front end draws, as JSON, computed here.

The front end never computes a number. Filters are applied here and the whole analysis reruns on
the filtered rows, with the semantics (column roles, KPI definitions) of the full dataset, so the
board can rerank while every column keeps its meaning.
"""
from dataclasses import dataclass, field

import pandas as pd

from app.api.i18n import KIND_LABELS, kpi_name, localize_chart, pick, texts
from app.insights import KPI_BOOST, find_insights, kpi_columns
from app.insights.model import KIND_WEIGHT, Insight, clean
from app.insights.profile import Profile, personalize
from app.insights.time import MIN_PERIODS, coarsen, time_axis
from app.semantic import DatasetSemantics, compute_kpi

SECTIONS = {
    "trend": "time", "change_point": "time", "seasonality": "time",
    "segment_gap": "segments", "pareto": "segments", "association": "segments",
    "correlation": "relations", "outliers": "anomalies", "missing": "quality", "duplicates": "quality",
}
MAX_FILTER_VALUES = 30
MAX_FILTERS = 6
MIN_FILTERED_ROWS = 8


@dataclass
class Session:
    name: str
    df: pd.DataFrame
    semantics: DatasetSemantics
    source: str                      # "sample" or "upload"
    description: dict = field(default_factory=dict)  # per language, for samples
    load: dict = field(default_factory=lambda: {"format": "csv"})  # format and choices the loader made


def insight_id(i: Insight) -> str:
    """Stable across filters, so a row keeps its identity when the board reranks."""
    parts = [i.kind, *i.columns]
    for key in ("period", "within"):
        if i.detail.get(key):
            parts.append(i.detail[key])
    return ":".join(parts)


def filter_options(df: pd.DataFrame, semantics: DatasetSemantics) -> list[dict]:
    """Dimensions worth filtering by: a handful of levels, most rows covered, KPI columns first."""
    options = []
    for name in semantics.dimensions:
        counts = df[name].dropna().astype(str).value_counts()
        if not 2 <= len(counts) <= MAX_FILTER_VALUES:
            continue
        options.append({"column": name, "values": [{"value": v, "rows": int(n)} for v, n in counts.items()]})
    options.sort(key=lambda o: len(o["values"]))
    return options[:MAX_FILTERS]


def apply_filters(df: pd.DataFrame, filters: dict[str, list[str]]) -> pd.DataFrame:
    mask = pd.Series(True, index=df.index)
    for column, values in filters.items():
        if column in df.columns and values:
            mask &= df[column].astype(str).isin([str(v) for v in values])
    return df[mask]


def insight_json(i: Insight, semantics: DatasetSemantics, lang: str, top_score: float, profile: Profile) -> dict:
    headline, sentence = texts(i, semantics, lang)
    data = i.to_dict()
    lang_index = 0 if lang == "pt" else 1
    return {
        "id": insight_id(i),
        "kind": i.kind,
        "kind_label": KIND_LABELS.get(i.kind, (i.kind, i.kind))[lang_index],
        "section": SECTIONS.get(i.kind, "relations"),
        "headline": headline,
        "sentence": sentence,
        "columns": data["columns"],
        "score": data["score"],
        "relevance": round(i.score * profile.fit(i) / top_score, 3) if top_score else 0,
        "effect": data["effect"],
        "reliability": data["reliability"],
        # the rest of the score, so the page can show the whole product
        "weight": KIND_WEIGHT.get(i.kind, 0.5),
        "boost": KPI_BOOST if kpi_columns(semantics) & set(i.columns) else 1.0,
        "fit": profile.fit(i),  # from the check-in: 1 when the profile doesn't touch it
        "answers_question": bool(profile.question) and profile.matches_question(i),
        "facts": data["facts"],
        "chart": localize_chart(i, data["chart"], lang),
        "evidence": data["evidence"],
        "related": [{"id": insight_id(r), "headline": texts(r, semantics, lang)[0], "kind": r.kind}
                    for r in i.related],
    }


# finest period that still gives a readable sparkline
KPI_FREQS = ["D", "W", "MS", "YS"]
MAX_KPI_PERIODS = 60


def kpi_periods(df: pd.DataFrame, semantics: DatasetSemantics) -> tuple[pd.Series, str] | None:
    """Each row's period on the dataset's time axis, so each KPI can be drawn over time."""
    axis = time_axis(df, semantics)
    if axis is None:
        return None
    for freq in KPI_FREQS:
        freq = coarsen(freq, axis)
        periods = axis.dates.dt.to_period(freq[0] if freq != "MS" else "M")
        if periods.nunique() <= MAX_KPI_PERIODS:
            break
    if periods.nunique() < MIN_PERIODS:
        return None
    return periods, freq


def kpi_series(df: pd.DataFrame, kpi, periods: pd.Series) -> list[dict]:
    """The KPI computed within each period; the partial first and last periods are dropped."""
    points = []
    for period, rows in df.groupby(periods.reindex(df.index), sort=True):
        try:
            value = compute_kpi(rows, kpi)
        except Exception:
            continue
        if value is not None and pd.notna(value):
            points.append({"period": str(period.start_time.date()), "value": clean(float(value))})
    return points[1:-1] if len(points) >= MIN_PERIODS + 2 else points


def kpi_json(df: pd.DataFrame, semantics: DatasetSemantics, lang: str) -> list[dict]:
    kpis = []
    timeline = kpi_periods(df, semantics) if len(df) else None
    for kpi in semantics.kpis:
        try:
            value = compute_kpi(df, kpi) if len(df) else None
        except Exception:  # a filter can leave a KPI without rows to compute on
            value = None
        series = kpi_series(df, kpi, timeline[0]) if timeline else []
        kpis.append({
            "name": kpi_name(kpi.name, lang), "value": clean(value), "aggregation": kpi.aggregation,
            "column": kpi.column, "unit": kpi.unit, "higher_is_better": kpi.higher_is_better,
            "description": kpi.description, "series": series,
            "period": timeline[1] if timeline and series else None,
        })
    return kpis


def columns_json(df: pd.DataFrame, semantics: DatasetSemantics) -> list[dict]:
    rows = []
    for name, c in semantics.columns.items():
        series = df[name]
        rows.append({
            "name": name, "role": c.role, "aggregation": c.aggregation, "unit": c.unit,
            "higher_is_better": c.higher_is_better, "description": c.description,
            "missing": clean(float(series.isna().mean())) if len(series) else 0,
            "distinct": int(series.nunique()), "dtype": str(series.dtype),
            "example": clean(series.dropna().iloc[0]) if series.notna().any() else None,
        })
    return rows


def build_dashboard(session: Session, filters: dict[str, list[str]] | None = None, lang: str = "pt",
                    profile: dict | None = None) -> dict:
    filters = {k: v for k, v in (filters or {}).items() if v}
    df = apply_filters(session.df, filters)
    semantics = session.semantics
    too_few = len(df) < MIN_FILTERED_ROWS
    analysis = find_insights(df, semantics) if not too_few else None
    reader = Profile.read(profile, list(session.df.columns))
    insights = personalize(analysis.insights, reader) if analysis else []
    top = max((i.score * reader.fit(i) for i in insights), default=0)
    return {
        "dataset": {
            "name": session.name, "source": session.source, "rows": len(session.df),
            "columns": session.df.shape[1], "filtered_rows": len(df),
            "domain": semantics.domain, "row_grain": semantics.row_grain, "summary": semantics.summary,
            "description": session.description.get(lang, ""), "semantics_source": semantics.source,
            "load": session.load,
        },
        "lang": lang,
        "profile": reader.to_dict(),
        "filters": {"active": filters, "options": filter_options(session.df, semantics)},
        "kpis": kpi_json(df, semantics, lang),
        "insights": [insight_json(i, semantics, lang, top, reader) for i in insights],
        "columns": columns_json(session.df, semantics),
        "notes": semantics.notes,
        "errors": analysis.errors if analysis else [],
        "warnings": ([pick(lang, f"Só {len(df)} linhas com esses filtros: poucas para analisar.",
                           f"Only {len(df)} rows match these filters: too few to analyze.")] if too_few else [])
        + ([pick(lang, f"Só {len(df)} linhas: os achados são indicativos, não estatisticamente confiáveis.",
                 f"Only {len(df)} rows: these findings are indicative, not statistically reliable.")]
           if not too_few and len(df) < 30 else []),
    }
