"""Sample datasets one click away: the benchmark's synthetic domains plus the CSVs in `data/`."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from app.bench.datasets import GENERATORS
from app.services.dataframe_services import DataFrameService

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "outputs" / "samples"


@dataclass(frozen=True)
class Sample:
    key: str
    pt: str
    en: str
    about_pt: str
    about_en: str
    icon: str                # a lucide icon name for the sample's card
    file: str | None = None  # a CSV in data/; otherwise a benchmark generator with this name


SAMPLES = [
    Sample("ecommerce_orders", "Pedidos de e-commerce", "E-commerce orders",
           "Pedidos com receita, canal, região e cliente, em 18 meses.",
           "Orders with revenue, channel, region and customer over 18 months.", "shopping-cart"),
    Sample("clinica_agendamentos", "Agendamentos de clínica", "Clinic appointments",
           "Consultas com convênio, espera e comparecimento.",
           "Appointments with insurance, waiting time and attendance.", "stethoscope"),
    Sample("iot_sensors", "Sensores IoT", "IoT sensors",
           "Leituras horárias de temperatura e umidade por local.",
           "Hourly temperature and humidity readings per location.", "cpu"),
    Sample("rh_colaboradores", "Colaboradores (RH)", "Employees (HR)",
           "Salário, cargo, área e desligamentos.", "Salary, role, department and attrition.", "users"),
    Sample("pesquisa_satisfacao", "Pesquisa de satisfação", "Satisfaction survey",
           "Notas, NPS e comentários por canal de atendimento.", "Scores, NPS and comments per service channel.",
           "message-square"),
    Sample("logistica_legado", "Logística (exportação legada)", "Logistics (legacy export)",
           "Fretes com cabeçalhos abreviados, datas e decimais brasileiros.",
           "Freight with abbreviated headers, Brazilian dates and decimals.", "truck"),
    Sample("vendas", "Vendas", "Sales", "Vendas sintéticas com valores ausentes, extremos e linhas duplicadas.",
           "Synthetic sales with missing values, outliers and duplicated rows.", "receipt", file="vendas.csv"),
    Sample("ruido", "Ruído puro (controle)", "Pure noise (control)",
           "Colunas aleatórias: nenhuma tendência, diferença ou relação deve aparecer, só os valores extremos "
           "que existem de fato.",
           "Random columns: no trend, difference or relationship should appear, only the extreme values "
           "that really exist.", "shuffle"),
]
BY_KEY = {s.key: s for s in SAMPLES}


def sample_path(key: str) -> Path:
    """The sample as a CSV file, written the way a real export looks (the benchmark ones once)."""
    sample = BY_KEY[key]
    if sample.file:
        return ROOT / "data" / sample.file
    path = CACHE / f"{key}.csv"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        dataset = next(d for d in (make() for make in GENERATORS) if d.name == key)
        dataset.write(CACHE)
    return path


@lru_cache(maxsize=None)
def sample_shape(key: str) -> tuple[int, int]:
    df = DataFrameService().load_csv(str(sample_path(key)))
    return len(df), df.shape[1]


def sample_list(lang: str) -> list[dict]:
    pt = lang == "pt"
    return [{"key": s.key, "name": s.pt if pt else s.en, "about": s.about_pt if pt else s.about_en, "icon": s.icon,
             "rows": sample_shape(s.key)[0], "columns": sample_shape(s.key)[1]} for s in SAMPLES]
