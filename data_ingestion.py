"""Day 1 - Phase 3: load and inspect the 10 raw mutual-fund CSV datasets.

For every CSV in data/raw this script prints:
  * shape
  * dtypes
  * head()
  * a short list of detected anomalies

A plain-text copy of the whole inspection is written to
reports/data_ingestion_report.txt so it can be reviewed later.
"""

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORT_PATH = BASE_DIR / "reports" / "data_ingestion_report.txt"
EXPECTED_FILES = 10
DATE_HINTS = ("date", "month", "year", "launch", "time")


def find_csvs() -> list[Path]:
    """Return the raw CSVs in a stable, numbered order."""
    files = sorted(RAW_DIR.glob("*.csv"))
    if not files:
        raise FileNotFoundError(f"No CSV files found in {RAW_DIR}")
    return files


def detect_anomalies(df: pd.DataFrame) -> list[str]:
    """Return human-readable warnings about likely data-quality problems."""
    issues: list[str] = []

    missing = df.isna().sum()
    missing = missing[missing > 0]
    if not missing.empty:
        details = ", ".join(
            f"{col}: {int(n)} ({n / len(df):.1%})" for col, n in missing.items()
        )
        issues.append(f"missing values -> {details}")

    dupes = int(df.duplicated().sum())
    if dupes:
        issues.append(f"fully duplicated rows: {dupes}")

    unnamed = [c for c in df.columns if str(c).startswith("Unnamed")]
    if unnamed:
        issues.append(f"unnamed/index-like columns: {unnamed}")

    padded = [c for c in df.columns if c != c.strip()]
    if padded:
        issues.append(f"column names with leading/trailing whitespace: {padded}")

    if df.columns.duplicated().any():
        issues.append("duplicate column names")

    for col in df.columns:
        series = df[col]

        if series.nunique(dropna=False) <= 1:
            issues.append(f"'{col}' is constant or empty")
            continue

        if series.dtype == "object":
            non_null = series.dropna()
            if non_null.empty:
                continue

            numeric = pd.to_numeric(non_null, errors="coerce")
            if numeric.notna().mean() > 0.9:
                issues.append(f"'{col}' looks numeric but is stored as text")

            if any(hint in str(col).lower() for hint in DATE_HINTS):
                try:
                    parsed = pd.to_datetime(non_null.head(1000), errors="coerce")
                    if parsed.notna().mean() > 0.9:
                        issues.append(f"'{col}' contains dates stored as text")
                except (ValueError, TypeError):
                    pass

            types = {type(v).__name__ for v in non_null.head(1000)}
            if len(types) > 1:
                issues.append(f"'{col}' mixes Python types: {sorted(types)}")

    return issues


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def emit(line: str = "") -> None:
        lines.append(line)
        print(line)

    csvs = find_csvs()
    emit(f"Raw CSV files found: {len(csvs)}")
    if len(csvs) != EXPECTED_FILES:
        emit(f"WARNING: expected {EXPECTED_FILES} CSV files, found {len(csvs)}")
    emit("=" * 78)

    for path in csvs:
        df = pd.read_csv(path, low_memory=False)

        emit(f"\nFILE: {path.name}")
        emit(f"SHAPE: {df.shape[0]} rows x {df.shape[1]} columns")
        emit("DTYPES:")
        emit(df.dtypes.to_string())
        emit("HEAD:")
        emit(df.head().to_string())

        issues = detect_anomalies(df)
        emit("ANOMALIES:")
        if issues:
            for issue in issues:
                emit(f"  - {issue}")
        else:
            emit("  none detected by the automated checks")

        emit("-" * 78)

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nFull inspection report saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
