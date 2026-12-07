"""
Reading a table from the formats people actually have: CSV, Excel, Parquet and JSON.

Every loader returns the DataFrame and notes on any choice it made (which sheet, which row was the
header), so the page can say so instead of choosing silently.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

CSV = {".csv", ".tsv", ".txt"}
EXCEL = {".xlsx", ".xlsm"}
PARQUET = {".parquet", ".pq"}
JSON = {".json", ".jsonl", ".ndjson"}
SUPPORTED = CSV | EXCEL | PARQUET | JSON
HEADER_SCAN_ROWS = 20


class UnsupportedFormat(ValueError):
    pass


@dataclass
class Loaded:
    df: pd.DataFrame
    format: str
    notes: list[str] = field(default_factory=list)  # for people and the agent, in English
    sheet: str | None = None    # Excel: the sheet read...
    sheets: int = 0             # ...out of how many
    header_row: int = 1         # 1-based row of the column names (Excel)
    flattened: bool = False     # JSON: nested fields became parent.child columns

    def info(self) -> dict:
        """The same choices as data, so the page can say them in its own language."""
        return {"format": self.format, "sheet": self.sheet, "sheets": self.sheets,
                "header_row": self.header_row, "flattened": self.flattened}


def header_row(sheet: pd.DataFrame) -> int:
    """
    The row holding the column names. Spreadsheets often start with a title or a blank line: the
    header is the first row about as wide as the table whose cells are all text.
    """
    top = sheet.head(HEADER_SCAN_ROWS)
    width = int(top.notna().sum(axis=1).max() or 0)
    for n, (_, row) in enumerate(top.iterrows()):
        cells = row.dropna()
        if len(cells) >= max(1, 0.6 * width) and all(isinstance(v, str) for v in cells):
            return n
    return 0


def table_from_sheet(sheet: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """The table and the 0-based sheet row of its header (counting blank rows, as Excel shows it)."""
    sheet = sheet.dropna(how="all").dropna(axis=1, how="all")
    if sheet.empty:
        return sheet, 0
    rows = list(sheet.index)
    sheet = sheet.reset_index(drop=True)
    h = header_row(sheet)
    names, seen = [], {}
    for n, value in enumerate(sheet.iloc[h]):
        name = str(value).strip() if pd.notna(value) and str(value).strip() else f"coluna_{n + 1}"
        seen[name] = seen.get(name, 0) + 1
        names.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    table = sheet.iloc[h + 1:].reset_index(drop=True)
    table.columns = names
    table = table.dropna(how="all").infer_objects()
    for column in table.columns:  # numbers stored as text in the sheet
        if table[column].dtype == object:
            converted = pd.to_numeric(table[column], errors="coerce")
            if converted.notna().sum() == table[column].notna().sum() and converted.notna().any():
                table[column] = converted
    return table, rows[h]


def load_excel(path: str) -> Loaded:
    sheets = pd.read_excel(path, sheet_name=None, header=None, engine="openpyxl")
    tables = {name: table_from_sheet(sheet) for name, sheet in sheets.items()}
    tables = {name: t for name, t in tables.items() if not t[0].empty}
    if not tables:
        raise ValueError("the workbook has no data")
    name = max(tables, key=lambda n: tables[n][0].size)  # the sheet with the most cells of data
    df, h = tables[name]
    notes = []
    if len(sheets) > 1:
        notes.append(f"sheet '{name}' ({len(sheets)} sheets in the file; this one has the most data)")
    if h:
        notes.append(f"header on row {h + 1} of the sheet (rows above it were titles)")
    return Loaded(df, "excel", notes, sheet=str(name), sheets=len(sheets), header_row=h + 1)


def load_json(path: str) -> Loaded:
    if Path(path).suffix.lower() in {".jsonl", ".ndjson"}:
        return Loaded(pd.read_json(path, lines=True), "json")
    raw = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    if isinstance(raw, dict):  # {"data": [...]} or {"rows": [...]}: the first list of records inside
        lists = [v for v in raw.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
        if not lists:
            raise ValueError("the JSON has no list of records")
        raw = lists[0]
    if not isinstance(raw, list):
        raise ValueError("the JSON has no list of records")
    nested = any(isinstance(v, dict) for r in raw[:50] if isinstance(r, dict) for v in r.values())
    return Loaded(pd.json_normalize(raw), "json", ["nested fields flattened as parent.child"] if nested else [],
                  flattened=nested)


def load_table(path: str) -> Loaded:
    from app.services.dataframe_services import load_csv_file

    suffix = Path(path).suffix.lower()
    if suffix in CSV or not suffix:
        return Loaded(load_csv_file(path), "csv")
    if suffix in EXCEL:
        return load_excel(path)
    if suffix in PARQUET:
        return Loaded(pd.read_parquet(path), "parquet")
    if suffix in JSON:
        return load_json(path)
    raise UnsupportedFormat(f"unsupported file type '{suffix}'; use CSV, Excel (.xlsx), Parquet or JSON")
