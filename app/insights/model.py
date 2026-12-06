import math
from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np
import pandas as pd

# how much each kind of finding matters for someone analyzing the data, before effect size
KIND_WEIGHT = {
    "trend": 1.0, "change_point": 1.0, "segment_gap": 1.0, "pareto": 0.9, "seasonality": 0.9,
    "correlation": 0.8, "association": 0.8, "outliers": 0.6, "missing": 0.5, "duplicates": 0.5,
}
QUALITY_KINDS = {"missing", "duplicates"}


@dataclass
class ChartData:
    """What to draw, already computed: the front end only renders it."""
    kind: str                 # "line", "bar", "scatter", "histogram", "heatmap", "pareto"
    x: str                    # key of the x value in each row
    y: str                    # key of the y value in each row
    rows: list[dict]
    x_label: str = ""
    y_label: str = ""
    series: str | None = None  # key that splits rows into series (heatmap: the second axis)
    marks: dict = field(default_factory=dict)  # extras such as {"change_at": "2025-07-01"}


@dataclass
class Insight:
    kind: str
    columns: tuple[str, ...]
    title: str                     # one sentence with the key numbers, written by code
    facts: dict[str, Any]          # every number in the title, and a few more
    effect: float                  # 0..1, comparable across kinds
    reliability: float             # 0..1, from significance and sample size
    detail: dict[str, str] = field(default_factory=dict)  # direction, high, low, peak...
    chart: ChartData | None = None
    evidence: str = ""             # a pandas expression that reproduces the key numbers
    score: float = 0.0             # relative: only meaningful to rank insights of one dataset
    related: list["Insight"] = field(default_factory=list)  # weaker variants of the same story

    def group_key(self) -> tuple:
        """
        Insights telling the same story share a key: rows, quantity and revenue all trending up
        over the same dates; one dimension putting the same group on top of several measures;
        the same column concentrated by different measures; one measure's outliers seen two ways.
        """
        if self.kind in ("trend", "change_point"):
            return self.kind, self.columns[0], self.detail.get("direction")
        if self.kind == "seasonality":
            return self.kind, self.columns[0], self.detail.get("period"), self.detail.get("peak")
        if self.kind == "segment_gap":
            return self.kind, self.columns[1], self.detail.get("high")
        if self.kind in ("pareto", "outliers"):
            return self.kind, self.columns[0]
        return (self.kind,) + tuple(sorted(self.columns))

    def family(self) -> list["Insight"]:
        return [self] + self.related

    @property
    def section(self) -> str:
        return "quality" if self.kind in QUALITY_KINDS else "analysis"

    def to_dict(self) -> dict:
        data = asdict(self)
        data["section"] = self.section
        return clean(data)


def clean(value):
    """JSON-safe copy: numpy scalars to Python, NaN to None, timestamps to ISO strings."""
    if isinstance(value, dict):
        return {str(k): clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    if isinstance(value, (pd.Timestamp, pd.Period)):
        return str(value.date()) if isinstance(value, pd.Timestamp) and value == value.normalize() else str(value)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def fmt(value: float) -> str:
    """Numbers as they appear in titles: 12,345 / 123.46 / 0.85."""
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "n/a"
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    if float(value).is_integer():
        return f"{value:.0f}"
    return f"{value:,.2f}"


def pct(value: float) -> str:
    return f"{value:.1%}" if abs(value) < 0.1 else f"{value:.0%}"


def reliability(p_value: float | None, n: int) -> float:
    """1 for overwhelming evidence on enough rows; lower for borderline p-values or small samples."""
    evidence = 1.0 if p_value is None else min(1.0, max(0.5, -math.log10(max(p_value, 1e-300)) / 8))
    return evidence * min(1.0, math.sqrt(n / 200))
