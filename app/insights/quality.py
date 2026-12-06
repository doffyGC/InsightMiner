"""Data quality: missing values and duplicated rows, so the dashboard can warn before it concludes."""
import pandas as pd

from app.insights.model import Insight, pct, reliability
from app.semantic import DatasetSemantics

MIN_MISSING = 0.01


def find_quality(df: pd.DataFrame, semantics: DatasetSemantics) -> list[Insight]:
    found = []
    missing = df.isna().mean()
    for column, share in missing[missing >= MIN_MISSING].sort_values(ascending=False).items():
        if semantics.columns.get(str(column)) and semantics.columns[str(column)].role == "empty":
            title = f"{column} is completely empty."
        else:
            title = f"{column} is missing in {pct(share)} of rows ({int(df[column].isna().sum())} rows)."
        found.append(Insight(
            "missing", (str(column),), title, facts={"share": share, "rows": int(df[column].isna().sum())},
            effect=min(1.0, share * 2), reliability=reliability(None, len(df)),
            evidence=f'df["{column}"].isna().mean()',
        ))
    duplicates = int(df.duplicated().sum())
    if duplicates:
        share = duplicates / len(df)
        found.append(Insight(
            "duplicates", (),
            f"{duplicates} {'row is an exact duplicate' if duplicates == 1 else 'rows are exact duplicates'} "
            f"of another row ({pct(share)}).",
            facts={"rows": duplicates, "share": share},
            effect=min(1.0, 0.3 + share * 10), reliability=reliability(None, len(df)),
            evidence="df.duplicated().sum()",
        ))
    return found
