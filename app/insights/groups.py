"""Findings across groups: measures that differ by segment, uneven combinations, concentration."""
import math

import numpy as np
import pandas as pd
from scipy import stats

from app.insights.model import ChartData, Insight, fmt, pct, reliability
from app.insights.time import eta_squared
from app.semantic import DatasetSemantics

ALPHA = 0.001
MAX_GROUPS = 50            # dimensions with more values are not compared group by group
MIN_GROUP_ROWS = 5
MIN_GAP_ETA = 0.02         # share of the measure's variance explained by the groups
MIN_GAP_SWING = 0.10       # highest vs lowest group, relative to the overall mean
MIN_CRAMER_V = 0.10
STRUCTURAL_V = 0.95        # above this one dimension determines the other (sensor -> location)
NEAR_STRUCTURAL_V = 0.9    # almost determines: true, but often a derived column, so ranked low
STRUCTURAL_ETA = 0.95      # a measure fully explained by a dimension is a lookup table
FIXED_EFFECT = 0.35        # true and useful to know, but ranked below real differences
MAX_LISTED = 6
MIN_EXPECTED_PER_CELL = 5  # chi-square needs enough rows per combination
MIN_LIFT = 1.5
PARETO_TOP = 0.2           # "the top 20%..."
MIN_PARETO_SHARE = 0.6     # "...hold at least 60%"
MIN_PARETO_ENTITIES = 10
CHART_GROUPS = 15
CHART_CELLS = 12


def groupable(df: pd.DataFrame, semantics: DatasetSemantics) -> list[str]:
    return [d for d in semantics.dimensions if 2 <= df[d].nunique() <= MAX_GROUPS]


def label(value) -> str:
    """Group labels as text; 1.0 from a 0/1 column reads as 1."""
    if isinstance(value, (float, np.floating)) and float(value).is_integer():
        return str(int(value))
    return str(value)


def find_segment_gaps(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    for dim in groupable(df, semantics):
        for measure in semantics.measures:
            frame = df[[dim, measure]].dropna()
            sizes = frame[dim].value_counts()
            keep = sizes[sizes >= max(MIN_GROUP_ROWS, 0.005 * len(frame))].index
            frame = frame[frame[dim].isin(keep)]
            if frame[dim].nunique() < 2 or frame[measure].nunique() < 2:
                continue
            groups = [g.to_numpy() for _, g in frame.groupby(dim)[measure]]
            p = stats.kruskal(*groups).pvalue
            eta = eta_squared(frame[measure], frame[dim])
            means = frame.groupby(dim)[measure].mean().sort_values(ascending=False)
            overall = frame[measure].mean()
            spread = means.iloc[0] - means.iloc[-1]
            swing = spread / abs(overall) if overall else spread / frame[measure].std()
            if not (p < ALPHA and eta >= MIN_GAP_ETA and swing >= MIN_GAP_SWING):
                continue
            high, low = label(means.index[0]), label(means.index[-1])
            # the dimension fixes the value (a price list per plan, or pclass 1/2/3 recoding class):
            # worth stating, but it is a lookup table rather than a discovery
            fixed = eta >= STRUCTURAL_ETA
            if fixed:
                values = ", ".join(f"{label(g)} {fmt(v)}" for g, v in means.head(MAX_LISTED).items())
                more = f" (+{len(means) - MAX_LISTED} more)" if len(means) > MAX_LISTED else ""
                title = f"{measure} is practically fixed for each {dim}: {values}{more}."
            else:
                ratio = f", {means.iloc[0] / means.iloc[-1]:.1f}x" if means.iloc[-1] > 0 else ""
                title = (f"Average {measure} varies by {dim}: highest for {high} ({fmt(means.iloc[0])}) and lowest "
                         f"for {low} ({fmt(means.iloc[-1])}{ratio}), against {fmt(overall)} overall; "
                         f"{dim} explains {pct(eta)} of the variation in {measure}.")
            counts = frame[dim].value_counts()
            rows = [{"group": label(g), "value": float(v), "rows": int(counts[g])}
                    for g, v in means.head(CHART_GROUPS).items()]
            found.append(Insight(
                "segment_gap", (measure, dim), title,
                facts={"high": high, "high_value": means.iloc[0], "low": low, "low_value": means.iloc[-1],
                       "overall": overall, "eta_squared": eta, "groups": len(means)},
                effect=FIXED_EFFECT if fixed else min(1.0, math.sqrt(eta)), reliability=reliability(p, len(frame)),
                detail={"high": high, "low": low},
                chart=ChartData("bar", "group", "value", rows, x_label=dim, y_label=f"average {measure}"),
                evidence=f'df.groupby("{dim}")["{measure}"].mean().sort_values()',
            ))
    return found


def cramers_v(table: pd.DataFrame) -> tuple[float, float]:
    chi2, p, _, _ = stats.chi2_contingency(table, correction=False)
    k = min(table.shape) - 1
    return (math.sqrt(chi2 / (table.to_numpy().sum() * k)) if k else 0.0), p


def find_associations(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    dims = groupable(df, semantics)
    for i, a in enumerate(dims):
        for b in dims[i + 1:]:
            table = pd.crosstab(df[a], df[b])
            if table.shape[0] < 2 or table.shape[1] < 2:
                continue
            if table.to_numpy().sum() / table.size < MIN_EXPECTED_PER_CELL:
                continue
            v, p = cramers_v(table)
            if not (p < ALPHA and MIN_CRAMER_V <= v < STRUCTURAL_V):
                continue
            # the combination that stands out the most, backed by enough rows
            share = table.div(table.sum(axis=1), axis=0)
            overall = table.sum(axis=0) / table.to_numpy().sum()
            lift = (share / overall).where(table >= MIN_GROUP_ROWS)
            stacked = lift.stack()
            if stacked.empty or stacked.max() < MIN_LIFT:
                continue
            (row, col) = stacked.idxmax()
            near = v >= NEAR_STRUCTURAL_V
            relation = f"{a} almost determines {b}" if near else f"{a} and {b} are related"
            title = (f"{relation} (Cramér's V {v:.2f}): among {a} = {label(row)}, "
                     f"{b} = {label(col)} is {pct(share.loc[row, col])} against {pct(overall[col])} overall "
                     f"({int(table.loc[row, col])} rows).")
            top_rows = table.sum(axis=1).nlargest(CHART_CELLS).index
            top_cols = table.sum(axis=0).nlargest(CHART_CELLS).index
            rows = [{"x": label(r), "y": label(c), "value": float(share.loc[r, c])} for r in top_rows for c in top_cols]
            found.append(Insight(
                "association", (a, b), title,
                facts={"cramers_v": v, "row": label(row), "col": label(col), "share": share.loc[row, col],
                       "overall_share": overall[col], "rows": table.loc[row, col]},
                effect=FIXED_EFFECT if near else min(1.0, v * 1.5), reliability=reliability(p, int(table.to_numpy().sum())),
                detail={"row": label(row), "col": label(col)},
                chart=ChartData("heatmap", "x", "value", rows, x_label=a, y_label=b, series="y"),
                evidence=f'pd.crosstab(df["{a}"], df["{b}"], normalize="index")',
            ))
    return found


def entity_columns(df: pd.DataFrame, semantics: DatasetSemantics) -> list[str]:
    """Columns naming things that can concentrate value: repeated identifiers and long dimensions."""
    entities = []
    for name, c in semantics.columns.items():
        distinct = df[name].nunique()
        if distinct < MIN_PARETO_ENTITIES:
            continue
        repeated_id = c.role == "identifier" and distinct <= 0.5 * df[name].notna().sum()
        if (repeated_id or c.role == "dimension") and not any(mirrors(df, name, e) for e in entities):
            entities.append(name)
    return entities


def mirrors(df: pd.DataFrame, a: str, b: str) -> bool:
    """True when `a` and `b` name the same things one to one (a customer and their zip code)."""
    if df[a].nunique() != df[b].nunique():
        return False
    pairs = df[[a, b]].dropna()
    return pairs.groupby(a)[b].nunique().max() == 1 and pairs.groupby(b)[a].nunique().max() == 1


def find_pareto(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    additive = [m for m in semantics.measures
                if semantics.columns[m].aggregation == "sum" and (df[m].dropna() >= 0).all()]
    for entity in entity_columns(df, semantics):
        for measure in [None] + additive:
            totals = (df.groupby(entity).size() if measure is None else df.groupby(entity)[measure].sum())
            totals = totals.sort_values(ascending=False)
            if totals.sum() <= 0:
                continue
            top = max(1, math.ceil(PARETO_TOP * len(totals)))
            share = totals.head(top).sum() / totals.sum()
            if share < MIN_PARETO_SHARE:
                continue
            what = "rows" if measure is None else f"total {measure}"
            leaders = ", ".join(f"{label(k)} ({pct(v / totals.sum())})" for k, v in totals.head(3).items())
            title = (f"{top} of {len(totals)} {entity} values ({pct(top / len(totals))}) account for "
                     f"{pct(share)} of {what}; the largest are {leaders}.")
            cumulative = totals.cumsum() / totals.sum()
            rows = [{"entity": label(k), "value": float(v), "cumulative_share": float(cumulative[k])}
                    for k, v in totals.head(20).items()]
            found.append(Insight(
                "pareto", (entity,) + ((measure,) if measure else ()), title,
                facts={"entities": len(totals), "top": top, "share": share},
                effect=(share - PARETO_TOP) / (1 - PARETO_TOP) * (0.8 if measure is None else 1.0),
                reliability=reliability(None, len(df)),
                chart=ChartData("pareto", "entity", "value", rows, x_label=entity, y_label=what),
                evidence=(f'df.groupby("{entity}").size()' if measure is None
                          else f'df.groupby("{entity}")["{measure}"].sum()') + ".sort_values(ascending=False)",
            ))
    return found
