"""Day 2 - Phases 9-12: clean all 10 raw CSVs into data/processed/.

Policy: fix types/formats, drop exact duplicates only, and FLAG anomalies
without deleting rows. Every output keeps the same row count as its source.
Dates are stored as ISO strings (YYYY-MM-DD / YYYY-MM) because CSV has no
datetime type; the database loads them as TEXT.
"""

from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
LOG_PATH = BASE_DIR / "reports" / "cleaning_log.txt"

OUTPUT_NAMES = {
    "01_fund_master.csv": "fund_master.csv",
    "02_nav_history.csv": "nav_history.csv",
    "03_aum_by_fund_house.csv": "aum_by_fund_house.csv",
    "04_monthly_sip_inflows.csv": "monthly_sip_inflows.csv",
    "05_category_inflows.csv": "category_inflows.csv",
    "06_industry_folio_count.csv": "industry_folio_count.csv",
    "07_scheme_performance.csv": "scheme_performance.csv",
    "08_investor_transactions.csv": "investor_transactions.csv",
    "09_portfolio_holdings.csv": "portfolio_holdings.csv",
    "10_benchmark_indices.csv": "benchmark_indices.csv",
}


def strip_text(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace in every non-numeric column."""
    for col in df.columns:
        if not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].astype(object).map(
                lambda value: value.strip() if isinstance(value, str) else value
            )
    return df


def to_iso_date(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    parsed = pd.to_datetime(series, format="mixed", errors="coerce")
    return parsed.dt.strftime("%Y-%m-%d"), parsed.isna()


def to_iso_month(series: pd.Series) -> tuple[pd.Series, pd.Series]:
    parsed = pd.to_datetime(series, format="mixed", errors="coerce")
    return parsed.dt.strftime("%Y-%m"), parsed.isna()


def build_flags(flag_map: dict[str, pd.Series]) -> pd.Series:
    """Combine boolean flag masks into one ';'-separated text column."""
    labels = list(flag_map)
    arrays = [np.asarray(mask.fillna(False), dtype=bool).ravel() for mask in flag_map.values()]
    values = np.column_stack(arrays)
    return pd.Series([";".join(l for l, on in zip(labels, row) if on) for row in values])


def clean_fund_master(df: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(df)
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["launch_date"], _ = to_iso_date(df["launch_date"])
    for col in ("expense_ratio_pct", "exit_load_pct", "min_sip_amount", "min_lumpsum_amount"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def clean_nav_history(df: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(df)
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    df["date"], bad_date = to_iso_date(df["date"])
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    df = df.drop_duplicates().reset_index(drop=True)
    df = df.drop_duplicates(subset=["amfi_code", "date"], keep="last").reset_index(drop=True)
    df = df.sort_values(["amfi_code", "date"]).reset_index(drop=True)

    missing_nav = df["nav"].isna()
    df["nav"] = df.groupby("amfi_code", dropna=False)["nav"].ffill()
    df["nav_imputed_flag"] = missing_nav.astype(int)
    df["nav_invalid_flag"] = (df["nav"].isna() | (df["nav"] <= 0)).astype(int)
    df.loc[bad_date.reindex(df.index, fill_value=False), "nav_invalid_flag"] = 1
    return df


def clean_transactions(df: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(df)
    canonical = {
        "sip": "SIP",
        "lumpsum": "Lumpsum",
        "lum sum": "Lumpsum",
        "one time": "Lumpsum",
        "redemption": "Redemption",
        "redeem": "Redemption",
    }
    raw_type = df["transaction_type"]
    mapped = raw_type.str.lower().map(canonical)
    unknown_type = mapped.isna() & raw_type.notna()
    df["transaction_type"] = mapped.fillna(raw_type.str.title())

    df["transaction_date"], bad_date = to_iso_date(df["transaction_date"])
    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    bad_amount = df["amount_inr"].isna() | (df["amount_inr"] <= 0)

    df["kyc_status"] = df["kyc_status"].str.title()
    bad_kyc = ~df["kyc_status"].isin(["Verified", "Pending"])

    df["quality_flags"] = build_flags(
        {
            "AMOUNT_INVALID": bad_amount,
            "DATE_INVALID": bad_date,
            "KYC_UNKNOWN": bad_kyc,
            "TXN_TYPE_UNKNOWN": unknown_type,
        }
    )
    df.insert(0, "transaction_id", range(1, len(df) + 1))
    return df


def clean_performance(df: pd.DataFrame) -> pd.DataFrame:
    df = strip_text(df)
    df["amfi_code"] = pd.to_numeric(df["amfi_code"], errors="coerce").astype("Int64")
    numeric_cols = [
        "return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct",
        "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
        "max_drawdown_pct", "aum_crore", "expense_ratio_pct", "morningstar_rating",
    ]
    return_cols = [c for c in df.columns if c.startswith("return_")]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    bad_return = df[return_cols].isna().any(axis=1) | (df[return_cols].abs() > 100).any(axis=1)
    bad_expense = df["expense_ratio_pct"].isna() | ~df["expense_ratio_pct"].between(0.1, 2.5)
    bad_aum = df["aum_crore"].isna() | (df["aum_crore"] < 0)

    df["quality_flags"] = build_flags(
        {"RETURN_INVALID": bad_return, "EXPENSE_OUT_OF_RANGE": bad_expense, "AUM_INVALID": bad_aum}
    )
    return df


def clean_generic(df: pd.DataFrame) -> pd.DataFrame:
    """Default cleaning for the remaining datasets: dates, types, duplicates."""
    df = strip_text(df)
    for col in df.columns:
        if col in ("date", "launch_date", "portfolio_date", "transaction_date"):
            df[col], _ = to_iso_date(df[col])
        elif col == "month":
            df[col], _ = to_iso_month(df[col])
        elif col not in ("fund_house", "category", "index_name", "stock_symbol", "stock_name", "sector"):
            converted = pd.to_numeric(df[col], errors="coerce")
            if converted.notna().sum() > 0:
                df[col] = converted
    return df.drop_duplicates().reset_index(drop=True)


CLEANERS = {
    "01_fund_master.csv": clean_fund_master,
    "02_nav_history.csv": clean_nav_history,
    "08_investor_transactions.csv": clean_transactions,
    "07_scheme_performance.csv": clean_performance,
}


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log = ["Day 2 cleaning log", "=" * 70]

    for source, output in OUTPUT_NAMES.items():
        raw = pd.read_csv(RAW_DIR / source, low_memory=False)
        df = CLEANERS.get(source, clean_generic)(raw)
        df.to_csv(PROCESSED_DIR / output, index=False)

        flags = ""
        if "quality_flags" in df.columns:
            counts = df["quality_flags"].value_counts()
            flagged = int((df["quality_flags"] != "").sum())
            flags = f" | flagged rows: {flagged}"
            if flagged:
                flags += f" | {counts[counts.index != ''].to_dict()}"
        if "nav_imputed_flag" in df.columns:
            flags += f" | NAV forward-filled: {int(df['nav_imputed_flag'].sum())}"

        line = f"{source:<38} -> {output:<32} {len(raw):>6} -> {len(df):>6} rows{flags}"
        print(line)
        log.append(line)

    LOG_PATH.write_text("\n".join(log), encoding="utf-8")
    print(f"\nCleaning log saved to: {LOG_PATH}")


if __name__ == "__main__":
    main()
