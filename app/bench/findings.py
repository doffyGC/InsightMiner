"""
A shared vocabulary for findings, so planted insights can be compared with what an engine reports.

Each engine (today the profile from generate_insights, later the insight engine) gets an adapter
that turns its output into `Finding`s. Matching only looks at the kind, the columns and the
details both sides know about, so the bench doesn't depend on how an engine words things.
"""
from dataclasses import dataclass, field

import pandas as pd

from app.tools.generate_insights import Profile, parse_dates

KINDS = (
    "trend",         # a measure (or the row count) goes up or down over time       detail: direction
    "seasonality",   # a recurring peak: weekday, month or hour                      detail: period, peak
    "change_point",  # a level shift at some moment
    "segment_gap",   # a measure differs a lot across the groups of a dimension     detail: high / low
    "correlation",   # two measures move together                                   detail: sign
    "pareto",        # a few members of a dimension hold most of a measure
    "association",   # two dimensions combine unevenly
    "outliers",      # extreme values in a column
    "missing",       # a column has missing values
    "duplicates",    # fully duplicated rows
)


@dataclass(frozen=True)
class Finding:
    kind: str
    columns: frozenset[str]
    detail: tuple[tuple[str, str], ...] = ()
    note: str = ""  # human readable, shown when a planted finding is missed

    def details(self) -> dict[str, str]:
        return dict(self.detail)

    def describe(self) -> str:
        cols = ", ".join(sorted(self.columns))
        extra = ", ".join(f"{k}={v}" for k, v in self.detail)
        return f"{self.kind}({cols}{'; ' + extra if extra else ''})" + (f" — {self.note}" if self.note else "")


def finding(kind: str, *columns: str, note: str = "", **detail) -> Finding:
    if kind not in KINDS:
        raise ValueError(f"unknown finding kind '{kind}'")
    return Finding(kind, frozenset(columns), tuple(sorted((k, str(v)) for k, v in detail.items())), note)


def matches(planted: Finding, found: Finding) -> bool:
    """Same kind and columns, and no detail that both sides report disagrees."""
    if planted.kind != found.kind or planted.columns != found.columns:
        return False
    reported = found.details()
    return all(reported[k] == v for k, v in planted.detail if k in reported)


@dataclass
class Score:
    found: list[Finding] = field(default_factory=list)
    missed: list[Finding] = field(default_factory=list)
    extra: list[Finding] = field(default_factory=list)  # reported but not planted: real or noise

    @property
    def recall(self) -> float:
        total = len(self.found) + len(self.missed)
        return len(self.found) / total if total else 1.0


def score_findings(planted: list[Finding], reported: list[Finding]) -> Score:
    score = Score()
    for p in planted:
        (score.found if any(matches(p, r) for r in reported) else score.missed).append(p)
    score.extra = [r for r in reported if not any(matches(p, r) for p in planted)]
    return score


def findings_from_insights(insights) -> list[Finding]:
    """What the insight engine (app.insights) reports, in the shared vocabulary."""
    return [finding(m.kind, *m.columns, **m.detail) for i in insights for m in i.family()]


def findings_from_profile(df: pd.DataFrame, profile: Profile) -> list[Finding]:
    """What the current profile (generate_insights) reports, in the shared vocabulary."""
    found = []
    for c in profile.correlations:
        strongest = c.pearson if abs(c.pearson) >= abs(c.spearman) else c.spearman
        found.append(finding("correlation", c.a, c.b, sign="+" if strongest > 0 else "-"))
    for g in profile.group_means:
        means = df.groupby(g.category)[g.numeric].mean()
        found.append(finding("segment_gap", g.numeric, g.category, high=means.idxmax(), low=means.idxmin()))
    for c in profile.concentrations:
        found.append(finding("association", c.column, c.other))
    for column in profile.irregular:
        found.append(finding("outliers", column))
    # the profile lists every column with missing values and any duplicated rows
    for column in df.columns[df.isna().any()]:
        found.append(finding("missing", column))
    if df.duplicated().any():
        found.append(finding("duplicates"))
    # for each date column it reports the busiest weekday (row counts only)
    for column in profile.columns_of("date"):
        dates = parse_dates(df[column])
        if dates is not None and dates.notna().any():
            found.append(finding("seasonality", column, period="weekday", peak=dates.dt.day_name().value_counts().idxmax()))
    return found
