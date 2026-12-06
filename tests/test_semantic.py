import numpy as np
import pandas as pd
import pytest

from app.semantic import KPI, Condition, compute_kpi, infer_semantics
from app.semantic.heuristics import column_semantics, name_tokens
from app.semantic.llm import ColumnProposal, ConditionProposal, KPIProposal, SemanticProposal, build_prompt


def roles(df: pd.DataFrame) -> dict[str, str]:
    return {name: c.role for name, c in infer_semantics(df, use_llm=False).columns.items()}


@pytest.mark.parametrize("name, tokens", [
    ("unitPrice", {"unit", "price"}),
    ("Tempo de Espera (min)", {"tempo", "de", "espera", "min"}),
    ("vl_frete", {"vl", "frete"}),
    ("idade", {"idade"}),  # not split into an "id"
])
def test_name_tokens(name, tokens):
    assert name_tokens(name) == tokens


def test_heuristic_roles():
    n = 60
    rng = np.random.default_rng(0)
    df = pd.DataFrame({
        "pedido": np.arange(1, n + 1),
        "cep": rng.integers(10000000, 99999999, n),
        "ano": rng.choice([2023, 2024], n),
        "ativo": rng.choice([0, 1], n),
        "pago": rng.choice(["Sim", "Não"], n),
        "receita": rng.uniform(10, 100, n),
        "preco": rng.uniform(10, 100, n),
        "data": pd.date_range("2025-01-01", periods=n).strftime("%d/%m/%Y"),
        "pais": [f"País {i % 30}" for i in range(n)],
        "comentario": [f"Comentário número {i} sobre a experiência de compra na loja" for i in range(n)],
        "vazio": [None] * n,
    })

    semantics = infer_semantics(df, use_llm=False)

    assert roles(df) == {
        "pedido": "identifier", "cep": "identifier", "ano": "time", "ativo": "dimension", "pago": "dimension",
        "receita": "measure", "preco": "measure", "data": "time", "pais": "dimension", "comentario": "text",
        "vazio": "empty",
    }
    assert semantics.columns["receita"].aggregation == "sum"
    assert semantics.columns["receita"].higher_is_better is True
    assert semantics.columns["preco"].aggregation == "mean"


def test_unknown_numeric_name_is_averaged_not_summed():
    c = column_semantics("xyz", pd.Series([1.5, 2.5, 3.5]))
    assert (c.role, c.aggregation) == ("measure", "mean")


def test_heuristic_kpis_are_computed():
    df = pd.DataFrame({"receita": [10.0, 20.0, 30.0], "loja": ["a", "b", "a"]})

    kpis = infer_semantics(df, use_llm=False).kpis

    assert [(k.name, k.value) for k in kpis] == [("Rows", 3.0), ("Total receita", 60.0)]


def test_compute_kpi_with_where_and_share():
    df = pd.DataFrame({"compareceu": ["Sim", "Não", "Sim", "Sim"], "unidade": ["A", "A", "B", "A"],
                       "espera": [10.0, 30.0, 20.0, 50.0]})

    no_show_in_a = KPI("no-show A", "share", where=[Condition("unidade", "in", ["A"])],
                       match=[Condition("compareceu", "in", ["Não"])])
    mean_wait = KPI("espera", "mean", "espera", where=[Condition("compareceu", "not in", ["Não"])])

    assert compute_kpi(df, no_show_in_a) == pytest.approx(1 / 3)
    assert compute_kpi(df, mean_wait) == pytest.approx(80 / 3)


SURVEY = pd.DataFrame({
    "canal": ["Loja", "App", "App", "Telefone"],
    "recomendaria": ["Sim", "Não", "Sim", "Sim"],
    "nps": [9, 4, 8, 10],
    "temperatura": [20.5, 21.0, 19.5, 22.0],
})


def proposal(columns=None, kpis=None) -> SemanticProposal:
    default = [
        ColumnProposal(name="canal", role="dimension", description="canal"),
        ColumnProposal(name="recomendaria", role="dimension", description="recomendaria"),
        ColumnProposal(name="nps", role="measure", aggregation="mean", higher_is_better=True, description="nps"),
        ColumnProposal(name="temperatura", role="measure", aggregation="mean", description="temperatura"),
    ]
    return SemanticProposal(domain="survey", row_grain="one answer", summary="", columns=columns or default,
                            kpis=kpis or [])


def with_proposal(p: SemanticProposal):
    return infer_semantics(SURVEY, propose=lambda *args: p)


def test_llm_proposal_is_used_when_valid():
    semantics = with_proposal(proposal(kpis=[KPIProposal(name="NPS médio", aggregation="mean", column="nps")]))

    assert semantics.source == "llm"
    assert semantics.columns["nps"].higher_is_better is True
    assert semantics.columns["nps"].source == "llm"
    assert [(k.name, k.value) for k in semantics.kpis] == [("NPS médio", 7.75)]
    assert semantics.notes == []


def test_role_the_data_cant_support_falls_back_to_heuristic():
    columns = proposal().columns
    columns[0] = ColumnProposal(name="canal", role="measure", aggregation="sum", description="")

    semantics = with_proposal(proposal(columns=columns))

    assert semantics.columns["canal"].role == "dimension"
    assert any("'canal'" in n and "not numbers" in n for n in semantics.notes)


def test_invented_and_forgotten_columns():
    columns = proposal().columns[:3] + [ColumnProposal(name="renda", role="measure", description="")]

    semantics = with_proposal(proposal(columns=columns))

    assert "renda" not in semantics.columns
    assert semantics.columns["temperatura"].source == "heuristic"
    assert any("renda" in n for n in semantics.notes) and any("temperatura" in n for n in semantics.notes)


def test_aggregation_is_dropped_for_non_measures():
    columns = proposal().columns
    columns[0] = ColumnProposal(name="canal", role="dimension", aggregation="sum", description="")

    assert with_proposal(proposal(columns=columns)).columns["canal"].aggregation is None


def test_sum_kpi_fills_a_blank_aggregation_but_not_an_explicit_mean():
    columns = proposal().columns
    columns[2] = ColumnProposal(name="nps", role="measure", aggregation=None, description="")
    kpis = [KPIProposal(name="NPS total", aggregation="sum", column="nps"),
            KPIProposal(name="Temperatura total", aggregation="sum", column="temperatura")]

    semantics = with_proposal(proposal(columns=columns, kpis=kpis))

    assert semantics.columns["nps"].aggregation == "sum"  # blank: the KPI decides
    assert semantics.columns["temperatura"].aggregation == "mean"  # explicit mean wins
    assert [k.name for k in semantics.kpis] == ["NPS total"]
    assert any("averaged, not summed" in n for n in semantics.notes)


def test_kpi_values_match_ignoring_case_and_accents():
    kpi = KPIProposal(name="Taxa de não", aggregation="share",
                      match=[ConditionProposal(column="recomendaria", op="in", values=["nao"])])

    semantics = with_proposal(proposal(kpis=[kpi]))

    assert semantics.kpis[0].match[0].values == ["Não"]
    assert semantics.kpis[0].value == 0.25


@pytest.mark.parametrize("kpi, reason", [
    (KPIProposal(name="x", aggregation="share", match=[ConditionProposal(column="canal", op="in", values=["Chat"])]),
     "not found"),
    (KPIProposal(name="x", aggregation="sum", column="renda"), "unknown column"),
    (KPIProposal(name="x", aggregation="sum", column="temperatura"), "averaged, not summed"),
    (KPIProposal(name="x", aggregation="mean", column="canal"), "not numeric"),
    (KPIProposal(name="x", aggregation="share"), "needs `match`"),
])
def test_invalid_kpis_are_dropped_with_a_reason(kpi, reason):
    semantics = with_proposal(proposal(kpis=[kpi]))

    assert any(reason in n for n in semantics.notes), semantics.notes
    assert [k.name for k in semantics.kpis][0] == "Rows"  # falls back to the default KPIs


def test_llm_failure_falls_back_to_heuristics():
    def broken(*args):
        raise RuntimeError("rate limit")

    semantics = infer_semantics(SURVEY, propose=broken)

    assert semantics.source == "heuristic"
    assert semantics.columns["nps"].role == "measure"
    assert "rate limit" in semantics.notes[0]


def test_prompt_shows_values_guess_and_user_context():
    heuristic = infer_semantics(SURVEY, use_llm=False)

    prompt = build_prompt(SURVEY, heuristic, "Sou gerente de atendimento e quero reduzir reclamações", "pt")

    assert "- canal: object" in prompt and "'App'" in prompt
    assert "heuristic guess: measure (mean)" in prompt
    assert "gerente de atendimento" in prompt
    assert "Brazilian Portuguese" in prompt
