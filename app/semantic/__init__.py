"""
The semantic layer: what a dataset is about and what each column means (measure, dimension,
time...), plus the KPIs worth showing. Everything downstream (insights, charts, dashboard)
reads roles from here instead of guessing from dtypes.

The LLM proposes, the data decides: see validate.py.
"""
from typing import Callable

import pandas as pd

from app.semantic.heuristics import default_kpis, heuristic_semantics
from app.semantic.llm import SemanticProposal, propose_with_llm
from app.semantic.model import KPI, ColumnSemantics, Condition, DatasetSemantics
from app.semantic.validate import MAX_KPIS, InvalidKPI, build_condition, check_kpi, compute_kpi, merge_column

Proposer = Callable[[pd.DataFrame, DatasetSemantics, str, str], SemanticProposal]


def valid_kpis(df: pd.DataFrame, kpis: list[KPI], columns: dict[str, ColumnSemantics]) -> list[KPI]:
    valid = []
    for kpi in kpis:
        try:
            valid.append(check_kpi(df, kpi, columns))
        except InvalidKPI:
            pass
    return valid


def from_proposal(df: pd.DataFrame, proposal: SemanticProposal, heuristic: DatasetSemantics) -> DatasetSemantics:
    notes: list[str] = []
    proposed = {}
    for c in proposal.columns:
        if c.name not in heuristic.columns:
            notes.append(f"Ignored column '{c.name}': not in the dataset.")
            continue
        proposed[c.name] = ColumnSemantics(c.name, c.role, c.aggregation, c.unit, c.higher_is_better,
                                           c.description, source="llm")

    columns = {}
    for name, fallback in heuristic.columns.items():
        if name in proposed:
            columns[name] = merge_column(df[name], proposed[name], fallback, notes)
        else:
            notes.append(f"'{name}': the model didn't describe it, kept the heuristic guess.")
            columns[name] = fallback

    # a KPI summing a measure whose aggregation the model left blank tells us the measure adds up;
    # an explicit "mean" is kept, and the sum KPI is then refused below
    explicit = {c.name: c.aggregation for c in proposal.columns}
    for k in proposal.kpis:
        column = columns.get(k.column) if k.column else None
        if (k.aggregation == "sum" and column is not None and column.role == "measure"
                and explicit.get(k.column) is None and column.aggregation != "sum"):
            column.aggregation = "sum"
            notes.append(f"'{k.column}': aggregation set to sum, as KPI '{k.name}' sums it.")

    kpis = []
    for k in proposal.kpis:
        try:
            kpi = KPI(
                k.name, k.aggregation, k.column,
                where=[build_condition(df, c.column, c.op, c.values) for c in k.where],
                match=[build_condition(df, c.column, c.op, c.values) for c in k.match],
                higher_is_better=k.higher_is_better, unit=k.unit, description=k.description,
            )
            kpis.append(check_kpi(df, kpi, columns))
        except InvalidKPI as e:
            notes.append(f"Dropped KPI '{k.name}': {e}.")
        if len(kpis) == MAX_KPIS:
            break
    if not kpis:
        kpis = valid_kpis(df, default_kpis(df, columns), columns)

    return DatasetSemantics(proposal.domain, proposal.row_grain, proposal.summary, columns, kpis, notes, source="llm")


def infer_semantics(df: pd.DataFrame, context: str = "", language: str = "en", use_llm: bool = True,
                    propose: Proposer | None = None) -> DatasetSemantics:
    """
    Roles and KPIs for `df`. `context` is what the user said about themselves and their goal.
    Without the LLM (or if it fails) the heuristic guess is returned, with the failure in `notes`.
    """
    heuristic = heuristic_semantics(df)
    heuristic.kpis = valid_kpis(df, heuristic.kpis, heuristic.columns)
    if not use_llm:
        return heuristic
    try:
        proposal = (propose or propose_with_llm)(df, heuristic, context, language)
    except Exception as e:
        heuristic.notes.append(f"LLM unavailable, using heuristics only ({type(e).__name__}: {e})"[:300])
        return heuristic
    return from_proposal(df, proposal, heuristic)


__all__ = ["infer_semantics", "compute_kpi", "DatasetSemantics", "ColumnSemantics", "KPI", "Condition"]
