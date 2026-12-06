"""
Insight text for the dashboard, in Portuguese or English, built from each insight's facts.

The engine's own titles are long English sentences meant for the LLM. The dashboard needs a short
headline for the board row and a sentence for the open row, in the visitor's language, with numbers
formatted for that language. Every number here comes from `facts` (or the chart rows), never from text.
"""
import math
from datetime import date

from app.insights.model import Insight
from app.semantic import DatasetSemantics

LANGS = ("pt", "en")

WEEKDAYS = {"Monday": "segunda", "Tuesday": "terça", "Wednesday": "quarta", "Thursday": "quinta",
            "Friday": "sexta", "Saturday": "sábado", "Sunday": "domingo"}
MONTHS = {"January": "janeiro", "February": "fevereiro", "March": "março", "April": "abril", "May": "maio",
          "June": "junho", "July": "julho", "August": "agosto", "September": "setembro", "October": "outubro",
          "November": "novembro", "December": "dezembro"}
MONTH_ABBR = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
UNITS = {"per hour": "por hora", "per day": "por dia", "per week": "por semana", "per month": "por mês",
         "per year": "por ano"}
FREQ_NAMES = {"h": ("horária", "hourly"), "D": ("diária", "daily"), "W": ("semanal", "weekly"),
              "MS": ("mensal", "monthly"), "YS": ("anual", "yearly")}
PERIOD_NAMES = {"hour": ("ao longo do dia", "over the day"), "weekday": ("ao longo da semana", "over the week"),
                "month": ("ao longo do ano", "over the year")}

KIND_LABELS = {
    "trend": ("Tendência", "Trend"), "change_point": ("Mudança", "Shift"), "seasonality": ("Ciclo", "Cycle"),
    "segment_gap": ("Segmento", "Segment"), "pareto": ("Concentração", "Concentration"),
    "correlation": ("Relação", "Relation"), "association": ("Associação", "Association"),
    "outliers": ("Extremos", "Outliers"), "missing": ("Ausentes", "Missing"), "duplicates": ("Duplicadas", "Duplicates"),
}


def pick(lang: str, pt: str, en: str) -> str:
    return pt if lang == "pt" else en


def num(value, lang: str, decimals: int = 2) -> str:
    """1.234 / 12,5 in Portuguese; 1,234 / 12.5 in English."""
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return "n/d" if lang == "pt" else "n/a"
    value = float(value)
    if abs(value) >= 1000:
        text = f"{value:,.0f}"
    elif value.is_integer():
        text = f"{value:.0f}"
    else:
        text = f"{value:,.{decimals}f}".rstrip("0").rstrip(".")
    if lang == "pt":
        text = text.replace(",", "\0").replace(".", ",").replace("\0", ".")
    return text


def pct(value, lang: str, signed: bool = False) -> str:
    if value is None or not math.isfinite(value):
        return num(None, lang)
    digits = 1 if abs(value) < 0.1 else 0
    text = f"{value * 100:.{digits}f}%"
    if signed and value > 0:
        text = "+" + text
    return text.replace(".", ",") if lang == "pt" else text


def when(iso: str, lang: str, monthly: bool = False) -> str:
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso)
    if monthly:
        return f"{MONTH_ABBR[d.month - 1]}/{d.year}" if lang == "pt" else d.strftime("%b %Y")
    return d.strftime("%d/%m/%Y") if lang == "pt" else d.isoformat()


def bucket(value: str, period: str, lang: str) -> str:
    if period == "hour":
        return f"{value}h"
    if lang == "pt":
        return WEEKDAYS.get(value) or MONTHS.get(value) or value
    return value


def measure_label(measure: str | None, agg: str, unit: str, lang: str) -> str:
    """'total de receita por dia', 'average waiting time', 'linhas por dia'."""
    if measure is None:
        label = pick(lang, "linhas", "rows")
    elif agg == "sum":
        label = pick(lang, f"total de {measure}", f"total {measure}")
    else:
        label = pick(lang, f"média de {measure}", f"average {measure}")
    if unit:
        label += " " + (UNITS.get(unit, unit) if lang == "pt" else unit)
    return label


def cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def measure_of(i: Insight) -> str | None:
    return i.columns[1] if len(i.columns) > 1 else None


def texts(i: Insight, semantics: DatasetSemantics, lang: str) -> tuple[str, str]:
    """(headline for the board row, sentence for the open row)."""
    f, d = i.facts, i.detail
    k = i.kind
    if k == "trend":
        label = measure_label(measure_of(i), d.get("agg", "count"), d.get("unit", ""), lang)
        rows = i.chart.rows if i.chart else []
        start, end = (rows[0]["period"], rows[-1]["period"]) if rows else ("", "")
        up = d.get("direction") == "up"
        freq = FREQ_NAMES.get(d.get("freq", ""), ("", ""))
        plural = measure_of(i) is None  # "linhas por dia subiram"
        verb = ("subiram" if up else "caíram") if plural else ("subiu" if up else "caiu")
        head = pick(lang, f"{cap(label)} {verb} {pct(abs(f['change']), lang)}",
                    f"{cap(label)} went {'up' if up else 'down'} {pct(abs(f['change']), lang)}")
        body = pick(lang,
                    f"Foi de {num(f['start'], lang)} para {num(f['end'], lang)} entre {when(start, lang)} e "
                    f"{when(end, lang)}, numa tendência {freq[0]} contínua (Spearman {num(f['rho'], lang)}).",
                    f"From {num(f['start'], lang)} to {num(f['end'], lang)} between {when(start, lang)} and "
                    f"{when(end, lang)}, a steady {freq[1]} trend (Spearman {num(f['rho'], lang)}).")
        return head, body
    if k == "change_point":
        label = measure_label(measure_of(i), d.get("agg", "count"), d.get("unit", ""), lang)
        at = when(d.get("at", ""), lang, monthly=True)
        verb = "mudaram" if measure_of(i) is None else "mudou"
        head = pick(lang, f"{cap(label)} {verb} de patamar em {at}: {num(f['before'], lang)} → {num(f['after'], lang)}",
                    f"{cap(label)} shifted in {at}: {num(f['before'], lang)} → {num(f['after'], lang)}")
        change = f.get("change")
        shift = f" ({pct(change, lang, signed=True)})" if change is not None else ""
        body = pick(lang,
                    f"Passou de {num(f['before'], lang)} para {num(f['after'], lang)}{shift} por volta de "
                    f"{when(d.get('at', ''), lang)}: uma mudança de nível, não uma tendência gradual.",
                    f"Went from {num(f['before'], lang)} to {num(f['after'], lang)}{shift} around "
                    f"{when(d.get('at', ''), lang)}: a level change rather than a gradual trend.")
        return head, body
    if k == "seasonality":
        period = d.get("period", "")
        label = measure_label(measure_of(i), d.get("agg", "count"), d.get("unit", ""), lang)
        peak, trough = bucket(d.get("peak", ""), period, lang), bucket(d.get("trough", ""), period, lang)
        span = PERIOD_NAMES.get(period, ("", ""))
        verb = "têm" if measure_of(i) is None else "tem"
        head = pick(lang, f"{cap(label)} {verb} pico em {peak} e vale em {trough}",
                    f"{cap(label)} peaks at {peak}, lowest at {trough}")
        body = pick(lang,
                    f"Pico em {peak} ({num(f['peak_value'], lang)}) e mínimo em {trough} "
                    f"({num(f['trough_value'], lang)}): um padrão que se repete {span[0]}, já descontada a tendência.",
                    f"Peaks at {peak} ({num(f['peak_value'], lang)}) and is lowest at {trough} "
                    f"({num(f['trough_value'], lang)}): a pattern that repeats {span[1]}, after removing the trend.")
        return head, body
    if k == "segment_gap":
        measure, dim = i.columns
        hi, lo = f["high"], f["low"]
        if f["eta_squared"] >= 0.95:
            head = pick(lang, f"{measure} é praticamente fixo para cada {dim}",
                        f"{measure} is practically fixed for each {dim}")
            body = pick(lang, f"Cada {dim} tem quase sempre o mesmo {measure}: uma tabela de consulta, "
                              f"não um padrão (de {num(f['low_value'], lang)} em {lo} a {num(f['high_value'], lang)} em {hi}).",
                        f"Each {dim} almost always has the same {measure}: a lookup table rather than a pattern "
                        f"(from {num(f['low_value'], lang)} for {lo} to {num(f['high_value'], lang)} for {hi}).")
            return head, body
        ratio = f["high_value"] / f["low_value"] if f["low_value"] and f["low_value"] > 0 else None
        hi_is, lo_is = f"{dim} = {hi}", f"{dim} = {lo}"
        if ratio and ratio >= 1.2:
            head = pick(lang, f"Média de {measure} é {num(ratio, lang, 1)}× maior com {hi_is} do que com {lo_is}",
                        f"Average {measure} is {num(ratio, lang, 1)}× higher for {hi_is} than for {lo_is}")
        else:
            head = pick(lang, f"Média de {measure} varia por {dim}: maior com {hi_is}",
                        f"Average {measure} varies by {dim}: highest for {hi_is}")
        body = pick(lang,
                    f"Maior em {hi} ({num(f['high_value'], lang)}) e menor em {lo} ({num(f['low_value'], lang)}), "
                    f"contra {num(f['overall'], lang)} no geral; {dim} explica {pct(f['eta_squared'], lang)} da "
                    f"variação de {measure}.",
                    f"Highest for {hi} ({num(f['high_value'], lang)}) and lowest for {lo} ({num(f['low_value'], lang)}), "
                    f"against {num(f['overall'], lang)} overall; {dim} explains {pct(f['eta_squared'], lang)} of the "
                    f"variation in {measure}.")
        return head, body
    if k == "pareto":
        entity, measure = i.columns[0], measure_of(i)
        what = (pick(lang, "das linhas", "of rows") if measure is None
                else pick(lang, f"do total de {measure}", f"of total {measure}"))
        top_share = f["top"] / f["entities"]
        head = pick(lang, f"{pct(top_share, lang)} dos valores de {entity} concentram {pct(f['share'], lang)} {what}",
                    f"{pct(top_share, lang)} of {entity} values hold {pct(f['share'], lang)} {what}")
        rows = i.chart.rows if i.chart else []
        total = sum(r["value"] for r in rows) or 1
        leaders = ", ".join(f"{r['entity']} ({pct(r['value'] / total, lang)})" for r in rows[:3])
        body = pick(lang, f"Os {num(f['top'], lang)} maiores de {num(f['entities'], lang)} somam {pct(f['share'], lang)}; "
                          f"os primeiros são {leaders}.",
                    f"The top {num(f['top'], lang)} of {num(f['entities'], lang)} add up to {pct(f['share'], lang)}; "
                    f"the largest are {leaders}.")
        return head, body
    if k == "correlation":
        a, b = i.columns
        rho = f["spearman"]
        strength = abs(rho)
        level = (pick(lang, "forte", "strong") if strength >= 0.7 else
                 pick(lang, "moderada", "moderate") if strength >= 0.4 else pick(lang, "fraca", "weak"))
        head = pick(lang, f"Quanto maior {a}, {'maior' if rho > 0 else 'menor'} tende a ser {b}",
                    f"The higher {a}, the {'higher' if rho > 0 else 'lower'} {b} tends to be")
        body = pick(lang, f"Relação {level} (Spearman {num(rho, lang)}, Pearson {num(f['pearson'], lang)}) "
                          f"em {num(f['rows'], lang)} linhas.",
                    f"A {level} relationship (Spearman {num(rho, lang)}, Pearson {num(f['pearson'], lang)}) "
                    f"over {num(f['rows'], lang)} rows.")
        return head, body
    if k == "association":
        a, b = i.columns
        near = f["cramers_v"] >= 0.9
        head = pick(lang, f"Quando {a} = {f['row']}, {b} = {f['col']} chega a {pct(f['share'], lang)}",
                    f"When {a} = {f['row']}, {b} = {f['col']} reaches {pct(f['share'], lang)}")
        relation = (pick(lang, f"{a} quase determina {b}", f"{a} almost determines {b}") if near
                    else pick(lang, f"{a} e {b} estão associados", f"{a} and {b} are related"))
        body = pick(lang, f"{relation} (V de Cramér {num(f['cramers_v'], lang)}): contra {pct(f['overall_share'], lang)} "
                          f"no geral, em {num(f['rows'], lang)} linhas.",
                    f"{relation} (Cramér's V {num(f['cramers_v'], lang)}): against {pct(f['overall_share'], lang)} "
                    f"overall, over {num(f['rows'], lang)} rows.")
        return head, body
    if k == "outliers":
        measure = i.columns[0]
        within = d.get("within")
        where = pick(lang, f", considerando cada {within}", f" within each {within}") if within else ""
        one = f["count"] == 1
        head = pick(lang, f"{num(f['count'], lang)} {'valor extremo' if one else 'valores extremos'} em {measure}{where}",
                    f"{num(f['count'], lang)} extreme {'value' if one else 'values'} of {measure}{where}")
        examples = ", ".join(num(v, lang) for v in f.get("examples", []))
        body = pick(lang, f"{pct(f['share'], lang)} das linhas, por exemplo {examples}, contra uma mediana de "
                          f"{num(f['median'], lang)}.",
                    f"{pct(f['share'], lang)} of rows, e.g. {examples}, against a median of {num(f['median'], lang)}.")
        return head, body
    if k == "missing":
        column = i.columns[0]
        if f["share"] >= 1:
            return (pick(lang, f"{column} está completamente vazia", f"{column} is completely empty"),
                    pick(lang, "Nenhuma linha tem valor nesta coluna.", "No row has a value in this column."))
        return (pick(lang, f"{column} falta em {pct(f['share'], lang)} das linhas",
                     f"{column} is missing in {pct(f['share'], lang)} of rows"),
                pick(lang, f"{num(f['rows'], lang)} linhas sem valor em {column}.",
                     f"{num(f['rows'], lang)} rows have no value for {column}."))
    if k == "duplicates":
        return (pick(lang, f"{num(f['rows'], lang)} linhas duplicadas ({pct(f['share'], lang)})",
                     f"{num(f['rows'], lang)} duplicated rows ({pct(f['share'], lang)})"),
                pick(lang, "Linhas idênticas a outra linha em todas as colunas.",
                     "Rows identical to another row in every column."))
    return i.title, i.title


def kpi_name(name: str, lang: str) -> str:
    """The heuristic KPIs are named in English ('Rows', 'Total x', 'Average x'); LLM ones come localized."""
    if lang != "pt":
        return name
    if name == "Rows":
        return "Linhas"
    for en, pt in (("Total ", "Total de "), ("Average ", "Média de ")):
        if name.startswith(en):
            return pt + name[len(en):]
    return name


def localize_chart(i: Insight, chart: dict | None, lang: str) -> dict | None:
    """Axis labels and weekday / month buckets in the visitor's language (the engine writes English)."""
    if chart is None:
        return None
    chart = {**chart}
    d = i.detail
    if i.kind in ("trend", "change_point", "seasonality"):
        chart["y_label"] = measure_label(measure_of(i), d.get("agg", "count"), d.get("unit", ""), lang)
    elif i.kind == "segment_gap":
        chart["y_label"] = pick(lang, f"média de {i.columns[0]}", f"average {i.columns[0]}")
    elif i.kind == "pareto":
        m = measure_of(i)
        chart["y_label"] = pick(lang, "linhas", "rows") if m is None else pick(lang, f"total de {m}", f"total {m}")
    elif i.kind == "outliers":
        chart["y_label"] = pick(lang, "linhas", "rows")
    if i.kind == "seasonality" and lang == "pt":
        period = d.get("period", "")
        chart["rows"] = [{**r, "bucket": bucket(str(r["bucket"]), period, lang) if period != "hour" else r["bucket"]}
                         for r in chart["rows"]]
    return chart
