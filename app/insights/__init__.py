"""
The insight engine: a catalog of detectors, each computing one kind of finding with pandas and a
statistical test, returning structured `Insight`s ranked by how much they matter.

score = effect size x reliability x weight of the kind x boost for KPI columns

Detectors only run on columns whose role fits (from the semantic layer), which is what keeps
them domain agnostic: no summing of ids, no trend of a zip code.
"""
from dataclasses import dataclass, field

import pandas as pd

from app.insights.groups import find_associations, find_pareto, find_segment_gaps
from app.insights.model import KIND_WEIGHT, ChartData, Insight
from app.insights.quality import find_quality
from app.insights.relations import find_correlations, find_outliers
from app.insights.time import find_time_insights
from app.semantic import DatasetSemantics, infer_semantics

DETECTORS = [find_time_insights, find_segment_gaps, find_pareto, find_correlations,
             find_associations, find_outliers, find_quality]
KPI_BOOST = 1.25  # findings about a column the KPIs use come first
TWIN_RHO = 0.98   # measures this correlated carry the same information (a diamond's carat and width)


@dataclass
class Analysis:
    insights: list[Insight]
    semantics: DatasetSemantics
    errors: list[str] = field(default_factory=list)  # detectors that failed, so nothing fails silently

    def all(self) -> list[Insight]:
        """Every finding, including the variants grouped under a stronger one."""
        return [member for lead in self.insights for member in lead.family()]

    @property
    def analysis(self) -> list[Insight]:
        return [i for i in self.insights if i.section == "analysis"]

    @property
    def quality(self) -> list[Insight]:
        return [i for i in self.insights if i.section == "quality"]

    def text(self, limit: int = 15) -> str:
        """Ranked findings for the LLM: every number it may cite is here."""
        lines = []
        for n, i in enumerate(self.analysis[:limit], 1):
            lines.append(f"{n}. [{i.kind}] {i.title}")
            lines.extend(f"   Also: {r.title}" for r in i.related)
        if not lines:
            lines = ["No clear pattern stands out: no trend, group difference or relationship passed the checks."]
        if len(self.analysis) > limit:
            lines.append(f"({len(self.analysis) - limit} weaker findings not shown.)")
        text = "## Key findings (most relevant first)\n" + "\n".join(lines)
        if self.quality:
            text += "\n\n## Data quality\n" + "\n".join(f"- {i.title}" for i in self.quality)
        return text


def kpi_columns(semantics: DatasetSemantics) -> set[str]:
    columns = set()
    for kpi in semantics.kpis:
        columns.add(kpi.column)
        columns.update(c.column for c in kpi.where + kpi.match)
    return columns - {None}


def twin_measures(insights: list[Insight]) -> dict[str, str]:
    """
    Measures that move almost identically (carat, x, y, z of a diamond; fare and total) mapped to
    one representative, so their correlations with a third measure count as one story.
    """
    parent: dict[str, str] = {}

    def root(m: str) -> str:
        while parent.get(m, m) != m:
            m = parent[m]
        return m

    for i in insights:
        if i.kind == "correlation" and abs(i.facts["spearman"]) >= TWIN_RHO:
            a, b = sorted((root(i.columns[0]), root(i.columns[1])))
            if a != b:
                parent[b] = a
    return {m: root(m) for m in parent}


def group_key(i: Insight, twins: dict[str, str]) -> tuple:
    if i.kind == "correlation":
        return ("correlation",) + tuple(sorted({twins.get(c, c) for c in i.columns}))
    return i.group_key()


def rank(insights: list[Insight], semantics: DatasetSemantics) -> list[Insight]:
    """Score, sort, and fold each group of equivalent insights under its strongest member."""
    important = kpi_columns(semantics)
    for i in insights:
        boost = KPI_BOOST if important & set(i.columns) else 1.0
        i.score = round(i.effect * i.reliability * KIND_WEIGHT.get(i.kind, 0.5) * boost, 4)
    twins = twin_measures(insights)
    leads: dict[tuple, Insight] = {}
    for i in sorted(insights, key=lambda i: i.score, reverse=True):
        if (key := group_key(i, twins)) in leads:
            leads[key].related.append(i)
        else:
            leads[key] = i
    return list(leads.values())


def find_insights(df: pd.DataFrame, semantics: DatasetSemantics | None = None) -> Analysis:
    if semantics is None:
        semantics = infer_semantics(df, use_llm=False)
    insights, errors = [], []
    if len(df) == 0:
        return Analysis([], semantics)
    for detector in DETECTORS:
        try:
            insights.extend(detector(df, semantics))
        except Exception as e:  # one broken detector shouldn't hide what the others found
            errors.append(f"{detector.__name__}: {type(e).__name__}: {e}"[:300])
    return Analysis(rank(insights, semantics), semantics, errors)


__all__ = ["find_insights", "Analysis", "Insight", "ChartData"]
