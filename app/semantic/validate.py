"""
Checks an LLM proposal against the data. The LLM only proposes: a role the data can't support
falls back to the heuristic guess, and a KPI is kept only if code can compute it. Every rejection
is written to `notes`, so nothing is dropped silently.
"""
import math

import pandas as pd

from app.semantic.heuristics import strip_accents
from app.semantic.model import AGGREGATIONS, KPI, KPI_AGGREGATIONS, OPERATORS, ROLES, ColumnSemantics, Condition
from app.tools.generate_insights import column_kind

MAX_KPIS = 8


class InvalidKPI(ValueError):
    pass


def role_fits(role: str, series: pd.Series) -> str | None:
    """None if the data can play `role`, else the reason it can't."""
    s = series.dropna()
    if role == "empty":
        return None if s.empty else "the column has values"
    if s.empty:
        return "the column is empty"
    numeric = pd.api.types.is_numeric_dtype(s)
    if role == "measure" and not numeric:
        return "values are not numbers"
    if role == "time":
        is_year = numeric and pd.api.types.is_integer_dtype(s) and s.between(1900, 2100).all()
        if not (is_year or pd.api.types.is_datetime64_any_dtype(s) or column_kind(series)[0] == "date"):
            return "values are not dates or years"
    if role == "text" and numeric:
        return "values are numbers"
    if role not in ROLES:
        return f"unknown role '{role}'"
    return None


def normalize_value(value) -> str:
    return strip_accents(str(value)).strip().lower()


def convert_values(series: pd.Series, raw: list) -> list:
    """Map proposed values to the column's real values; tolerate case and accents, never guess further."""
    s = series.dropna()
    if pd.api.types.is_numeric_dtype(s):
        try:
            values = [float(v) for v in raw]
        except (TypeError, ValueError):
            raise InvalidKPI(f"values {raw} are not numbers")
        missing = [v for v in values if not (s == v).any()]
    else:
        real = {normalize_value(v): v for v in s.unique()}
        values = [real.get(normalize_value(v), v) for v in raw]
        missing = [v for v in values if normalize_value(v) not in real]
    if missing:
        raise InvalidKPI(f"{missing} not found in column '{series.name}'")
    return values


def build_condition(df: pd.DataFrame, column: str, op: str, values: list) -> Condition:
    if column not in df.columns:
        raise InvalidKPI(f"unknown column '{column}'")
    if op not in OPERATORS:
        raise InvalidKPI(f"unknown operator '{op}'")
    if not values:
        raise InvalidKPI(f"no values to compare '{column}' with")
    return Condition(column, op, convert_values(df[column], list(values)))


def mask(df: pd.DataFrame, conditions: list[Condition]) -> pd.Series:
    keep = pd.Series(True, index=df.index)
    for c in conditions:
        hit = df[c.column].isin(c.values)
        keep &= hit if c.op == "in" else ~hit & df[c.column].notna()
    return keep


def compute_kpi(df: pd.DataFrame, kpi: KPI) -> float:
    rows = df[mask(df, kpi.where)]
    if kpi.aggregation == "count":
        return float(len(rows))
    if kpi.aggregation == "share":
        if not kpi.match:
            raise InvalidKPI("a share needs `match` conditions")
        if rows.empty:
            raise InvalidKPI("no rows left after `where`")
        return float(mask(rows, kpi.match).mean())
    if kpi.column not in df.columns:
        raise InvalidKPI(f"unknown column '{kpi.column}'")
    if kpi.aggregation == "nunique":
        return float(rows[kpi.column].nunique())
    if kpi.aggregation not in ("sum", "mean", "median"):
        raise InvalidKPI(f"unknown aggregation '{kpi.aggregation}'")
    if not pd.api.types.is_numeric_dtype(df[kpi.column]):
        raise InvalidKPI(f"'{kpi.column}' is not numeric")
    return float(getattr(rows[kpi.column], kpi.aggregation)())


def check_kpi(df: pd.DataFrame, kpi: KPI, columns: dict[str, ColumnSemantics]) -> KPI:
    """Compute the KPI and refuse what is computable but meaningless (summing a temperature)."""
    if kpi.aggregation not in KPI_AGGREGATIONS:
        raise InvalidKPI(f"unknown aggregation '{kpi.aggregation}'")
    if kpi.aggregation == "sum" and columns.get(kpi.column) and columns[kpi.column].aggregation == "mean":
        raise InvalidKPI(f"'{kpi.column}' should be averaged, not summed")
    value = compute_kpi(df, kpi)
    if not math.isfinite(value):
        raise InvalidKPI("the result is not a number (no rows?)")
    kpi.value = value
    return kpi


def merge_column(series: pd.Series, proposed: ColumnSemantics, fallback: ColumnSemantics, notes: list[str]) -> ColumnSemantics:
    if reason := role_fits(proposed.role, series):
        notes.append(f"'{proposed.name}': kept '{fallback.role}' instead of '{proposed.role}' ({reason}).")
        return fallback
    if proposed.role == "measure":
        if proposed.aggregation not in AGGREGATIONS:
            proposed.aggregation = fallback.aggregation if fallback.aggregation in AGGREGATIONS else "mean"
    else:
        proposed.aggregation = None
    return proposed
