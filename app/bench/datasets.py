"""
Synthetic datasets from different domains, each with insights planted on purpose and the
expected meaning of every column. They are written to CSV the way real exports look (US or
Brazilian dates, `;` and decimal commas), so the bench also exercises loading.

Every generator is seeded: the same name always gives the same data.
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from app.bench.findings import Finding, finding


@dataclass
class Expected:
    """What a column means. Several roles are accepted when the column is genuinely ambiguous."""
    roles: set[str]
    aggregation: set[str] | None = None   # for measures: "sum", "mean" or both
    higher_is_better: bool | None = None  # None when it is not a matter of better or worse


def role(*roles: str, agg: str | set[str] | None = None, better: bool | None = None) -> Expected:
    aggregation = {agg} if isinstance(agg, str) else agg
    return Expected(set(roles), aggregation, better)


@dataclass
class BenchDataset:
    name: str
    domain: str
    df: pd.DataFrame  # dates already formatted as text, like in a CSV export
    columns: dict[str, Expected]
    planted: list[Finding]
    sep: str = ","
    decimal: str = "."
    encoding: str = "utf-8"

    def write(self, directory: Path) -> Path:
        path = Path(directory) / f"{self.name}.csv"
        self.df.to_csv(path, index=False, sep=self.sep, decimal=self.decimal, encoding=self.encoding)
        return path


def sample_days(rng, start: str, end: str, n: int, weight: Callable[[pd.DatetimeIndex], np.ndarray]) -> pd.Series:
    days = pd.date_range(start, end, freq="D")
    w = weight(days)
    return pd.Series(np.sort(rng.choice(days, size=n, p=w / w.sum())))


def ecommerce(seed: int = 1) -> BenchDataset:
    """Online store orders. English headers, US dates, a 5-digit zip code that is not a number to add."""
    rng = np.random.default_rng(seed)
    n = 2500

    def weight(days):
        growth = 1 + np.linspace(0, 1.2, len(days))       # demand grows over the period
        saturday = np.where(days.dayofweek == 5, 2.0, 1)  # and peaks on Saturdays
        return growth * saturday

    dates = sample_days(rng, "2024-01-01", "2025-06-30", n, weight)

    customers = np.array([f"C{i:04d}" for i in range(400)])
    spend = rng.lognormal(0, 1.6, len(customers))          # a few customers buy most
    customer = rng.choice(customers, size=n, p=spend / spend.sum())
    zips = dict(zip(customers, rng.integers(10000, 99999, len(customers))))

    countries = ["United States", "Canada", "Mexico", "Brazil", "Argentina", "Chile", "Colombia", "Peru",
                 "United Kingdom", "Ireland", "France", "Germany", "Spain", "Portugal", "Italy", "Netherlands",
                 "Belgium", "Sweden", "Norway", "Denmark", "Poland", "Austria", "Switzerland", "Japan",
                 "South Korea", "India", "Australia", "New Zealand", "South Africa", "Singapore"]
    cw = 1 / np.arange(1, len(countries) + 1)
    customer_country = dict(zip(customers, rng.choice(countries, len(customers), p=cw / cw.sum())))

    categories = ["Electronics", "Home", "Fashion", "Books", "Sports", "Beauty"]
    category = rng.choice(categories, size=n, p=[0.18, 0.2, 0.22, 0.15, 0.13, 0.12])
    base_price = {"Electronics": 420, "Home": 65, "Fashion": 45, "Books": 18, "Sports": 55, "Beauty": 25}
    unit_price = np.round([base_price[c] * rng.lognormal(0, 0.35) for c in category], 2)
    quantity = 1 + rng.poisson(1.0, n)
    discount = rng.choice([0, 5, 10, 15, 20], size=n, p=[0.5, 0.2, 0.15, 0.1, 0.05])
    revenue = np.round(unit_price * quantity * (1 - discount / 100), 2)

    rating = rng.choice([1, 2, 3, 4, 5], size=n, p=[0.06, 0.09, 0.2, 0.35, 0.3]).astype(float)
    returned = np.where(rng.random(n) < np.where(rating <= 2, 0.45, 0.04), "yes", "no")
    rating[rng.random(n) < 0.08] = np.nan                 # not every order gets rated

    df = pd.DataFrame({
        "order_id": [f"ORD-{100000 + i}" for i in range(n)],
        "order_date": dates.dt.strftime("%m/%d/%Y"),
        "customer_id": customer,
        "customer_zip": [zips[c] for c in customer],
        "country": [customer_country[c] for c in customer],
        "category": category,
        "unit_price": unit_price,
        "quantity": quantity,
        "discount_pct": discount,
        "revenue": revenue,
        "rating": rating,
        "returned": returned,
    })
    return BenchDataset(
        "ecommerce_orders", "retail / e-commerce", df,
        columns={
            "order_id": role("identifier"),
            "order_date": role("time"),
            "customer_id": role("identifier", "dimension"),
            "customer_zip": role("identifier", "dimension"),
            "country": role("dimension"),
            "category": role("dimension"),
            "unit_price": role("measure", agg="mean"),
            "quantity": role("measure", agg="sum"),
            "discount_pct": role("measure", agg="mean"),
            "revenue": role("measure", agg="sum", better=True),
            "rating": role("measure", "dimension", agg="mean", better=True),
            "returned": role("dimension"),
        },
        planted=[
            finding("trend", "order_date", "revenue", direction="up", note="demand grows ~2x over 18 months"),
            finding("seasonality", "order_date", period="weekday", peak="Saturday", note="2x orders on Saturdays"),
            finding("segment_gap", "revenue", "category", high="Electronics"),
            finding("segment_gap", "rating", "returned", high="no", note="returns concentrate in ratings 1-2"),
            finding("pareto", "customer_id", "revenue", note="lognormal spend across 400 customers"),
            finding("missing", "rating", note="8% of orders not rated"),
        ],
    )


def hr(seed: int = 2) -> BenchDataset:
    """Employee records from a Brazilian company: `;`, decimal comma, dd/mm/yyyy, duplicated rows."""
    rng = np.random.default_rng(seed)
    n = 1200
    departments = ["Comercial", "TI", "Operações", "Financeiro", "RH", "Jurídico", "Marketing"]
    dept = rng.choice(departments, size=n, p=[0.22, 0.18, 0.25, 0.1, 0.07, 0.06, 0.12])
    roles = ["Assistente", "Analista", "Especialista", "Coordenador", "Gerente"]
    cargo = rng.choice(roles, size=n, p=[0.3, 0.38, 0.14, 0.12, 0.06])

    hired = pd.Series(pd.to_datetime("2005-01-01") + pd.to_timedelta(rng.integers(0, 7300, n), unit="D"))
    tenure = np.round((pd.Timestamp("2025-12-31") - hired).dt.days / 365.25, 1)
    age = np.clip(np.round(21 + tenure * 0.9 + rng.normal(8, 5, n)), 18, 66).astype(int)

    base = {"Assistente": 2800, "Analista": 5200, "Especialista": 8500, "Coordenador": 11000, "Gerente": 16000}
    factor = {"TI": 1.4, "Jurídico": 1.25, "Operações": 0.85}
    salary = np.round([
        base[c] * factor.get(d, 1.0) * (1 + 0.07 * t) * rng.lognormal(0, 0.1)
        for c, d, t in zip(cargo, dept, tenure)
    ], 2)

    overtime = np.round(rng.gamma(2, 6, n), 1)
    left = rng.random(n) < 1 / (1 + np.exp(-(-3.2 + 0.09 * overtime)))
    review = rng.choice([1, 2, 3, 4, 5], size=n, p=[0.05, 0.12, 0.38, 0.3, 0.15]).astype(float)
    review[rng.random(n) < 0.15] = np.nan

    df = pd.DataFrame({
        "matricula": np.arange(10001, 10001 + n),
        "departamento": dept,
        "cargo": cargo,
        "data_admissao": hired.dt.strftime("%d/%m/%Y"),
        "anos_empresa": tenure,
        "idade": age,
        "salario": salary,
        "nota_avaliacao": review,
        "horas_extras_mes": overtime,
        "pediu_demissao": np.where(left, "Sim", "Não"),
    })
    df = pd.concat([df, df.sample(20, random_state=seed)]).sample(frac=1, random_state=seed).reset_index(drop=True)
    return BenchDataset(
        "rh_colaboradores", "human resources", df, sep=";", decimal=",",
        columns={
            "matricula": role("identifier"),
            "departamento": role("dimension"),
            "cargo": role("dimension"),
            "data_admissao": role("time"),
            "anos_empresa": role("measure", agg="mean"),
            "idade": role("measure", agg="mean"),
            "salario": role("measure", agg={"sum", "mean"}),
            "nota_avaliacao": role("measure", "dimension", agg="mean", better=True),
            "horas_extras_mes": role("measure", agg={"sum", "mean"}),
            "pediu_demissao": role("dimension"),
        },
        planted=[
            finding("segment_gap", "salario", "departamento", high="TI", low="Operações"),
            finding("segment_gap", "salario", "cargo", high="Gerente", low="Assistente"),
            finding("correlation", "anos_empresa", "salario", sign="+", note="+7% salary per year, moderate overall"),
            finding("correlation", "anos_empresa", "idade", sign="+"),
            finding("segment_gap", "horas_extras_mes", "pediu_demissao", high="Sim", note="attrition grows with overtime"),
            finding("missing", "nota_avaliacao", note="15% without review"),
            finding("duplicates", note="20 duplicated rows"),
        ],
    )


def iot(seed: int = 3) -> BenchDataset:
    """Hourly sensor readings: physical measures that must be averaged, never summed."""
    rng = np.random.default_rng(seed)
    sensors = [f"S{i:02d}" for i in range(1, 11)]
    locations = dict(zip(sensors, ["Warehouse A"] * 3 + ["Warehouse B"] * 3 + ["Office"] * 2 + ["Cold Room"] * 2))
    hours = pd.date_range("2025-03-01", periods=45 * 24, freq="h")
    grid = pd.MultiIndex.from_product([hours, sensors], names=["timestamp", "sensor_id"]).to_frame(index=False)
    n = len(grid)
    location = grid["sensor_id"].map(locations)
    day = (grid["timestamp"] - hours[0]).dt.total_seconds() / 86400

    base = location.map({"Warehouse A": 24, "Warehouse B": 21, "Office": 22, "Cold Room": 4}).to_numpy(float)
    daily = 4 * np.sin(2 * np.pi * (grid["timestamp"].dt.hour - 9) / 24)  # peaks at 15h
    hvac_failure = np.where((location == "Warehouse B") & (day >= 30), 3.5, 0)
    temperature = base + daily * np.where(location == "Cold Room", 0.2, 1) + hvac_failure + rng.normal(0, 0.6, n)
    spikes = rng.random(n) < 0.003
    temperature = np.round(temperature + spikes * rng.uniform(12, 20, n), 2)

    humidity = np.round(np.clip(80 - 1.1 * temperature + rng.normal(0, 3, n), 5, 100), 1)
    battery = np.round(3.75 - 0.012 * day + rng.normal(0, 0.01, n), 3)
    status = np.where(spikes, "FAIL", np.where(battery < 3.3, "WARN", "OK"))

    df = pd.DataFrame({
        "timestamp": grid["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S"),
        "sensor_id": grid["sensor_id"],
        "location": location,
        "temperature_c": temperature,
        "humidity_pct": humidity,
        "battery_v": battery,
        "status": status,
    })
    return BenchDataset(
        "iot_sensors", "industrial IoT / monitoring", df,
        columns={
            "timestamp": role("time"),
            "sensor_id": role("identifier", "dimension"),
            "location": role("dimension"),
            "temperature_c": role("measure", agg="mean"),
            "humidity_pct": role("measure", agg="mean"),
            "battery_v": role("measure", agg="mean", better=True),
            "status": role("dimension"),
        },
        planted=[
            finding("seasonality", "timestamp", "temperature_c", period="hour", peak="15", note="daily cycle"),
            finding("trend", "timestamp", "battery_v", direction="down", note="batteries drain 0.012 V/day"),
            finding("change_point", "timestamp", "temperature_c", note="Warehouse B +3.5°C from day 30"),
            finding("correlation", "temperature_c", "humidity_pct", sign="-"),
            finding("segment_gap", "temperature_c", "location", low="Cold Room"),
            # contextual: a 40°C spike is extreme for its sensor, not for the mixed distribution
            finding("outliers", "temperature_c", within="location", note="0.3% spikes of +12 to +20°C"),
        ],
    )


def survey(seed: int = 4) -> BenchDataset:
    """Customer satisfaction survey: Likert scores, NPS, a year column and free-text comments."""
    rng = np.random.default_rng(seed)
    n = 1800
    dates = sample_days(rng, "2023-01-01", "2025-12-31", n, lambda d: np.ones(len(d)))
    channel = rng.choice(["Loja", "Telefone", "Chat", "App"], size=n, p=[0.3, 0.25, 0.2, 0.25])
    service = np.clip(np.round(rng.normal(3.6, 0.9, n) + pd.Series(channel).map(
        {"Loja": 0.2, "Telefone": -1.0, "Chat": 0.3, "App": 0.4}).to_numpy()), 1, 5).astype(int)
    product = np.clip(np.round(rng.normal(3.8, 0.8, n)), 1, 5).astype(int)
    year = dates.dt.year.to_numpy()
    nps = np.clip(np.round(2 * service - 0.5 + 0.6 * (year - 2023) + rng.normal(0, 1.2, n)), 0, 10).astype(int)

    openings = ["Atendimento", "O produto", "A entrega", "O aplicativo", "A loja", "O suporte"]
    middles = ["foi muito bom", "deixou a desejar", "demorou mais do que o esperado", "superou minhas expectativas",
               "poderia ser mais simples", "resolveu meu problema"]
    endings = ["e voltarei a comprar.", "mas o preço está alto.", "e a equipe foi educada.",
               "porém tive que ligar duas vezes.", "recomendo para amigos.", "sem mais comentários."]
    comments = [f"{rng.choice(openings)} {rng.choice(middles)} {rng.choice(endings)}" for _ in range(n)]
    comments = pd.Series(comments).where(rng.random(n) < 0.4)

    df = pd.DataFrame({
        "id_resposta": [f"R{i:05d}" for i in rng.permutation(n)],
        "data_resposta": dates.dt.strftime("%d/%m/%Y"),
        "ano": year,
        "faixa_etaria": rng.choice(["18-24", "25-34", "35-44", "45-59", "60+"], size=n),
        "regiao": rng.choice(["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"], size=n),
        "canal_atendimento": channel,
        "nota_atendimento": service,
        "nota_produto": product,
        "nps": nps,
        "recomendaria": np.where(nps >= 8, "Sim", "Não"),
        "comentario": comments,
    })
    return BenchDataset(
        "pesquisa_satisfacao", "customer experience survey", df, sep=";", decimal=",",
        columns={
            "id_resposta": role("identifier"),
            "data_resposta": role("time"),
            "ano": role("time", "dimension"),
            "faixa_etaria": role("dimension"),
            "regiao": role("dimension"),
            "canal_atendimento": role("dimension"),
            "nota_atendimento": role("measure", "dimension", agg="mean", better=True),
            "nota_produto": role("measure", "dimension", agg="mean", better=True),
            "nps": role("measure", "dimension", agg="mean", better=True),
            "recomendaria": role("dimension"),
            "comentario": role("text"),
        },
        planted=[
            finding("segment_gap", "nps", "canal_atendimento", low="Telefone"),
            finding("segment_gap", "nota_atendimento", "canal_atendimento", low="Telefone"),
            finding("correlation", "nota_atendimento", "nps", sign="+"),
            finding("trend", "data_resposta", "nps", direction="up", note="+0.6 NPS points per year"),
            finding("missing", "comentario", note="60% leave no comment"),
        ],
    )


def clinic(seed: int = 5) -> BenchDataset:
    """Medical appointments: a zero-valued group (SUS), a level shift in waiting time, no-shows."""
    rng = np.random.default_rng(seed)
    n = 3000

    def weight(days):
        business = days.dayofweek < 5
        return business * np.where(days.dayofweek == 0, 1.8, 1.0)  # Mondays are the busiest

    dates = sample_days(rng, "2025-01-02", "2025-10-31", n, weight)
    unit = rng.choice(["Centro", "Norte", "Sul", "Leste"], size=n, p=[0.35, 0.25, 0.2, 0.2])
    plan = rng.choice(["SUS", "Particular", "Plano A", "Plano B"], size=n, p=[0.45, 0.15, 0.25, 0.15])
    specialty = rng.choice(["Clínico Geral", "Pediatria", "Cardiologia", "Dermatologia", "Ortopedia",
                            "Ginecologia", "Oftalmologia", "Psiquiatria"], size=n)
    wait = rng.gamma(2.5, 10, n) + np.where(unit == "Norte", 25, 0) + np.where(dates >= "2025-07-01", 15, 0)
    lead = rng.integers(0, 61, n)
    showed = rng.random(n) > 1 / (1 + np.exp(-(-2.8 + 0.05 * lead)))
    price = pd.Series(plan).map({"SUS": 0.0, "Particular": 350.0, "Plano A": 180.0, "Plano B": 150.0}).to_numpy()

    df = pd.DataFrame({
        "id_agendamento": np.arange(1, n + 1),
        "data_consulta": dates.dt.strftime("%d/%m/%Y"),
        "unidade": unit,
        "especialidade": specialty,
        "convenio": plan,
        "idade_paciente": rng.integers(0, 96, n),
        "dias_ate_consulta": lead,
        "tempo_espera_min": np.round(wait, 1),
        "compareceu": np.where(showed, "Sim", "Não"),
        "valor_consulta": price,
    })
    return BenchDataset(
        "clinica_agendamentos", "healthcare operations", df, sep=";", decimal=",",
        columns={
            "id_agendamento": role("identifier"),
            "data_consulta": role("time"),
            "unidade": role("dimension"),
            "especialidade": role("dimension"),
            "convenio": role("dimension"),
            "idade_paciente": role("measure", agg="mean"),
            "dias_ate_consulta": role("measure", agg="mean"),
            "tempo_espera_min": role("measure", agg="mean", better=False),
            "compareceu": role("dimension"),
            "valor_consulta": role("measure", agg="sum"),
        },
        planted=[
            finding("segment_gap", "tempo_espera_min", "unidade", high="Norte"),
            finding("change_point", "data_consulta", "tempo_espera_min", note="+15 min from July"),
            finding("segment_gap", "dias_ate_consulta", "compareceu", high="Não", note="no-shows grow with lead time"),
            finding("segment_gap", "valor_consulta", "convenio", high="Particular", low="SUS"),
            finding("seasonality", "data_consulta", period="weekday", peak="Monday"),
        ],
    )


def logistics(seed: int = 6) -> BenchDataset:
    """
    A shipping export from a legacy system: abbreviated headers (vl_ = value, qt_ = quantity,
    hr_ = hours, cd_ = code) that name-based heuristics can't read, so the values must speak.
    """
    rng = np.random.default_rng(seed)
    n = 2200
    dates = sample_days(rng, "2025-02-01", "2025-09-30", n, lambda d: np.ones(len(d)))
    ufs = ["SP", "RJ", "MG", "ES", "PR", "SC", "RS", "BA", "PE", "CE", "GO", "DF", "MT", "MS", "PA", "AM",
           "MA", "PB", "RN", "AL", "SE", "PI", "TO", "RO", "AC", "AP", "RR"]
    uw = 1 / np.arange(1, len(ufs) + 1) ** 0.8
    uf = rng.choice(ufs, size=n, p=uw / uw.sum())
    vehicle = rng.choice(["VUC", "Toco", "Truck", "Carreta"], size=n, p=[0.35, 0.25, 0.25, 0.15])
    km = np.round(rng.gamma(2, 220, n) + np.where(np.isin(uf, ["AM", "PA", "RR", "AC", "AP", "RO"]), 1800, 0), 1)
    volumes = rng.integers(1, 41, n)
    weight = np.round(volumes * rng.lognormal(3, 0.5, n), 1)
    rate = pd.Series(vehicle).map({"VUC": 1.6, "Toco": 2.4, "Truck": 3.2, "Carreta": 5.5}).to_numpy()
    freight = np.round(km * rate * rng.lognormal(0, 0.15, n) + 80, 2)
    goods = np.round(weight * rng.lognormal(3.5, 0.6, n), 2)
    delay = np.round(np.clip(rng.gamma(1.2, 3, n) - 2 + km / 250, 0, None), 1)
    status = np.where(rng.random(n) < 0.03, "DEVOLVIDO", np.where(delay > 6, "ATRASADO", "ENTREGUE"))

    df = pd.DataFrame({
        "nr_pedido": np.arange(500001, 500001 + n),
        "dt_emb": dates.dt.strftime("%d/%m/%Y"),
        "cd_rota": [f"RT-{rng.integers(1, 16):02d}" for _ in range(n)],
        "uf_dest": uf,
        "cd_cep_dest": rng.integers(10000000, 99999999, n),
        "tp_veic": vehicle,
        "qt_vol": volumes,
        "ps_kg": weight,
        "km_rota": km,
        "vl_frete": freight,
        "vl_merc": goods,
        "hr_atr": delay,
        "st_entr": status,
    })
    return BenchDataset(
        "logistica_legado", "logistics / freight", df, sep=";", decimal=",",
        columns={
            "nr_pedido": role("identifier"),
            "dt_emb": role("time"),
            "cd_rota": role("dimension", "identifier"),
            "uf_dest": role("dimension"),
            "cd_cep_dest": role("identifier", "dimension"),
            "tp_veic": role("dimension"),
            "qt_vol": role("measure", agg="sum"),
            "ps_kg": role("measure", agg={"sum", "mean"}),
            "km_rota": role("measure", agg={"sum", "mean"}),
            "vl_frete": role("measure", agg="sum"),
            "vl_merc": role("measure", agg="sum"),
            "hr_atr": role("measure", agg="mean", better=False),
            "st_entr": role("dimension"),
        },
        planted=[
            finding("segment_gap", "vl_frete", "tp_veic", high="Carreta", low="VUC"),
            finding("correlation", "km_rota", "vl_frete", sign="+"),
            finding("correlation", "km_rota", "hr_atr", sign="+", note="longer routes arrive later"),
            finding("segment_gap", "km_rota", "uf_dest", note="northern states are ~1800 km farther"),
            finding("association", "st_entr", "uf_dest", note="late deliveries concentrate in the north"),
        ],
    )


def noise(seed: int = 7) -> BenchDataset:
    """
    Independent random columns and nothing planted: every pattern reported here is a false
    positive. It measures how often the engine sees things that aren't there.
    """
    rng = np.random.default_rng(seed)
    n = 2000
    dates = sample_days(rng, "2025-01-01", "2025-12-31", n, lambda d: np.ones(len(d)))
    df = pd.DataFrame({
        "registro": np.arange(1, n + 1),
        "data": dates.dt.strftime("%d/%m/%Y"),
        "grupo": rng.choice(list("ABCD"), size=n),
        "categoria": rng.choice([f"Cat {i}" for i in range(1, 7)], size=n),
        "loja": rng.choice([f"Loja {i:02d}" for i in range(1, 13)], size=n),
        "medida_a": np.round(rng.normal(100, 15, n), 2),
        "medida_b": np.round(rng.lognormal(3, 0.8, n), 2),
        "medida_c": np.round(rng.uniform(0, 50, n), 2),
        "medida_d": rng.poisson(4, n),
    })
    return BenchDataset(
        "ruido", "none (pure noise)", df, sep=";", decimal=",",
        columns={
            "registro": role("identifier"),
            "data": role("time"),
            "grupo": role("dimension"),
            "categoria": role("dimension"),
            "loja": role("dimension"),
            "medida_a": role("measure"),
            "medida_b": role("measure"),
            "medida_c": role("measure"),
            "medida_d": role("measure"),
        },
        planted=[],
    )


GENERATORS = [ecommerce, hr, iot, survey, clinic, logistics, noise]


def all_datasets() -> list[BenchDataset]:
    return [make() for make in GENERATORS]
