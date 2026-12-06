from dataclasses import dataclass, field

ROLES = ("measure", "dimension", "time", "identifier", "text", "empty")
# measure:    a quantity to aggregate (revenue, temperature, score)
# dimension:  a way to group rows (category, region, status, yes/no)
# time:       when the row happened (dates, timestamps, years)
# identifier: names one entity (order id, customer code, zip code); counted, not summed
# text:       free text (comments, descriptions)
# empty:      no values at all
AGGREGATIONS = ("sum", "mean")  # sum when adding rows makes sense (money, quantities), mean otherwise
KPI_AGGREGATIONS = ("sum", "mean", "median", "count", "nunique", "share")
OPERATORS = ("in", "not in")


@dataclass
class ColumnSemantics:
    name: str
    role: str
    aggregation: str | None = None       # measures only
    unit: str | None = None              # "BRL", "°C", "%", "minutes"...
    higher_is_better: bool | None = None  # None when the column is not good or bad by itself
    description: str = ""
    source: str = "heuristic"            # "heuristic" or "llm"


@dataclass
class Condition:
    column: str
    op: str             # "in" or "not in"
    values: list        # already converted to the column's type


@dataclass
class KPI:
    """
    A headline number, defined so code computes it:
      sum / mean / median of `column`, count of rows, nunique of `column`,
      or share = fraction of the rows (after `where`) that satisfy `match`.
    `where` filters the rows first in every case.
    """
    name: str
    aggregation: str
    column: str | None = None
    where: list[Condition] = field(default_factory=list)
    match: list[Condition] = field(default_factory=list)
    higher_is_better: bool | None = None
    unit: str | None = None
    description: str = ""
    value: float | None = None  # filled in by validation


@dataclass
class DatasetSemantics:
    domain: str = ""
    row_grain: str = ""   # what one row is: "one order", "one hourly reading"
    summary: str = ""
    columns: dict[str, ColumnSemantics] = field(default_factory=dict)
    kpis: list[KPI] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # what validation rejected or fixed, and why
    source: str = "heuristic"

    def of_role(self, role: str) -> list[str]:
        return [name for name, c in self.columns.items() if c.role == role]

    @property
    def measures(self) -> list[str]:
        return self.of_role("measure")

    @property
    def dimensions(self) -> list[str]:
        return self.of_role("dimension")

    @property
    def times(self) -> list[str]:
        return self.of_role("time")

    def text(self) -> str:
        """A compact description for prompts and logs."""
        lines = []
        if self.domain:
            lines.append(f"Domain: {self.domain}. Each row is {self.row_grain}." if self.row_grain else f"Domain: {self.domain}.")
        for c in self.columns.values():
            extra = [x for x in (
                c.aggregation and f"aggregate by {c.aggregation}",
                c.unit and f"unit {c.unit}",
                c.higher_is_better is not None and ("higher is better" if c.higher_is_better else "lower is better"),
            ) if x]
            lines.append(f"- {c.name}: {c.role}" + (f" ({', '.join(extra)})" if extra else "")
                         + (f" — {c.description}" if c.description else ""))
        for k in self.kpis:
            lines.append(f"KPI {k.name}: {k.value:g}" if k.value is not None else f"KPI {k.name}")
        return "\n".join(lines)
