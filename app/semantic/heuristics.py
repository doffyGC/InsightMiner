"""
Column roles guessed without an LLM: from the data's shape plus a few words in the column name
(Portuguese and English). It is the fallback when the LLM is off or fails, and the starting
guess the LLM is shown.
"""
import re
import unicodedata

import pandas as pd

from app.semantic.model import KPI, ColumnSemantics, DatasetSemantics
from app.tools.generate_insights import column_kind

ID_WORDS = {"id", "cod", "codigo", "code", "matricula", "cpf", "cnpj", "cep", "zip", "zipcode", "postal",
            "phone", "telefone", "celular", "uuid", "guid", "key", "sku", "registro", "protocolo", "ticket"}
YEAR_WORDS = {"ano", "year", "yr", "exercicio"}
# measures where adding rows makes sense
SUM_WORDS = {"receita", "revenue", "vendas", "sales", "valor", "value", "amount", "total", "quantidade", "qtd",
             "qty", "quantity", "count", "contagem", "custo", "cost", "lucro", "profit", "volume", "unidades",
             "units", "doses", "faturamento", "gasto", "spend", "despesa", "expense", "pagamento", "payment",
             "horas", "hours", "visitas", "visits", "clicks", "cliques", "pedidos", "orders", "estoque", "stock"}
# measures that only make sense averaged; checked before SUM_WORDS ("valor medio" is a mean)
MEAN_WORDS = {"preco", "price", "taxa", "rate", "pct", "percent", "percentual", "porcentagem", "idade", "age",
              "temperatura", "temperature", "temp", "umidade", "humidity", "media", "medio", "avg", "average",
              "mean", "score", "nota", "rating", "ratio", "razao", "indice", "index", "nps", "tempo", "duracao",
              "duration", "espera", "wait", "latency", "latencia", "latitude", "lat", "longitude", "lon", "lng",
              "altura", "height", "peso", "weight", "velocidade", "speed", "pressao", "pressure", "volt",
              "voltage", "battery", "bateria", "saldo", "balance", "nivel", "level", "satisfacao", "imc", "bmi"}
BETTER_WORDS = {"receita", "revenue", "vendas", "sales", "lucro", "profit", "nps", "nota", "rating", "score",
                "satisfacao", "satisfaction", "faturamento", "conversao", "conversion", "margem", "margin"}
WORSE_WORDS = {"custo", "cost", "despesa", "expense", "espera", "wait", "atraso", "delay", "erro", "error",
               "falha", "failure", "defeito", "defect", "churn", "cancelamento", "reclamacao", "complaint",
               "latency", "latencia", "perda", "loss"}
YES_NO = {"sim", "nao", "yes", "no", "true", "false", "s", "n", "y", "verdadeiro", "falso"}

MAX_DIMENSION_VALUES = 100   # a text column with more distinct values than this is not for grouping...
DIMENSION_SHARE = 0.05       # ...unless that is still few for the number of rows
MAX_DIMENSION_LENGTH = 40    # nor one whose values are long sentences
MAX_DEFAULT_KPIS = 4


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def name_tokens(name: str) -> set[str]:
    """'unitPrice' -> {'unit', 'price'}; 'Tempo de Espera (min)' -> {'tempo', 'de', 'espera', 'min'}."""
    spaced = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(name))
    return {t for t in re.split(r"[^a-z0-9]+", strip_accents(spaced).lower()) if t}


def is_yes_no(series: pd.Series) -> bool:
    values = {strip_accents(str(v)).strip().lower() for v in series.dropna().unique()}
    return 0 < len(values) <= 2 and values <= YES_NO


def is_sentences(values: pd.Series) -> bool:
    """Long values with several words: comments and descriptions, not labels or codes."""
    return (not values.empty and values.str.len().mean() > MAX_DIMENSION_LENGTH
            and values.str.count(" ").mean() >= 3)


def numeric_semantics(name: str, series: pd.Series, tokens: set[str]) -> ColumnSemantics:
    s = series.dropna()
    if tokens & ID_WORDS:
        return ColumnSemantics(name, "identifier")
    if tokens & YEAR_WORDS and pd.api.types.is_integer_dtype(s) and s.between(1900, 2100).all():
        return ColumnSemantics(name, "time")
    if set(s.unique()) <= {0, 1}:
        return ColumnSemantics(name, "dimension")  # a 0/1 flag
    if tokens & MEAN_WORDS:
        aggregation = "mean"
    elif tokens & SUM_WORDS:
        aggregation = "sum"
    else:
        aggregation = "mean"  # unknown: averaging is never absurd, adding often is
    better = True if tokens & BETTER_WORDS else False if tokens & WORSE_WORDS else None
    return ColumnSemantics(name, "measure", aggregation, higher_is_better=better)


def column_semantics(name: str, series: pd.Series) -> ColumnSemantics:
    tokens = name_tokens(name)
    kind, _ = column_kind(series)
    if kind == "empty":
        return ColumnSemantics(name, "empty")
    if kind == "date":
        return ColumnSemantics(name, "time")
    if kind == "numeric":
        return numeric_semantics(name, series, tokens)
    s = series.dropna().astype(str)
    if is_sentences(s):
        return ColumnSemantics(name, "text")  # unique comments look like ids, but they are text
    if kind == "id" or tokens & ID_WORDS:
        return ColumnSemantics(name, "identifier")
    if kind == "categorical" or is_yes_no(series):
        return ColumnSemantics(name, "dimension")
    # text with many values: still a dimension if values are short labels that repeat
    # (30 countries, 200 taxi zones in 6,000 rides)
    many = max(MAX_DIMENSION_VALUES, DIMENSION_SHARE * len(s))
    if s.nunique() <= many and s.nunique() <= 0.5 * len(s) and s.str.len().mean() <= MAX_DIMENSION_LENGTH:
        return ColumnSemantics(name, "dimension")
    return ColumnSemantics(name, "text")


def default_kpis(df: pd.DataFrame, columns: dict[str, ColumnSemantics]) -> list[KPI]:
    """Row count plus the first measures with their natural aggregation, good-when-high ones first (revenue)."""
    kpis = [KPI("Rows", "count")]
    measures = sorted((c for c in columns.values() if c.role == "measure"), key=lambda c: c.higher_is_better is not True)
    for c in measures:
        if len(kpis) < MAX_DEFAULT_KPIS:
            label = "Total" if c.aggregation == "sum" else "Average"
            kpis.append(KPI(f"{label} {c.name}", c.aggregation, c.name, higher_is_better=c.higher_is_better))
    return kpis


def heuristic_semantics(df: pd.DataFrame) -> DatasetSemantics:
    columns = {str(name): column_semantics(str(name), df[name]) for name in df.columns}
    return DatasetSemantics(columns=columns, kpis=default_kpis(df, columns))
