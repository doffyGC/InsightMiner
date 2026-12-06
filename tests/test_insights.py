import json

import numpy as np
import pandas as pd
import pytest

import app.insights as engine
from app.insights import find_insights
from app.insights.model import Insight, fmt, pct
from app.semantic import infer_semantics

rng = np.random.default_rng(42)


def kinds(df: pd.DataFrame) -> dict[str, list[Insight]]:
    found = {}
    for i in find_insights(df).all():
        found.setdefault(i.kind, []).append(i)
    return found


def daily(n_days: int, start: str = "2025-01-01") -> pd.Series:
    return pd.Series(pd.date_range(start, periods=n_days, freq="D"))


def noise_frame(n: int = 1500) -> pd.DataFrame:
    return pd.DataFrame({
        "data": pd.Series(rng.choice(pd.date_range("2025-01-01", "2025-12-31"), n)).dt.strftime("%d/%m/%Y"),
        "grupo": rng.choice(list("ABCD"), n),
        "canal": rng.choice(["Loja", "Online", "App"], n),
        "valor": rng.normal(100, 10, n).round(2),
        "peso": rng.uniform(1, 9, n).round(2),
    })


def test_pure_noise_has_no_patterns():
    found = kinds(noise_frame())
    assert not set(found) & {"trend", "change_point", "seasonality", "segment_gap", "correlation", "pareto", "association"}


def test_trend_up_with_numbers():
    days = daily(200)
    df = pd.DataFrame({"data": days.dt.strftime("%Y-%m-%d"),
                       "receita": (100 + np.arange(200) * 1.0 + rng.normal(0, 5, 200)).round(2)})

    trend = kinds(df)["trend"][0]

    assert trend.columns == ("data", "receita")
    assert trend.detail["direction"] == "up" and trend.detail["agg"] == "sum"
    assert trend.facts["change"] > 1
    assert "Total receita per day went up" in trend.title
    assert trend.chart.kind == "line" and len(trend.chart.rows) > 20


def test_level_shift_is_a_change_point_not_a_trend():
    days = daily(240)
    wait = rng.normal(30, 3, 240) + np.where(np.arange(240) >= 150, 15, 0)
    df = pd.DataFrame({"data": days.dt.strftime("%d/%m/%Y"), "tempo_espera": wait.round(1)})

    shift = next(i for i in kinds(df)["change_point"] if i.columns == ("data", "tempo_espera"))

    assert shift.detail["direction"] == "up"
    assert abs(pd.Timestamp(shift.detail["at"]) - days[150]).days <= 3
    assert shift.facts["after"] - shift.facts["before"] == pytest.approx(15, abs=1.5)
    assert shift.chart.marks["change_at"] == shift.detail["at"]


def test_linear_trend_is_not_a_change_point():
    days = daily(240)
    df = pd.DataFrame({"data": days.dt.strftime("%d/%m/%Y"), "nivel": (100 - np.arange(240) * 0.2).round(2)})

    found = kinds(df)
    assert "trend" in found
    assert not [i for i in found.get("change_point", []) if "nivel" in i.columns]


def test_weekday_seasonality_of_row_counts():
    days = pd.date_range("2025-01-01", "2025-06-30", freq="D")
    per_day = np.where(days.dayofweek == 0, 20, 5)  # Mondays are busy
    dates = np.repeat(days, per_day)
    df = pd.DataFrame({"data": pd.Series(dates).dt.strftime("%d/%m/%Y"), "x": rng.normal(0, 1, len(dates))})

    season = next(i for i in kinds(df)["seasonality"] if i.columns == ("data",))

    assert (season.detail["period"], season.detail["peak"]) == ("weekday", "Monday")
    assert [r["bucket"] for r in season.chart.rows][:2] == ["Monday", "Tuesday"]  # calendar order


def test_hourly_seasonality_of_an_average():
    hours = pd.Series(pd.date_range("2025-03-01", periods=24 * 20, freq="h"))
    temp = 20 + 5 * np.sin(2 * np.pi * (hours.dt.hour - 9) / 24) + rng.normal(0, 0.5, len(hours))
    df = pd.DataFrame({"momento": hours.dt.strftime("%Y-%m-%d %H:%M:%S"), "temperatura": temp.round(2)})

    season = next(i for i in kinds(df)["seasonality"] if i.columns == ("momento", "temperatura"))

    assert (season.detail["period"], season.detail["peak"]) == ("hour", "15")


def test_segment_gap_and_its_evidence():
    n = 600
    regiao = rng.choice(["Norte", "Sul", "Leste"], n)
    preco = np.where(regiao == "Sul", 80, 40) + rng.normal(0, 5, n)
    df = pd.DataFrame({"regiao": regiao, "preco": preco.round(2)})

    gap = kinds(df)["segment_gap"][0]

    assert gap.columns == ("preco", "regiao")
    assert gap.detail["high"] == "Sul"
    means = eval(gap.evidence, {"df": df})
    assert gap.facts["high_value"] == pytest.approx(means.max())
    assert {r["group"] for r in gap.chart.rows} == {"Norte", "Sul", "Leste"}


def test_gap_with_a_zero_group():
    n = 400
    plano = rng.choice(["SUS", "Particular"], n)
    df = pd.DataFrame({"plano": plano, "valor_consulta": np.where(plano == "SUS", 0.0, 300.0)})

    gap = kinds(df)["segment_gap"][0]

    assert gap.detail == {"high": "Particular", "low": "SUS"}
    assert "x," not in gap.title  # no ratio against zero


def test_correlation_sign():
    x = rng.uniform(0, 100, 300)
    df = pd.DataFrame({"temperatura": x.round(2), "umidade": (90 - 0.5 * x + rng.normal(0, 5, 300)).round(2)})

    corr = kinds(df)["correlation"][0]

    assert corr.detail == {"sign": "-"}
    assert corr.title.startswith("Strong negative relationship between temperatura and umidade")


def test_pareto_and_mirror_columns():
    n = 3000
    weights = rng.lognormal(0, 1.8, 200)
    cliente = rng.choice([f"C{i}" for i in range(200)], n, p=weights / weights.sum())
    cep = {f"C{i}": 10000 + i for i in range(200)}
    df = pd.DataFrame({"cliente_id": cliente, "cep": [cep[c] for c in cliente],
                       "receita": rng.uniform(10, 50, n).round(2)})

    paretos = kinds(df)["pareto"]

    assert {i.columns[0] for i in paretos} == {"cliente_id"}  # the zip code mirrors the customer
    revenue = next(i for i in paretos if i.columns == ("cliente_id", "receita"))
    assert revenue.facts["share"] >= 0.6
    assert revenue.chart.rows[-1]["cumulative_share"] <= 1


def test_association_but_not_structural_mapping():
    n = 1000
    sensor = rng.choice([f"S{i}" for i in range(6)], n)
    local = np.where(np.isin(sensor, ["S0", "S1", "S2"]), "Galpão", "Escritório")  # sensor -> place
    status = np.where((local == "Galpão") & (rng.random(n) < 0.5), "ALERTA", "OK")
    df = pd.DataFrame({"sensor": sensor, "local": local, "status": status})

    assoc = kinds(df)["association"]

    assert {tuple(sorted(i.columns)) for i in assoc} >= {("local", "status")}
    assert ("local", "sensor") not in {tuple(sorted(i.columns)) for i in assoc}


def test_contextual_outliers():
    n = 2000
    local = rng.choice(["Câmara Fria", "Galpão"], n)
    temp = np.where(local == "Câmara Fria", 4, 24) + rng.normal(0, 0.5, n)
    temp[:5] = np.where(local[:5] == "Câmara Fria", 20, 40)  # extreme for their own place
    df = pd.DataFrame({"local": local, "temperatura": temp.round(2)})

    outliers = kinds(df)["outliers"]

    assert any(i.detail.get("within") == "local" and i.facts["count"] >= 5 for i in outliers)


def monthly_passengers() -> pd.DataFrame:
    """Like seaborn's flights: year and month in separate columns, growth plus a July peak."""
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    rows = [(y, m, 100 + 30 * (y - 1950) + (60 if m == "Jul" else 0) + rng.normal(0, 3))
            for y in range(1950, 1962) for m in months]
    return pd.DataFrame(rows, columns=["year", "month", "passengers"]).round(1)


def test_year_and_month_columns_make_one_time_axis():
    found = kinds(monthly_passengers())

    trend = found["trend"][0]
    assert "monthly trend" in trend.title
    assert trend.chart.rows[1]["period"].month == 3  # monthly points, not one per year

    season = next(i for i in found["seasonality"] if i.columns == ("year", "passengers"))
    assert (season.detail["period"], season.detail["peak"]) == ("month", "July")  # found despite the strong growth


def test_yearly_data_has_no_weekday_or_month_pattern():
    df = pd.DataFrame({"ano": np.repeat(np.arange(2000, 2025), 40), "valor": rng.normal(100, 5, 25 * 40)})

    assert "seasonality" not in kinds(df)


def test_twin_measures_tell_one_story():
    n = 2000
    size = rng.uniform(0.2, 3, n)
    df = pd.DataFrame({"carat": size.round(3), "width": (size * 6.5 + rng.normal(0, 0.01, n)).round(3),
                       "price": (size ** 1.8 * 4000 * rng.lognormal(0, 0.25, n)).round(0)})

    leads = [i for i in find_insights(df).insights if i.kind == "correlation"]

    # carat~width (twins) and one story for price, not price~carat and price~width separately
    assert len(leads) == 2
    assert any("price" in i.columns and len(i.related) == 1 for i in leads)


def test_value_fixed_by_a_dimension_is_stated_but_ranked_low():
    n = 600
    plano = rng.choice(["SUS", "Particular", "Plano A"], n)
    df = pd.DataFrame({"plano": plano,
                       "valor": pd.Series(plano).map({"SUS": 0.0, "Particular": 350.0, "Plano A": 180.0}),
                       "espera": np.where(plano == "SUS", 60, 20) + rng.normal(0, 8, n)})

    gaps = {i.columns[0]: i for i in kinds(df)["segment_gap"]}

    assert gaps["valor"].title == "valor is practically fixed for each plano: Particular 350, Plano A 180, SUS 0."
    assert gaps["valor"].score < gaps["espera"].score


def test_quality_findings():
    df = pd.DataFrame({"a": [1.0, None, 3.0, 3.0] * 10, "b": ["x", "y", "z", "z"] * 10})

    found = kinds(df)

    assert found["missing"][0].title == "a is missing in 25% of rows (10 rows)."
    assert "duplicates" in found


def test_equivalent_insights_are_grouped_under_the_strongest():
    days = daily(300)
    rows_per_day = np.linspace(3, 9, 300).round().astype(int)
    dates = np.repeat(days, rows_per_day)
    n = len(dates)
    df = pd.DataFrame({"data": pd.Series(dates).dt.strftime("%d/%m/%Y"),
                       "quantidade": rng.integers(1, 4, n), "receita": rng.uniform(50, 60, n).round(2)})

    analysis = find_insights(df)
    trends = [i for i in analysis.insights if i.kind == "trend"]

    assert len(trends) == 1  # rows, quantity and revenue all go up: one story
    assert len(trends[0].family()) == 3
    assert all(r.score <= trends[0].score for r in trends[0].related)
    assert "   Also: " in analysis.text()


def test_ranking_prefers_kpi_columns():
    n = 800
    grupo = rng.choice(["A", "B"], n)
    df = pd.DataFrame({"grupo": grupo,
                       "receita": np.where(grupo == "A", 100, 60) + rng.normal(0, 10, n),
                       "outra": np.where(grupo == "A", 100, 60) + rng.normal(0, 10, n)})
    semantics = infer_semantics(df, use_llm=False)
    semantics.kpis = [k for k in semantics.kpis if k.column in (None, "receita")]

    gaps = find_insights(df, semantics).all()
    first = next(i for i in gaps if i.kind == "segment_gap")

    assert first.columns[0] == "receita"


def test_insights_serialize_to_json():
    df = noise_frame(400)
    df["receita"] = df["peso"] * 10 + rng.normal(0, 1, 400)
    df.loc[:30, "peso"] = None  # NaN must not leak into the JSON

    data = [i.to_dict() for i in find_insights(df).insights]

    assert data

    text = json.dumps(data)
    assert "NaN" not in text
    assert {"kind", "columns", "title", "facts", "score", "chart", "section", "related"} <= set(data[0])


def test_a_broken_detector_does_not_hide_the_others(monkeypatch):
    def broken(df, semantics):
        raise RuntimeError("boom")

    monkeypatch.setattr(engine, "DETECTORS", [broken] + engine.DETECTORS)
    df = pd.DataFrame({"a": [1.0, None] * 20})

    analysis = find_insights(df)

    assert analysis.errors == ["broken: RuntimeError: boom"]
    assert analysis.quality


def test_empty_and_tiny_datasets():
    assert find_insights(pd.DataFrame({"a": []})).insights == []
    assert not find_insights(pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "x"]})).analysis


@pytest.mark.parametrize("value, text", [(12345.678, "12,346"), (123.456, "123.46"), (7.0, "7"), (float("nan"), "n/a")])
def test_fmt(value, text):
    assert fmt(value) == text


def test_pct():
    assert (pct(0.074), pct(0.5)) == ("7.4%", "50%")
