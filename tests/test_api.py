import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.dashboard import Session, apply_filters, build_dashboard, insight_id
from app.api.i18n import num, pct
from app.api.server import app
from app.insights import find_insights
from app.semantic import infer_semantics

client = TestClient(app)


def session_of(df: pd.DataFrame) -> Session:
    return Session("teste", df, infer_semantics(df, use_llm=False), "upload")


@pytest.fixture
def sales():
    rng = np.random.default_rng(0)
    n = 400
    region = rng.choice(["Norte", "Sul", "Leste"], n)
    revenue = rng.gamma(2, 50, n) * np.where(region == "Norte", 3, 1)
    return pd.DataFrame({"regiao": region, "canal": rng.choice(["Loja", "Online"], n), "receita": revenue})


@pytest.mark.parametrize("value, lang, text", [
    (1234.5, "pt", "1.234"), (1234.5, "en", "1,234"), (3.75, "pt", "3,75"), (12.0, "pt", "12"), (None, "pt", "n/d"),
])
def test_numbers_are_formatted_per_language(value, lang, text):
    assert num(value, lang) == text


def test_percentages_per_language():
    assert pct(0.054, "pt") == "5,4%"
    assert pct(0.62, "en", signed=True) == "+62%"


def test_dashboard_in_portuguese_and_english(sales):
    pt = build_dashboard(session_of(sales), lang="pt")
    en = build_dashboard(session_of(sales), lang="en")

    gap = next(i for i in pt["insights"] if i["kind"] == "segment_gap")
    assert gap["headline"].startswith("Média de receita") and "regiao = Norte" in gap["headline"]
    assert gap["section"] == "segments" and gap["kind_label"] == "Segmento"
    assert next(i for i in en["insights"] if i["kind"] == "segment_gap")["headline"].startswith("Average receita")
    assert pt["kpis"][0]["name"] == "Linhas" and en["kpis"][0]["name"] == "Rows"
    assert pt["insights"][0]["relevance"] == 1


def test_numbers_in_headlines_come_from_the_facts(sales):
    gap = next(i for i in build_dashboard(session_of(sales), lang="en")["insights"] if i["kind"] == "segment_gap")
    ratio = gap["facts"]["high_value"] / gap["facts"]["low_value"]
    assert f"{ratio:.1f}×" in gap["headline"]


def test_filters_recompute_kpis_and_keep_ids_stable(sales):
    session = session_of(sales)
    full = build_dashboard(session, lang="pt")
    north = build_dashboard(session, {"regiao": ["Norte"]}, lang="pt")

    assert north["dataset"]["filtered_rows"] == (sales["regiao"] == "Norte").sum()
    assert north["kpis"][0]["value"] == north["dataset"]["filtered_rows"]
    # a single region can't differ from itself: the region finding leaves the board
    assert not any("regiao" in i["columns"] for i in north["insights"] if i["kind"] == "segment_gap")
    assert {o["column"] for o in full["filters"]["options"]} == {"regiao", "canal"}


def test_too_few_rows_after_filtering_warns_instead_of_analyzing(sales):
    tiny = sales.head(20).assign(regiao="Norte").copy()
    tiny.loc[tiny.index[:3], "regiao"] = "Sul"
    data = build_dashboard(session_of(tiny), {"regiao": ["Sul"]}, lang="en")
    assert data["insights"] == [] and "too few" in data["warnings"][0]


def test_apply_filters_compares_as_text():
    df = pd.DataFrame({"ano": [2023, 2024, 2024]})
    assert len(apply_filters(df, {"ano": ["2024"]})) == 2


def test_insight_ids_are_unique(sales):
    insights = find_insights(sales).all()
    ids = [insight_id(i) for i in insights]
    assert len(ids) == len(set(ids))


def test_sample_endpoint_round_trip():
    samples = client.get("/api/samples?lang=pt").json()
    assert {s["key"] for s in samples} >= {"ecommerce_orders", "ruido"}

    sid = client.post("/api/samples/vendas?lang=pt").json()["id"]
    data = client.post(f"/api/dashboard/{sid}", json={"lang": "pt", "filters": {"canal": ["Loja"]}}).json()
    assert data["dataset"]["name"] == "Vendas" and data["dataset"]["filtered_rows"] < data["dataset"]["rows"]
    assert client.post("/api/samples/vendas?lang=pt").json()["id"] == sid  # analyzed once


def test_upload_reads_brazilian_csv():
    csv = "data;valor;loja\n01/02/2025;10,5;A\n02/02/2025;20,25;B\n03/02/2025;1.200,00;A\n"
    response = client.post("/api/upload", files={"file": ("vendas br.csv", csv.encode("latin-1"))})
    data = client.post(f"/api/dashboard/{response.json()['id']}", json={"lang": "pt"}).json()

    assert data["dataset"]["name"] == "vendas br"
    assert {c["name"]: c["role"] for c in data["columns"]}["valor"] == "measure"
    assert data["warnings"]  # 3 rows: the board says the findings aren't reliable


@pytest.mark.parametrize("content, status", [(b"", 422), (b"   \n", 422)])
def test_upload_rejects_empty_files(content, status):
    assert client.post("/api/upload", files={"file": ("x.csv", content)}).status_code == status


def test_unknown_session_and_sample():
    assert client.post("/api/dashboard/nope", json={}).status_code == 404
    assert client.post("/api/samples/nope").status_code == 404


def test_kpis_carry_a_series_over_time():
    rng = np.random.default_rng(1)
    n = 600
    df = pd.DataFrame({
        "data": pd.date_range("2024-01-01", periods=n, freq="D").strftime("%d/%m/%Y"),
        "loja": rng.choice(["A", "B"], n),
        "valor": rng.gamma(2, 50, n),
    })
    data = build_dashboard(session_of(df), {}, "pt")
    timed = [k for k in data["kpis"] if k["series"]]
    assert timed and all(k["period"] for k in timed)
    assert all(len(k["series"]) >= 3 and set(k["series"][0]) == {"period", "value"} for k in timed)
    assert all(len(k["series"]) <= 60 for k in data["kpis"])


def test_no_time_axis_means_no_series(sales):
    data = build_dashboard(session_of(sales), {}, "pt")
    assert all(k["series"] == [] and k["period"] is None for k in data["kpis"])


@pytest.mark.parametrize("lang, opening", [("pt", "O conjunto"), ("en", "The teste dataset")])
def test_template_summary_uses_only_the_findings(sales, lang, opening):
    from app.api.summary import template_summary
    data = build_dashboard(session_of(sales), {}, lang)
    summary = template_summary(data)
    assert summary.source == "template" and summary.paragraphs[0].startswith(opening)
    assert f"**{data['insights'][0]['headline']}**" in summary.paragraphs[0]


def test_summary_falls_back_to_the_template_when_the_llm_fails(sales):
    from app.api.summary import write_summary
    data = build_dashboard(session_of(sales), {}, "pt")
    summary = write_summary(data, model=object())  # not a model: the agent fails
    assert summary.source == "template" and summary.error


def test_summary_endpoint_without_llm():
    sid = client.post("/api/samples/vendas?lang=pt").json()["id"]
    body = client.post(f"/api/summary/{sid}", json={"lang": "en", "llm": False}).json()
    assert body["source"] == "template" and body["paragraphs"] and body["unverified"] == []
    assert client.post("/api/summary/nope", json={"llm": False}).status_code == 404


def test_score_parts_multiply_to_the_score(sales):
    data = build_dashboard(session_of(sales), {}, "pt")
    for i in data["insights"]:
        assert i["effect"] * i["reliability"] * i["weight"] * i["boost"] == pytest.approx(i["score"], abs=1e-3)
    assert data["insights"][0]["relevance"] == 1
