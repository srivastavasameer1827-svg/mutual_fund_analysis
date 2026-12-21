"""Day 2 - Phase 1: clean the 10 raw mutual-fund CSV datasets.

The three datasets called out in the brief receive dataset-specific treatment:

* ``02_nav_history.csv``     - parse dates, sort, forward-fill NAV, de-duplicate,
                              validate NAV > 0.
* ``08_investor_transactions.csv`` - standardise transaction_type, validate
                              amount > 0, fix date formats, check KYC enums.
* ``07_scheme_performance.csv``    - numeric validation, anomaly flags,
                              expense_ratio range check.

The remaining seven datasets receive generic hygiene (whitespace, unnamed
columns, exact duplicates, ISO date/month formats).  No calendar rows are
invented, so cleaned row counts stay equal to the source row counts.

Outputs
-------
data/processed/<dataset name>         (10 cleaned CSVs, e.g. nav_history.csv)
reports/cleaning_report.txt           (human-readable audit trail)
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
REPORT_PATH = BASE_DIR / "reports" / "cleaning_report.txt"

SOURCE_FILES = [
    "01_fund_master.csv",
    "02_nav_history.csv",
    "03_aum_by_fund_house.csv",
    "04_monthly_sip_inflows.csv",
    "05_category_inflows.csv",
    "06_industry_folio_count.csv",
    "07_scheme_performance.csv",
    "08_investor_transactions.csv",
    "09_portfolio_holdings.csv",
    "10_benchmark_indices.csv",
]

# Cleaned files use the dataset names from the brief (numbering dropped).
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

# date-like columns per dataset; "month" columns keep year-month granularity
DATE_COLUMNS: dict[str, list[str]] = {
    "01_fund_master.csv": ["launch_date"],
    "02_nav_history.csv": ["date"],
    "03_aum_by_fund_house.csv": ["date"],
    "04_monthly_sip_inflows.csv": ["month"],
    "05_category_inflows.csv": ["month"],
    "06_industry_folio_count.csv": ["month"],
    "07_scheme_performance.csv": [],
    "08_investor_transactions.csv": ["transaction_date"],
    "09_portfolio_holdings.csv": ["portfolio_date"],
    "10_benchmark_indices.csv": ["date"],
}
MONTH_COLUMNS = {
    "04_monthly_sip_inflows.csv": ["month"],
    "05_category_inflows.csv": ["month"],
    "06_industry_folio_count.csv": ["month"],
}

PERFORMANCE_NUMERIC_COLUMNS = [
    "return_1yr_pct",
    "return_3yr_pct",
    "return_5yr_pct",
    "benchmark_3yr_pct",
    "alpha",
    "beta",
    "sharpe_ratio",
    "sortino_ratio",
    "std_dev_ann_pct",
    "max_drawdown_pct",
]

TYPE_MAP = {
    "sip": "SIP",
    "s": "SIP",
    "systematic investment": "SIP",
    "systematic investment plan": "SIP",
    "lumpsum": "Lumpsum",
    "lump sum": "Lumpsum",
    "lumpsump": "Lumpsum",
    "one time": "Lumpsum",
    "one-time": "Lumpsum",
    "onetime": "Lumpsum",
    "redemption": "Redemption",
    "redeem": "Redemption",
    "withdrawal": "Redemption",
}
VALID_TYPES = {"SIP", "Lumpsum", "Redemption"}

KYC_MAP = {
    "verified": "Verified",
    "kyc verified": "Verified",
    "v": "Verified",
    "pending": "Pending",
    "in progress": "Pending",
    "not verified": "Not Verified",
    "unverified": "Not Verified",
    "rejected": "Rejected",
}
VALID_KYC = {"Verified", "Pending", "Not Verified", "Rejected"}

_log_lines: list[str] = []


def log(message: str = "") -> None:
    """Record and echo an audit-trail line."""
    _log_lines.append(message)
    print(message)


def baseline_clean(df: pd.DataFrame) -> pd.DataFrame:
    """Apply hygiene common to every dataset."""
    df = df.copy()
    unnamed = [c for c in df.columns if str(c).startswith("Unnamed")]
    if unnamed:
        df = df.drop(columns=unnamed)
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].str.strip()
    before = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    removed = before - len(df)
    if removed:
        log(f"    removed {removed} fully duplicated row(s)")
    return df


def iso_date(series: pd.Series, month_only: bool = False) -> pd.Series:
    """Parse mixed date strings and return ISO text (YYYY-MM-DD or YYYY-MM)."""
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    fmt = "%Y-%m" if month_only else "%Y-%m-%d"
    return parsed.dt.strftime(fmt)


def clean_nav(df: pd.DataFrame, file_name: str) -> pd.DataFrame:
    """Clean 02_nav_history.csv per the brief."""
    log(f"  [{file_name}] NAV-specific cleaning")
    df = baseline_clean(df)

    parsed = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    bad_dates = int(parsed.isna().sum())
    if bad_dates:
        log(f"    dropped {bad_dates} row(s) with unparseable dates")
        df = df.loc[parsed.notna()].copy()
        parsed = parsed.loc[parsed.notna()]
    df["date"] = parsed

    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
    df = df.sort_values(["amfi_code", "date"], kind="stable").reset_index(drop=True)

    dup_mask = df.duplicated(subset=["amfi_code", "date"], keep="last")
    n_dupes = int(dup_mask.sum())
    if n_dupes:
        log(f"    removed {n_dupes} duplicate (amfi_code, date) row(s)")
        df = df.loc[~dup_mask].reset_index(drop=True)

    before_fill = df["nav"].copy()
    df["nav"] = df.groupby("amfi_code")["nav"].ffill()
    df["nav"] = df.groupby("amfi_code")["nav"].bfill()  # leading gaps
    filled = int((before_fill.isna() & df["nav"].notna()).sum())
    log(
        f"    forward-filled {filled} missing NAV value(s) "
        "(no calendar rows added, so row count is preserved)"
    )

    invalid = df["nav"].isna() | (df["nav"] <= 0)
    n_invalid = int(invalid.sum())
    if n_invalid:
        log(f"    removed {n_invalid} row(s) with NAV <= 0 or still missing")
        df = df.loc[~invalid].reset_index(drop=True)

    df["date"] = iso_date(df["date"])
    return df


def clean_transactions(df: pd.DataFrame, file_name: str) -> pd.DataFrame:
    """Clean 08_investor_transactions.csv per the brief."""
    log(f"  [{file_name}] transaction-specific cleaning")
    df = baseline_clean(df)

    original_types = df["transaction_type"].astype(str).str.strip()
    raw_types = original_types.str.lower()
    standard = raw_types.map(TYPE_MAP)
    unknown_types = int(standard.isna().sum())
    if unknown_types:
        log(f"    flagged {unknown_types} unrecognised transaction_type value(s) as 'Unknown'")
    df["transaction_type"] = standard.fillna("Unknown")
    changed = int((df["transaction_type"] != original_types).sum())
    log(f"    standardised transaction_type: {changed} value(s) normalised to {sorted(VALID_TYPES)}")

    df["amount_inr"] = pd.to_numeric(df["amount_inr"], errors="coerce")
    invalid_amount = df["amount_inr"].isna() | (df["amount_inr"] <= 0)
    n_bad_amount = int(invalid_amount.sum())
    if n_bad_amount:
        log(f"    removed {n_bad_amount} row(s) with amount_inr <= 0 or non-numeric")
        df = df.loc[~invalid_amount].reset_index(drop=True)
    else:
        log("    amount_inr > 0 validated for all rows")

    fixed_dates = iso_date(df["transaction_date"])
    n_bad_dates = int(fixed_dates.isna().sum())
    if n_bad_dates:
        log(f"    removed {n_bad_dates} row(s) with unparseable transaction_date")
        df = df.loc[fixed_dates.notna()].reset_index(drop=True)
        fixed_dates = fixed_dates.loc[fixed_dates.notna()]
    df["transaction_date"] = fixed_dates
    log("    transaction_date converted to ISO format (YYYY-MM-DD)")

    raw_kyc = df["kyc_status"].astype(str).str.strip().str.lower()
    df["kyc_status"] = raw_kyc.map(KYC_MAP).fillna("Unknown")
    bad_kyc = int((df["kyc_status"] == "Unknown").sum())
    log(
        f"    KYC enum check: allowed={sorted(VALID_KYC)}, "
        f"invalid/mapped-to-Unknown={bad_kyc}"
    )
    return df.reset_index(drop=True)


def clean_performance(df: pd.DataFrame, file_name: str) -> pd.DataFrame:
    """Clean 07_scheme_performance.csv per the brief."""
    log(f"  [{file_name}] performance-specific cleaning")
    df = baseline_clean(df)

    coerced_total = 0
    for col in PERFORMANCE_NUMERIC_COLUMNS:
        numeric = pd.to_numeric(df[col], errors="coerce")
        coerced = int((df[col].notna() & numeric.isna()).sum())
        if coerced:
            log(f"    '{col}': {coerced} non-numeric value(s) coerced to NaN")
        coerced_total += coerced
        df[col] = numeric
    log(f"    numeric validation complete across {len(PERFORMANCE_NUMERIC_COLUMNS)} return/risk columns "
        f"({coerced_total} value(s) coerced)")

    reason_counts: dict[str, int] = {}
    reasons: list[list[str]] = [[] for _ in range(len(df))]

    def flag(mask: pd.Series, label: str) -> None:
        count = int(mask.sum())
        if count:
            reason_counts[label] = count
        for idx in df.index[mask]:
            pos = df.index.get_loc(idx)
            reasons[pos].append(label)

    flag(
        (df["expense_ratio_pct"] < 0.1) | (df["expense_ratio_pct"] > 2.5),
        "expense_ratio_outside_0.1-2.5",
    )
    for col in ["return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct"]:
        flag((df[col] < -100) | (df[col] > 100), f"{col}_outside_-100_100")
    flag((df["beta"] < 0) | (df["beta"] > 3), "beta_outside_0_3")
    flag((df["sharpe_ratio"] < -5) | (df["sharpe_ratio"] > 15), "sharpe_outside_-5_15")
    flag((df["alpha"] < -10) | (df["alpha"] > 10), "alpha_outside_-10_10")
    flag((df["std_dev_ann_pct"] < 0) | (df["std_dev_ann_pct"] > 100), "std_dev_outside_0_100")
    flag(df["max_drawdown_pct"] > 0, "max_drawdown_positive")
    flag(df["aum_crore"] <= 0, "aum_non_positive")
    flag(~df["morningstar_rating"].between(1, 5), "morningstar_rating_outside_1_5")

    df["is_anomaly"] = [int(bool(r)) for r in reasons]
    df["anomaly_flags"] = ["; ".join(r) if r else "" for r in reasons]
    log(f"    anomaly rules applied: {int(df['is_anomaly'].sum())} row(s) flagged")
    for label, count in reason_counts.items():
        log(f"      - {label}: {count} row(s)")
    log(
        f"    expense_ratio range check [0.1%, 2.5%]: observed "
        f"{df['expense_ratio_pct'].min():.2f}% - {df['expense_ratio_pct'].max():.2f}%"
    )
    return df.reset_index(drop=True)


def clean_generic(df: pd.DataFrame, file_name: str) -> pd.DataFrame:
    """Generic hygiene for the seven datasets without specific instructions."""
    df = baseline_clean(df)
    for col in DATE_COLUMNS.get(file_name, []):
        if col in df.columns:
            df[col] = iso_date(df[col], month_only=col in MONTH_COLUMNS.get(file_name, []))
    return df


def clean_file(file_name: str, df: pd.DataFrame) -> pd.DataFrame:
    if file_name == "02_nav_history.csv":
        return clean_nav(df, file_name)
    if file_name == "08_investor_transactions.csv":
        return clean_transactions(df, file_name)
    if file_name == "07_scheme_performance.csv":
        return clean_performance(df, file_name)
    return clean_generic(df, file_name)


def main() -> None:
    _log_lines.clear()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

    log("=" * 78)
    log("DAY 2 - DATA CLEANING REPORT")
    log("=" * 78)

    for file_name in SOURCE_FILES:
        source = RAW_DIR / file_name
        if not source.exists():
            raise FileNotFoundError(f"Missing raw dataset: {source}")
        raw = pd.read_csv(source, low_memory=False)
        log(f"\n{file_name}: {len(raw):,} rows x {len(raw.columns)} columns (source)")
        cleaned = clean_file(file_name, raw)
        output_name = OUTPUT_NAMES[file_name]
        cleaned.to_csv(PROCESSED_DIR / output_name, index=False)
        log(f"  -> written to data/processed/{output_name} "
            f"({len(cleaned):,} rows x {len(cleaned.columns)} columns)")

    log("\n" + "=" * 78)
    log("Cleaning complete. 10 cleaned CSVs written to data/processed/.")
    REPORT_PATH.write_text("\n".join(_log_lines) + "\n", encoding="utf-8")
    print(f"\nFull cleaning report saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
