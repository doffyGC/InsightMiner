import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.checkin import check_in
from app.api.dashboard import Session, build_dashboard
from app.api.server import app
from app.api.summary import profile_context, template_summary
from app.insights.model import Insight
from app.insights.profile import FOCUS_BOOST, GOALS, QUESTION_BOOST, Profile, columns_in, kinds_in, personalize
from app.semantic import infer_semantics

client = TestClient(app)
CLINIC = ["id_agendamento", "data_consulta", "unidade", "especialidade", "convenio", "compareceu",
          "idade_paciente", "dias_ate_consulta", "tempo_espera_min", "valor_consulta"]


def finding(kind: str, *columns: str, score: float = 0.5) -> Insight:
    return Insight(kind, columns, "t", {}, 0.5, 1.0, score=score)


@pytest.fixture
def session():
    rng = np.random.default_rng(0)
    n = 500
    unit = rng.choice(["Norte", "Sul", "Centro"], n)
    wait = rng.gamma(2, 15, n) * np.where(unit == "Norte", 2, 1)
    df = pd.DataFrame({
        "data": pd.date_range("2025-01-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "unidade": unit, "canal": rng.choice(["App", "Fone"], n),
        "tempo_espera": wait, "valor": rng.gamma(3, 40, n), "idade": rng.integers(18, 90, n),
    })
    return Session("clinica", df, infer_semantics(df, use_llm=False), "upload")


@pytest.mark.parametrize("question, columns", [
    ("O que influencia o tempo de espera?", ["tempo_espera_min"]),
    ("Há diferença entre unidades?", ["unidade"]),
    ("Quanto custa a consulta?", []),  # "consulta" is in 3 columns: names none of them
    ("tempo_espera_min por convenio", ["convenio", "tempo_espera_min"]),
])
def test_question_names_columns(question, columns):
    assert sorted(columns_in(question, CLINIC)) == sorted(columns)


@pytest.mark.parametrize("question, kind", [
    ("A espera cresceu nos últimos meses?", "trend"),
    ("O que mais afeta a receita?", "correlation"),
    ("Há valores estranhos ou dados faltando?", "outliers"),
    ("Is there a difference between groups?", "segment_gap"),
])
def test_question_names_kinds(question, kind):
    assert kind in kinds_in(question)


def test_words_inside_other_words_dont_count():
    assert kinds_in("Mesmo assim, qual a caixa?") == []


def test_invalid_answers_fall_back_to_defaults():
    p = Profile.read({"role": "ceo", "goal": "world peace", "focus": ["unidade", "nope", "unidade"]}, CLINIC)
    assert (p.role, p.goal, p.focus) == ("other", "overview", ("unidade",))
    assert Profile.read(None, CLINIC).is_default


def test_fit_multiplies_goal_focus_and_question():
    p = Profile.read({"goal": "performance", "focus": ["valor_consulta"],
                      "question": "O tempo de espera cresceu?"}, CLINIC)
    assert p.asked_columns == ("tempo_espera_min",) and "trend" in p.asked_kinds
    trend = finding("trend", "data_consulta", "tempo_espera_min")
    assert p.fit(trend) == pytest.approx(GOALS["performance"]["trend"] * FOCUS_BOOST * QUESTION_BOOST, abs=1e-3)
    assert p.fit(finding("correlation", "idade_paciente", "valor_consulta")) == FOCUS_BOOST
    assert p.fit(finding("missing", "convenio")) == 1


def test_personalize_reorders_without_changing_scores():
    a, b = finding("outliers", "valor_consulta", score=0.4), finding("trend", "data_consulta", "unidade", score=0.5)
    assert personalize([b, a], Profile()) == [b, a]
    assert personalize([b, a], Profile.read({"goal": "problems"}, CLINIC)) == [a, b]
    assert (a.score, b.score) == (0.4, 0.5)


def test_resolved_reading_is_kept_only_where_valid():
    p = Profile.read({"question": "quem falta?", "asked_columns": ["compareceu", "nope"],
                      "asked_kinds": ["segment_gap", "magic"]}, CLINIC)
    assert (p.asked_columns, p.asked_kinds) == (("compareceu",), ("segment_gap",))


def test_dashboard_ranks_by_score_times_fit(session):
    plain = build_dashboard(session, {}, "pt")
    mine = build_dashboard(session, {}, "pt", {"goal": "problems", "focus": ["idade"]})
    assert {i["id"] for i in plain["insights"]} == {i["id"] for i in mine["insights"]}
    assert all(i["fit"] == 1 for i in plain["insights"])
    adjusted = [i["score"] * i["fit"] for i in mine["insights"]]
    assert adjusted == sorted(adjusted, reverse=True) and mine["insights"][0]["relevance"] == 1
    assert mine["profile"]["goal"] == "problems"


def test_findings_about_the_question_are_marked(session):
    data = build_dashboard(session, {}, "pt", {"question": "O que muda o tempo de espera?"})
    marked = [i for i in data["insights"] if i["answers_question"]]
    assert marked and all("tempo_espera" in i["columns"] for i in marked)
    summary = template_summary(data)
    assert summary.paragraphs[0].startswith("Sobre sua pergunta")
    assert f"**{marked[0]['headline']}**" in summary.paragraphs[0]


def test_profile_brief_for_the_writer(session):
    data = build_dashboard(session, {}, "en", {"role": "manager", "goal": "drivers", "question": "why?"})
    brief = profile_context(data)
    assert "manager" in brief and "drives" in brief and '"why?"' in brief
    assert profile_context(build_dashboard(session, {}, "en")) == ""


def test_check_in_falls_back_to_words_when_the_llm_fails(session):
    result = check_in(session, {"question": "A unidade muda o tempo de espera?"}, model=object())
    assert result["read_by"] == "words" and set(result["asked_columns"]) == {"unidade", "tempo_espera"}


def test_check_in_endpoint():
    sid = client.post("/api/samples/vendas?lang=pt").json()["id"]
    body = client.post(f"/api/checkin/{sid}", json={"role": "analyst", "goal": "compare", "focus": ["canal", "x"],
                                                    "question": "", "llm": False}).json()
    assert body["focus"] == ["canal"] and body["read_by"] is None
    data = client.post(f"/api/dashboard/{sid}", json={"lang": "pt", "profile": body}).json()
    assert data["profile"]["goal"] == "compare"
    assert client.post("/api/checkin/nope", json={}).status_code == 404


def test_first_column_the_question_names_counts_most():
    p = Profile.read({"question": "?", "asked_columns": ["compareceu", "unidade"], "asked_kinds": []}, CLINIC)
    assert p.fit(finding("segment_gap", "compareceu", "dias_ate_consulta")) == FOCUS_BOOST
    assert p.fit(finding("segment_gap", "unidade", "tempo_espera_min")) == QUESTION_BOOST
