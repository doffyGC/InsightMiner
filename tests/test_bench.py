import numpy as np
import pandas as pd
import pytest

from app.bench import load, run_bench, score_semantics
from app.bench.datasets import GENERATORS, all_datasets, role
from app.bench.findings import finding, matches, score_findings
from app.semantic import infer_semantics
from app.tools.generate_insights import parse_dates

DATASETS = {d.name: d for d in all_datasets()}


@pytest.fixture(scope="module")
def loaded():
    return {name: load(d) for name, d in DATASETS.items()}


def test_generators_are_deterministic():
    for make in GENERATORS:
        pd.testing.assert_frame_equal(make().df, make().df)


def test_columns_and_expectations_agree():
    for d in DATASETS.values():
        assert set(d.df.columns) == set(d.columns), d.name
        for f in d.planted:
            assert f.columns <= set(d.df.columns), (d.name, f.describe())


def test_loading_keeps_numbers_and_dates(loaded):
    for name, d in DATASETS.items():
        df = loaded[name]
        for column, exp in d.columns.items():
            if exp.roles == {"measure"}:
                assert pd.api.types.is_numeric_dtype(df[column]), (name, column, df[column].dtype)
            if exp.roles == {"time"}:
                assert parse_dates(df[column]) is not None, (name, column)


def series_for(df, column):
    dates = parse_dates(df[column])
    return dates.reindex(df.index) if dates is not None else df[column]


# the planted effects must really be in the data, or the bench measures nothing
def check_planted(df: pd.DataFrame, f) -> bool:
    cols, detail = sorted(f.columns), f.details()
    if f.kind == "segment_gap":
        numeric = next(c for c in cols if pd.api.types.is_numeric_dtype(df[c]) and df[c].nunique() > 2)
        group = next(c for c in cols if c != numeric)
        means = df.groupby(group)[numeric].mean()
        return (("high" not in detail or str(means.idxmax()) == detail["high"])
                and ("low" not in detail or str(means.idxmin()) == detail["low"])
                and means.max() - means.min() > 0.2 * df[numeric].std())
    if f.kind == "correlation":
        rho = df[cols[0]].corr(df[cols[1]], method="spearman")
        return abs(rho) >= 0.3 and (rho > 0) == (detail["sign"] == "+")
    if f.kind in ("trend", "change_point", "seasonality"):
        time = next(c for c in cols if parse_dates(df[c]) is not None)
        dates = series_for(df, time)
        measure = next((c for c in cols if c != time), None)
        values = df[measure] if measure else pd.Series(1, index=df.index)
        if f.kind == "trend":
            monthly = values.groupby(dates.dt.to_period("M")).agg("mean" if measure != "revenue" else "sum")
            slope = np.polyfit(np.arange(len(monthly)), monthly.to_numpy(float), 1)[0]
            return (slope > 0) == (detail["direction"] == "up")
        if f.kind == "seasonality":
            key = dates.dt.day_name() if detail["period"] == "weekday" else dates.dt.hour.astype(str)
            by = values.groupby(key).agg("mean" if measure else "sum")
            return str(by.idxmax()) == detail["peak"]
        halves = values.groupby(dates >= dates.min() + (dates.max() - dates.min()) * 0.6).mean()
        return abs(halves[True] - halves[False]) > 0.1 * values.std()
    if f.kind == "pareto":
        dim, measure = (cols[0], cols[1]) if not pd.api.types.is_numeric_dtype(df[cols[0]]) else (cols[1], cols[0])
        totals = df.groupby(dim)[measure].sum().sort_values(ascending=False)
        return totals.head(max(1, len(totals) // 5)).sum() / totals.sum() >= 0.6
    if f.kind == "association":
        table = pd.crosstab(df[cols[0]], df[cols[1]], normalize="columns")
        return (table.max(axis=1) - table.min(axis=1)).max() > 0.2
    if f.kind == "outliers":
        s = df[cols[0]]
        if "within" in detail:  # contextual outliers: extreme for their own group
            groups = s.groupby(df[detail["within"]])
            return ((s - groups.transform("median")).abs() > 5 * groups.transform("std")).any()
        return (s - s.median()).abs().max() > 5 * s.std()
    if f.kind == "missing":
        return df[cols[0]].isna().mean() > 0.05
    if f.kind == "duplicates":
        return df.duplicated().sum() > 0
    raise AssertionError(f"no check for {f.kind}")


@pytest.mark.parametrize("name", DATASETS)
def test_planted_effects_are_real(loaded, name):
    df = loaded[name]
    failing = [f.describe() for f in DATASETS[name].planted if not check_planted(df, f)]
    assert not failing


def test_matching_uses_kind_columns_and_shared_details():
    planted = finding("segment_gap", "receita", "regiao", high="Sul")

    assert matches(planted, finding("segment_gap", "regiao", "receita", high="Sul", low="Norte"))
    assert matches(planted, finding("segment_gap", "regiao", "receita"))  # detail not reported: not held against it
    assert not matches(planted, finding("segment_gap", "regiao", "receita", high="Norte"))
    assert not matches(planted, finding("correlation", "regiao", "receita"))
    assert not matches(planted, finding("segment_gap", "canal", "receita", high="Sul"))


def test_score_findings():
    planted = [finding("missing", "a"), finding("duplicates")]
    score = score_findings(planted, [finding("missing", "a"), finding("outliers", "b")])

    assert [f.kind for f in score.found] == ["missing"]
    assert [f.kind for f in score.missed] == ["duplicates"]
    assert [f.kind for f in score.extra] == ["outliers"]
    assert score.recall == 0.5


def test_unknown_finding_kind():
    with pytest.raises(ValueError):
        finding("vibes", "a")


def test_score_semantics_counts_accepted_roles():
    df = pd.DataFrame({"receita": [1.0, 2.0, 3.0], "loja": ["a", "b", "a"]})
    semantics = infer_semantics(df, use_llm=False)
    expected = {"receita": role("measure", agg="mean", better=True), "loja": role("dimension", "identifier")}

    score = score_semantics(semantics, expected)

    assert score.roles == (2, 2)
    assert score.aggregation == (0, 1)       # the heuristic sums revenue
    assert score.higher_is_better == (1, 1)
    assert score.mistakes == ["receita: aggregation sum, expected mean"]


def test_heuristic_bench_does_not_regress():
    """Floors from the current engine: raise them as it improves, never lower them."""
    results = run_bench(use_llm=False)
    roles = sum(r.semantics.roles[0] for r in results) / sum(r.semantics.roles[1] for r in results)
    found = sum(len(r.insights.found) for r in results)
    planted = sum(len(r.insights.found) + len(r.insights.missed) for r in results)

    assert roles >= 0.95
    assert found == planted == 34
    assert not [f for r in results for f in r.false_positives]
    assert not [e for r in results for e in r.errors]


def test_old_profile_engine_still_runs():
    results = run_bench(use_llm=False, only="ecommerce", engine="profile")
    assert len(results[0].insights.found) >= 3
