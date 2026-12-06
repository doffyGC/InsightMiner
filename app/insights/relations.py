"""Findings between measures: correlations, and extreme values (globally or within their group)."""
import numpy as np
import pandas as pd
from scipy import stats

from app.insights.model import ChartData, Insight, fmt, pct, reliability
from app.insights.time import eta_squared
from app.semantic import DatasetSemantics

ALPHA = 0.001
MIN_ROWS = 30
MIN_RHO = 0.3
PEARSON_GAP = 0.3       # Pearson far from Spearman: a few extreme values distort Pearson
SCATTER_POINTS = 400
EXTREME_IQR = 3.0       # "far out" values, not the usual 1.5 IQR whiskers
MAX_OUTLIER_SHARE = 0.05
CONTEXT_ETA = 0.3       # a dimension that explains this much of a measure defines its "normal" range
MIN_DISTINCT = 10
HISTOGRAM_BINS = 30


def find_correlations(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    measures = [m for m in semantics.measures if df[m].nunique() > 2]
    for i, a in enumerate(measures):
        for b in measures[i + 1:]:
            frame = df[[a, b]].dropna()
            if len(frame) < MIN_ROWS:
                continue
            rho, p = stats.spearmanr(frame[a], frame[b])
            if not (np.isfinite(rho) and p < ALPHA and abs(rho) >= MIN_RHO):
                continue
            pearson = frame[a].corr(frame[b])
            strength = "strong" if abs(rho) >= 0.7 else "moderate" if abs(rho) >= 0.4 else "weak"
            direction = "positive" if rho > 0 else "negative"
            title = (f"{strength.capitalize()} {direction} relationship between {a} and {b} "
                     f"(Spearman {rho:.2f}, Pearson {pearson:.2f}): when {a} is higher, {b} tends to be "
                     f"{'higher' if rho > 0 else 'lower'}.")
            if abs(pearson - rho) >= PEARSON_GAP:
                title += " Extreme values distort Pearson here; Spearman reflects most rows."
            sample = frame.sample(min(len(frame), SCATTER_POINTS), random_state=0)
            rows = [{"x": float(x), "y": float(y)} for x, y in zip(sample[a], sample[b])]
            found.append(Insight(
                "correlation", (a, b), title,
                facts={"spearman": rho, "pearson": pearson, "rows": len(frame)},
                effect=abs(rho), reliability=reliability(p, len(frame)),
                detail={"sign": "+" if rho > 0 else "-"},
                chart=ChartData("scatter", "x", "y", rows, x_label=a, y_label=b),
                evidence=f'df["{a}"].corr(df["{b}"], method="spearman")',
            ))
    return found


def extreme(values: pd.Series, groups: pd.Series | None = None) -> pd.Series:
    """Boolean mask of values beyond 3 IQR from the quartiles (of their own group, if given)."""
    if groups is None:
        q1, q3 = values.quantile(0.25), values.quantile(0.75)
    else:
        grouped = values.groupby(groups)
        q1, q3 = grouped.transform(lambda s: s.quantile(0.25)), grouped.transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    return ((values < q1 - EXTREME_IQR * iqr) | (values > q3 + EXTREME_IQR * iqr)) & (iqr > 0)


def histogram(values: pd.Series) -> list[dict]:
    counts, edges = np.histogram(values, bins=HISTOGRAM_BINS)
    return [{"from": float(lo), "to": float(hi), "count": int(c)} for lo, hi, c in zip(edges[:-1], edges[1:], counts)]


def context_dimension(df: pd.DataFrame, semantics: DatasetSemantics, measure: str) -> str | None:
    """The dimension that best explains the measure, if it explains a lot (location for temperature)."""
    best, best_eta = None, CONTEXT_ETA
    for dim in semantics.dimensions:
        if not 2 <= df[dim].nunique() <= 50:
            continue
        frame = df[[dim, measure]].dropna()
        eta = eta_squared(frame[measure], frame[dim])
        if eta >= best_eta:
            best, best_eta = dim, eta
    return best


def find_outliers(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    for measure in semantics.measures:
        values = df[measure].dropna()
        if values.nunique() < MIN_DISTINCT:
            continue
        candidates = [(None, extreme(values))]
        if (dim := context_dimension(df, semantics, measure)) is not None:
            frame = df[[dim, measure]].dropna()
            candidates.append((dim, extreme(frame[measure], frame[dim]).reindex(values.index, fill_value=False)))
        for within, mask in candidates:
            count = int(mask.sum())
            share = count / len(values)
            if count == 0 or share > MAX_OUTLIER_SHARE:
                continue
            examples = values[mask].sort_values(key=lambda s: (s - values.median()).abs(), ascending=False).head(3)
            where = f" for their {within}" if within else ""
            title = (f"{measure} has {count} extreme values{where} ({pct(share)} of rows), e.g. "
                     f"{', '.join(fmt(v) for v in examples)}, against a median of {fmt(values.median())}.")
            found.append(Insight(
                "outliers", (measure,), title,
                facts={"count": count, "share": share, "median": values.median(),
                       "examples": [float(v) for v in examples]},
                effect=0.4 + min(0.4, share * 8), reliability=reliability(None, len(values)),
                detail={"within": within} if within else {},
                chart=ChartData("histogram", "from", "count", histogram(values), x_label=measure, y_label="rows"),
                evidence=(f'df["{measure}"].quantile([0.25, 0.75])' if within is None
                          else f'df.groupby("{within}")["{measure}"].quantile([0.25, 0.75])'),
            ))
    return found
