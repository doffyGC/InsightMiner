import pandas as pd
import pytest
from app.services.dataframe_services import dataframe_service


@pytest.fixture(autouse=True, scope="session")
def stop_sandbox():
    # one query process serves the whole run (reloaded per DataFrame); stop it at the end
    yield
    if dataframe_service._sandbox is not None:
        dataframe_service._sandbox.close()


@pytest.fixture(autouse=True)
def reset_dataset():
    # the service is a module-level singleton, so clear it between tests
    dataframe_service.df = dataframe_service.path = None
    dataframe_service.use_llm_semantics = False  # never call the API from tests
    yield
    dataframe_service.df = dataframe_service.path = None


@pytest.fixture
def write_csv(tmp_path):
    """Write raw text to a CSV file and return its path."""
    def write(text: str, name: str = "data.csv", encoding: str = "utf-8") -> str:
        path = tmp_path / name
        path.write_text(text, encoding=encoding, newline="")
        return str(path)
    return write


@pytest.fixture
def use_df():
    """Make a DataFrame the currently loaded dataset."""
    def use(df: pd.DataFrame) -> pd.DataFrame:
        dataframe_service.df = df
        return df
    return use
