"""The LLM's proposal: what the dataset is about, what each column means and which KPIs matter."""
from typing import Literal

import pandas as pd
from agno.agent import Agent
from pydantic import BaseModel, Field

from app.core.llm import get_llm
from app.semantic.model import DatasetSemantics

SAMPLE_VALUES = 6
LANGUAGES = {"en": "English", "pt": "Brazilian Portuguese"}


class ConditionProposal(BaseModel):
    column: str
    op: Literal["in", "not in"]
    values: list[str] = Field(description="values written exactly as they appear in the data")


class ColumnProposal(BaseModel):
    name: str
    role: Literal["measure", "dimension", "time", "identifier", "text", "empty"]
    aggregation: Literal["sum", "mean"] | None = Field(None, description="measures only")
    unit: str | None = None
    higher_is_better: bool | None = None
    description: str = Field(description="what the column means, one short sentence")


class KPIProposal(BaseModel):
    name: str = Field(description="short label for a dashboard tile")
    aggregation: Literal["sum", "mean", "median", "count", "nunique", "share"]
    column: str | None = Field(None, description="the column aggregated; null for count and share")
    where: list[ConditionProposal] = Field(default_factory=list, description="filters applied first")
    match: list[ConditionProposal] = Field(default_factory=list, description="for share: the rows counted")
    higher_is_better: bool | None = None
    unit: str | None = None
    description: str = ""


class SemanticProposal(BaseModel):
    domain: str = Field(description="the business or research domain, a few words")
    row_grain: str = Field(description="what one row represents, e.g. 'one order'")
    summary: str = Field(description="what this dataset allows someone to analyze, 1-2 sentences")
    columns: list[ColumnProposal]
    kpis: list[KPIProposal] = Field(description="3 to 8 headline numbers, most important first")


def describe_column(name: str, series: pd.Series, guess: str) -> str:
    s = series.dropna()
    parts = [f"{series.dtype}", f"{series.isna().mean():.0%} missing", f"{s.nunique()} distinct"]
    if pd.api.types.is_numeric_dtype(s) and not s.empty:
        parts.append(f"min {s.min():g}, median {s.median():g}, max {s.max():g}")
        sample = s.drop_duplicates().head(SAMPLE_VALUES).tolist()
    else:
        sample = s.astype(str).value_counts().head(SAMPLE_VALUES).index.tolist()
    shown = ", ".join(repr(v if len(str(v)) <= 60 else str(v)[:60] + "…") for v in sample)
    return f"- {name}: {'; '.join(parts)}; values: {shown}; heuristic guess: {guess}"


def build_prompt(df: pd.DataFrame, heuristic: DatasetSemantics, context: str, language: str) -> str:
    columns = "\n".join(
        describe_column(name, df[name], c.role + (f" ({c.aggregation})" if c.aggregation else ""))
        for name, c in heuristic.columns.items()
    )
    user = f"\n# About the user and their goal\n{context}\n" if context.strip() else ""
    return f"""You are setting up an analysis of a dataset you have never seen. Work out what it is about
and what every column means, so the right charts and KPIs can be computed later by code.

Roles:
- measure: a quantity worth aggregating (money, counts, durations, scores, physical readings).
- dimension: a way to group rows (categories, regions, statuses, yes/no, ratings with few levels).
- time: when the row happened (dates, timestamps, a year column).
- identifier: names an entity (order id, customer code, zip code, phone). Never summed or averaged.
- text: free text such as comments. - empty: no values.

Aggregation (required for every measure, null for other roles): "sum" when adding rows gives a
meaningful total (revenue, freight value, quantities, weights shipped, hours worked, costs); "mean"
when only an average makes sense (prices, rates, percentages, ages, scores, temperatures,
durations, balances). It must agree with your KPIs: a KPI that sums a column needs "sum".
higher_is_better: true or false only when a higher value is clearly good or bad for the
business; otherwise null.

KPIs: the 3 to 8 headline numbers someone in this domain would look at first
{"(prioritize what helps the user's goal)" if user else ""}. Use only the columns listed, and in
conditions use values exactly as listed. "share" is the fraction of rows matching `match`
(e.g. no-show rate = share with match compareceu in ["Não"]).

Write names and descriptions in {LANGUAGES.get(language, "English")}; keep column names as they are.
{user}
# Dataset: {len(df)} rows, {df.shape[1]} columns
{columns}
"""


def propose_with_llm(df: pd.DataFrame, heuristic: DatasetSemantics, context: str = "",
                     language: str = "en", model=None) -> SemanticProposal:
    agent = Agent(model=model or get_llm(), output_schema=SemanticProposal, retries=2, delay_between_retries=1)
    proposal = agent.run(build_prompt(df, heuristic, context, language)).content
    if not isinstance(proposal, SemanticProposal):
        raise ValueError(f"unexpected model output: {str(proposal)[:200]}")
    return proposal
