import csv
import pandas as pd

CANDIDATE_SEPARATORS = [";", ",", "\t", "|"]
ENCODINGS = ["utf-8-sig", "latin-1"]  # latin-1 covers CSVs exported by Excel in Portuguese
SAMPLE_LINES = 50
DECIMAL_COMMA_NUMBER = r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"


def detect_encoding(path: str) -> str:
    for encoding in ENCODINGS:
        try:
            with open(path, encoding=encoding) as f:
                f.read()
            return encoding
        except UnicodeDecodeError:
            continue
    return ENCODINGS[-1]


def detect_separator(path: str, encoding: str) -> str:
    """
    Pick the separator that splits the first lines into the same number of columns (more than one).
    Ties go to the one producing more columns, then to the order in CANDIDATE_SEPARATORS.
    """
    with open(path, encoding=encoding, newline="") as f:
        sample = [line for _, line in zip(range(SAMPLE_LINES), f) if line.strip()]
    if not sample:
        return ","

    best, best_columns = ",", 1
    for sep in CANDIDATE_SEPARATORS:
        counts = {len(row) for row in csv.reader(sample, delimiter=sep)}
        if len(counts) == 1 and (columns := counts.pop()) > best_columns:
            best, best_columns = sep, columns
    return best


def convert_decimal_commas(df: pd.DataFrame) -> pd.DataFrame:
    """
    Turn text columns written as Brazilian numbers ('5.200,50', '0,5', '350') into numbers.
    Only when every value fits and at least one has a decimal comma, so codes and labels stay text.
    """
    for column in df.select_dtypes(include="object").columns:
        values = df[column].dropna().astype(str).str.strip()
        if values.empty or not values.str.contains(",", regex=False).any():
            continue
        if values.str.fullmatch(DECIMAL_COMMA_NUMBER).all():
            df[column] = pd.to_numeric(df[column].map(
                lambda v: v if pd.isna(v) else str(v).strip().replace(".", "").replace(",", ".")
            ))
    return df


def load_csv_file(path: str) -> pd.DataFrame:
    """A CSV with its encoding, separator and decimal commas detected."""
    encoding = detect_encoding(path)
    sep = detect_separator(path, encoding)
    return convert_decimal_commas(pd.read_csv(path, sep=sep, encoding=encoding))


class DataFrameService:
    def __init__(self):
        self.df = None
        self.path = None
        self.use_llm_semantics = True  # tests turn it off, so they never call the API
        self._semantics = None
        self._semantics_of = None      # the DataFrame the cached semantics describe
        self.load_notes: list[str] = []
        self._sandbox = None

    def semantics(self):
        """Column roles and KPIs of the loaded dataset, computed once per dataset (the LLM is slow)."""
        from app.semantic import infer_semantics  # the semantic layer imports the tools, which import this

        df = self.get_df()
        if self._semantics is None or self._semantics_of is not df:
            self._semantics = infer_semantics(df, use_llm=self.use_llm_semantics)
            self._semantics_of = df
        return self._semantics

    def cached_semantics(self):
        """The semantics if already computed for the loaded dataset, else None (never computes)."""
        return self._semantics if self.df is not None and self._semantics_of is self.df else None

    def load_csv(self, path: str):
        self.df = load_csv_file(path)
        self.path, self.load_notes = path, []
        return self.df

    def load(self, path: str):
        """Any supported format: CSV, Excel, Parquet, JSON (see app.services.loaders)."""
        from app.services.loaders import load_table

        loaded = load_table(path)
        self.df, self.path, self.load_notes = loaded.df, path, loaded.notes
        return self.df

    def sandbox(self):
        """The process where model-written queries run (started on first use, reused after)."""
        from app.sandbox import Sandbox

        if self._sandbox is None:
            self._sandbox = Sandbox()
        return self._sandbox

    def schema(self) -> str:
        """Columns of the loaded dataset with their types, one per line."""
        return "\n".join(f"- {col} ({dtype})" for col, dtype in self.get_df().dtypes.items())

    def get_df(self):
        if self.df is None:
            raise ValueError("No dataset loaded.")
        return self.df

dataframe_service = DataFrameService()
