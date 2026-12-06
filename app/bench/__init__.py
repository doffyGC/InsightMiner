"""
Benchmark across domains: does the engine understand columns it has never seen, and does it
find the insights planted in the data? Every dataset goes through the real CSV loader.
"""
import tempfile
import time
from dataclasses import dataclass, field

import pandas as pd

from app.bench.datasets import BenchDataset, Expected, all_datasets
from app.bench.findings import Finding, Score, findings_from_insights, findings_from_profile, score_findings
from app.insights import find_insights
from app.semantic import DatasetSemantics, infer_semantics
from app.services.dataframe_services import DataFrameService
from app.tools.generate_insights import profile_dataset


def load(dataset: BenchDataset) -> pd.DataFrame:
    """Write the dataset as CSV and read it back the way a user's file would be read."""
    with tempfile.TemporaryDirectory() as tmp:
        return DataFrameService().load_csv(str(dataset.write(tmp)))


@dataclass
class SemanticScore:
    roles: tuple[int, int] = (0, 0)             # (right, total)
    aggregation: tuple[int, int] = (0, 0)
    higher_is_better: tuple[int, int] = (0, 0)
    mistakes: list[str] = field(default_factory=list)


def ratio(pair: tuple[int, int]) -> str:
    return f"{pair[0]}/{pair[1]}"


def score_semantics(semantics: DatasetSemantics, expected: dict[str, Expected]) -> SemanticScore:
    score = SemanticScore()
    roles, aggs, better = [0, 0], [0, 0], [0, 0]
    for name, exp in expected.items():
        got = semantics.columns.get(name)
        if got is None:
            score.mistakes.append(f"{name}: missing")
            roles[1] += 1
            continue
        roles[1] += 1
        if got.role in exp.roles:
            roles[0] += 1
        else:
            score.mistakes.append(f"{name}: role {got.role}, expected {'/'.join(sorted(exp.roles))}")
        if exp.aggregation and got.role == "measure":
            aggs[1] += 1
            if got.aggregation in exp.aggregation:
                aggs[0] += 1
            else:
                score.mistakes.append(f"{name}: aggregation {got.aggregation}, expected {'/'.join(sorted(exp.aggregation))}")
        if exp.higher_is_better is not None:
            better[1] += 1
            if got.higher_is_better == exp.higher_is_better:
                better[0] += 1
            else:
                score.mistakes.append(f"{name}: higher_is_better {got.higher_is_better}, expected {exp.higher_is_better}")
    score.roles, score.aggregation, score.higher_is_better = tuple(roles), tuple(aggs), tuple(better)
    return score


# patterns, as opposed to data quality or extreme values: reporting one in pure noise is a false positive
PATTERN_KINDS = {"trend", "change_point", "seasonality", "segment_gap", "correlation", "pareto", "association"}
ENGINES = ("insights", "profile")


@dataclass
class DatasetResult:
    name: str
    domain: str
    rows: int
    semantics: SemanticScore
    insights: Score
    semantic_source: str
    notes: list[str] = field(default_factory=list)
    kpis: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    seconds: float = 0.0

    @property
    def false_positives(self) -> list[Finding]:
        """Patterns reported in a dataset where none were planted."""
        if self.insights.found or self.insights.missed:
            return []
        return [f for f in self.insights.extra if f.kind in PATTERN_KINDS]


def run_dataset(dataset: BenchDataset, use_llm: bool = False, propose=None, engine: str = "insights") -> DatasetResult:
    df = load(dataset)
    semantics = infer_semantics(df, use_llm=use_llm, propose=propose)
    start, errors = time.perf_counter(), []
    if engine == "profile":
        reported: list[Finding] = findings_from_profile(df, profile_dataset(df))
    else:
        analysis = find_insights(df, semantics)
        reported, errors = findings_from_insights(analysis.insights), analysis.errors
    return DatasetResult(
        dataset.name, dataset.domain, len(df),
        score_semantics(semantics, dataset.columns),
        score_findings(dataset.planted, reported),
        semantics.source, semantics.notes,
        [f"{k.name} = {k.value:g}" for k in semantics.kpis],
        errors, round(time.perf_counter() - start, 2),
    )


def run_bench(use_llm: bool = False, only: str = "", engine: str = "insights") -> list[DatasetResult]:
    return [run_dataset(d, use_llm, engine=engine) for d in all_datasets() if only.lower() in d.name.lower()]
