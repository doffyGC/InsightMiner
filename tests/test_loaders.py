import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.api.server import app
from app.services.dataframe_services import dataframe_service
from app.services.loaders import UnsupportedFormat, load_table
from app.tools.load_dataset import load_dataset_tool

client = TestClient(app)


@pytest.fixture
def workbook(tmp_path):
    """A report as people export it: a title above the header, and a small notes sheet."""
    path = tmp_path / "relatorio.xlsx"
    data = pd.DataFrame({"data": pd.date_range("2025-01-01", periods=40, freq="D"),
                         "loja": ["A", "B"] * 20, "valor": [float(n) for n in range(40)]})
    with pd.ExcelWriter(path) as writer:
        pd.DataFrame([["Notas"], ["gerado em 2025"]]).to_excel(writer, sheet_name="Leia-me", index=False, header=False)
        pd.DataFrame([["Relatório de vendas"]]).to_excel(writer, sheet_name="Vendas", index=False, header=False)
        data.to_excel(writer, sheet_name="Vendas", index=False, startrow=2)
    return path


def test_excel_picks_the_sheet_with_data_and_finds_the_header(workbook):
    loaded = load_table(str(workbook))
    assert list(loaded.df.columns) == ["data", "loja", "valor"]
    assert loaded.df.shape == (40, 3)
    assert pd.api.types.is_datetime64_any_dtype(loaded.df["data"])
    assert pd.api.types.is_numeric_dtype(loaded.df["valor"])
    assert (loaded.sheet, loaded.sheets, loaded.header_row) == ("Vendas", 2, 3)
    assert any("sheet 'Vendas'" in n for n in loaded.notes)


def test_excel_numbers_typed_as_text_become_numbers(tmp_path):
    path = tmp_path / "t.xlsx"
    pd.DataFrame({"id": ["a", "b"], "n": ["1", "2.5"]}).to_excel(path, index=False)
    df = load_table(str(path)).df
    assert df["n"].tolist() == [1.0, 2.5] and df["id"].dtype == object


def test_parquet(tmp_path):
    path = tmp_path / "t.parquet"
    pd.DataFrame({"x": [1, 2], "y": ["a", "b"]}).to_parquet(path)
    loaded = load_table(str(path))
    assert loaded.format == "parquet" and loaded.df.shape == (2, 2)


def test_json_records_nested_and_lines(tmp_path):
    nested = tmp_path / "t.json"
    nested.write_text(json.dumps({"data": [{"id": 1, "cliente": {"uf": "RS"}}, {"id": 2, "cliente": {"uf": "SP"}}]}))
    loaded = load_table(str(nested))
    assert list(loaded.df.columns) == ["id", "cliente.uf"] and loaded.flattened
    lines = tmp_path / "t.jsonl"
    lines.write_text('{"a": 1}\n{"a": 2}\n')
    assert load_table(str(lines)).df["a"].tolist() == [1, 2]


def test_json_without_records(tmp_path):
    path = tmp_path / "t.json"
    path.write_text('{"a": 1}')
    with pytest.raises(ValueError, match="list of records"):
        load_table(str(path))


def test_unsupported_format(tmp_path):
    with pytest.raises(UnsupportedFormat):
        load_table(str(tmp_path / "t.docx"))


def test_agent_tool_loads_excel_and_says_what_it_chose(workbook):
    result = load_dataset_tool(str(workbook))
    assert "Shape: (40, 3)" in result and "Note: sheet 'Vendas'" in result
    assert dataframe_service.load_notes


def test_upload_excel_through_the_api(workbook):
    with open(workbook, "rb") as f:
        sid = client.post("/api/upload", files={"file": ("relatorio.xlsx", f.read())}).json()["id"]
    data = client.post(f"/api/dashboard/{sid}", json={"lang": "pt"}).json()
    assert data["dataset"]["name"] == "relatorio" and data["dataset"]["rows"] == 40
    assert data["dataset"]["load"] == {"format": "excel", "sheet": "Vendas", "sheets": 2, "header_row": 3,
                                       "flattened": False}


def test_upload_rejects_unknown_types():
    response = client.post("/api/upload", files={"file": ("notas.docx", b"PK...")})
    assert response.status_code == 415
