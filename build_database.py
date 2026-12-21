"""Day 2 - Phase 2: build bluestock_mf.db, load cleaned data, verify counts.

* Creates the star schema from ``sql/schema.sql`` with sqlite3.executescript().
* Loads all 10 cleaned CSVs into ``stg_*`` staging tables using
  ``SQLAlchemy create_engine`` + ``DataFrame.to_sql``.
* Populates dim_fund, dim_date and the five fact tables with ``to_sql``.
* Verifies that every loaded table has the same row count as its source CSV.
* Executes the 10 queries in ``sql/queries.sql`` and saves their results.

Run with:  python build_database.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, event, text

from data_cleaning import OUTPUT_NAMES

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
DB_PATH = BASE_DIR / "data" / "bluestock_mf.db"
SCHEMA_PATH = BASE_DIR / "sql" / "schema.sql"
QUERIES_PATH = BASE_DIR / "sql" / "queries.sql"
REPORT_DIR = BASE_DIR / "reports"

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

STAGING_TABLES = {
    "01_fund_master.csv": "stg_fund_master",
    "02_nav_history.csv": "stg_nav_history",
    "03_aum_by_fund_house.csv": "stg_aum_by_fund_house",
    "04_monthly_sip_inflows.csv": "stg_monthly_sip_inflows",
    "05_category_inflows.csv": "stg_category_inflows",
    "06_industry_folio_count.csv": "stg_industry_folio_count",
    "07_scheme_performance.csv": "stg_scheme_performance",
    "08_investor_transactions.csv": "stg_investor_transactions",
    "09_portfolio_holdings.csv": "stg_portfolio_holdings",
    "10_benchmark_indices.csv": "stg_benchmark_indices",
}

STAR_MAPPINGS = [
    ("dim_fund", "01_fund_master.csv"),
    ("fact_nav", "02_nav_history.csv"),
    ("fact_aum", "03_aum_by_fund_house.csv"),
    ("fact_performance", "07_scheme_performance.csv"),
    ("fact_transactions", "08_investor_transactions.csv"),
]

DIM_FUND_COLUMNS = [
    "amfi_code", "fund_house", "scheme_name", "category", "sub_category", "plan",
    "launch_date", "benchmark", "expense_ratio_pct", "exit_load_pct",
    "min_sip_amount", "min_lumpsum_amount", "fund_manager", "risk_category",
    "sebi_category_code",
]
TX_COLUMNS = [
    "investor_id", "transaction_type", "amount_inr", "state", "city", "city_tier",
    "age_group", "gender", "annual_income_lakh", "payment_mode", "kyc_status",
]
PERF_COLUMNS = [
    "scheme_name", "fund_house", "category", "plan", "return_1yr_pct",
    "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct", "alpha", "beta",
    "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct", "max_drawdown_pct",
    "aum_crore", "expense_ratio_pct", "morningstar_rating", "risk_grade",
]

_lines: list[str] = []


def log(message: str = "") -> None:
    _lines.append(message)
    print(message)


def make_engine():
    """SQLAlchemy engine with SQLite foreign-key enforcement enabled."""
    engine = create_engine(f"sqlite:///{DB_PATH}")

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.close()

    return engine


def table_count(engine, table: str) -> int:
    with engine.connect() as conn:
        return int(conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar_one())


def build_dim_date(cleaned: dict[str, pd.DataFrame], snapshot_date: str) -> pd.DataFrame:
    """Conformed date dimension from every date column used by the star schema."""
    date_sources = [
        (cleaned["01_fund_master.csv"], "launch_date"),
        (cleaned["02_nav_history.csv"], "date"),
        (cleaned["03_aum_by_fund_house.csv"], "date"),
        (cleaned["08_investor_transactions.csv"], "transaction_date"),
        (cleaned["09_portfolio_holdings.csv"], "portfolio_date"),
        (cleaned["10_benchmark_indices.csv"], "date"),
    ]
    dates: set[str] = set()
    for frame, col in date_sources:
        parsed = pd.to_datetime(frame[col], errors="coerce")
        dates.update(parsed.dropna().dt.strftime("%Y-%m-%d"))
    dates.add(snapshot_date)

    dim = pd.DataFrame({"full_date": sorted(dates)})
    dt = pd.to_datetime(dim["full_date"])
    dim["date_key"] = dt.dt.strftime("%Y%m%d").astype(int)
    dim["year"] = dt.dt.year.astype(int)
    dim["quarter"] = dt.dt.quarter.astype(int)
    dim["month"] = dt.dt.month.astype(int)
    dim["month_name"] = dt.dt.month_name()
    dim["day"] = dt.dt.day.astype(int)
    dim["day_of_week"] = dt.dt.dayofweek.astype(int)  # 0 = Monday
    dim["day_name"] = dt.dt.day_name()
    dim["is_weekend"] = (dt.dt.dayofweek >= 5).astype(int)
    dim["year_month"] = dt.dt.strftime("%Y-%m")
    return dim[
        [
            "date_key", "full_date", "year", "quarter", "month", "month_name",
            "day", "day_of_week", "day_name", "is_weekend", "year_month",
        ]
    ]


def main() -> None:
    _lines.clear()
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    log("=" * 78)
    log("DAY 2 - DATABASE LOAD & VERIFICATION REPORT")
    log("=" * 78)

    cleaned = {
        name: pd.read_csv(PROCESSED_DIR / OUTPUT_NAMES[name], low_memory=False)
        for name in SOURCE_FILES
    }
    source_counts = {
        name: len(pd.read_csv(RAW_DIR / name, low_memory=False))
        for name in SOURCE_FILES
    }

    if DB_PATH.exists():
        DB_PATH.unlink()

    # 1. Create the constrained schema (sqlite3 executescript handles multiple statements).
    with sqlite3.connect(DB_PATH) as raw_conn:
        raw_conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    log(f"\nSchema created from {SCHEMA_PATH.relative_to(BASE_DIR)}")

    engine = make_engine()

    # 2. Load every cleaned CSV into its staging table with to_sql().
    log("\nStaging loads (SQLAlchemy create_engine + DataFrame.to_sql):")
    for name, table in STAGING_TABLES.items():
        cleaned[name].to_sql(table, engine, if_exists="replace", index=False)
        log(f"  {name:32s} -> {table:28s} ({len(cleaned[name]):,} rows)")

    # 3. Build the conformed date dimension and surrogate-key maps.
    nav = cleaned["02_nav_history.csv"]
    snapshot_date = str(pd.to_datetime(nav["date"]).max().date())
    dim_date = build_dim_date(cleaned, snapshot_date)
    dim_date.to_sql("dim_date", engine, if_exists="append", index=False)

    fund = cleaned["01_fund_master.csv"]
    fund[list(DIM_FUND_COLUMNS)].to_sql("dim_fund", engine, if_exists="append", index=False)

    fund_keys = pd.read_sql_query("SELECT amfi_code, fund_key FROM dim_fund", engine)
    fund_map = dict(zip(fund_keys["amfi_code"], fund_keys["fund_key"]))
    date_keys = pd.read_sql_query("SELECT full_date, date_key FROM dim_date", engine)
    date_map = dict(zip(date_keys["full_date"], date_keys["date_key"]))
    snapshot_key = date_map[snapshot_date]
    log(f"\nDimensions loaded: dim_fund={len(fund):,}, dim_date={len(dim_date):,} "
        f"(snapshot date {snapshot_date})")

    # 4. Populate fact tables with to_sql() (append into the constrained tables).
    fact_nav = nav.copy()
    fact_nav["fund_key"] = fact_nav["amfi_code"].map(fund_map).astype(int)
    fact_nav["date_key"] = fact_nav["date"].map(date_map).astype(int)
    fact_nav[["fund_key", "date_key", "nav"]].to_sql(
        "fact_nav", engine, if_exists="append", index=False
    )

    tx = cleaned["08_investor_transactions.csv"]
    fact_tx = tx[["amfi_code", "transaction_date"] + TX_COLUMNS].copy()
    fact_tx["fund_key"] = fact_tx["amfi_code"].map(fund_map).astype(int)
    fact_tx["date_key"] = fact_tx["transaction_date"].map(date_map).astype(int)
    fact_tx[["fund_key", "date_key"] + TX_COLUMNS].to_sql(
        "fact_transactions", engine, if_exists="append", index=False
    )

    perf = cleaned["07_scheme_performance.csv"]
    fact_perf = perf[["amfi_code"] + PERF_COLUMNS].copy()
    fact_perf["fund_key"] = fact_perf["amfi_code"].map(fund_map).astype(int)
    fact_perf["snapshot_date_key"] = snapshot_key
    fact_perf[["fund_key", "snapshot_date_key"] + PERF_COLUMNS].to_sql(
        "fact_performance", engine, if_exists="append", index=False
    )

    aum = cleaned["03_aum_by_fund_house.csv"]
    fact_aum = aum.copy()
    fact_aum["date_key"] = fact_aum["date"].map(date_map).astype(int)
    fact_aum[["date_key", "fund_house", "aum_lakh_crore", "aum_crore", "num_schemes"]].to_sql(
        "fact_aum", engine, if_exists="append", index=False
    )
    log("Fact tables loaded: fact_nav, fact_transactions, fact_performance, fact_aum")

    # 5. Verify row counts against the source CSVs.
    log("\nRow-count verification (source CSV vs SQLite):")
    failures = 0
    for name, table in STAGING_TABLES.items():
        src, db = source_counts[name], table_count(engine, table)
        ok = src == db
        failures += int(not ok)
        log(f"  {'PASS' if ok else 'FAIL'}  {name:32s} src={src:>7,}  {table}={db:>7,}")

    log("\nStar-schema row counts:")
    for table, name in STAR_MAPPINGS:
        src, db = source_counts[name], table_count(engine, table)
        ok = src == db
        failures += int(not ok)
        log(f"  {'PASS' if ok else 'FAIL'}  {name:32s} src={src:>7,}  {table}={db:>7,}")
    log(f"  INFO  {'dim_date':32s} {'':>7s}  dim_date={len(dim_date):>7,}")

    with engine.connect() as conn:
        fk_violations = conn.execute(text("PRAGMA foreign_key_check")).all()
    log(f"\nForeign-key integrity: {len(fk_violations)} violation(s)")

    # 6. Execute the analytical queries and persist the results.
    log("\n" + "=" * 78)
    log("ANALYTICAL QUERY RESULTS")
    log("=" * 78)
    statements = []
    for chunk in QUERIES_PATH.read_text(encoding="utf-8").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        code_lines = [
            line for line in chunk.splitlines()
            if line.strip() and not line.strip().startswith("--")
        ]
        if code_lines:  # skip comment-only blocks (e.g. the file header)
            statements.append(chunk)
    for i, statement in enumerate(statements, 1):
        title = next(
            (line.lstrip("- ").strip() for line in statement.splitlines()
             if line.strip().startswith("-- QUERY")),
            f"Query {i}",
        )
        result = pd.read_sql_query(statement, engine)
        log(f"\n{title}  ({len(result):,} rows)")
        log(result.head(10).to_string(index=False))

    log("\n" + "=" * 78)
    log(f"Verification: {'ALL CHECKS PASSED' if failures == 0 else f'{failures} CHECK(S) FAILED'}")
    log(f"Database written to: {DB_PATH}")

    report = REPORT_DIR / "db_load_report.txt"
    report.write_text("\n".join(_lines) + "\n", encoding="utf-8")
    results_path = REPORT_DIR / "query_results.txt"
    query_lines = _lines[_lines.index("ANALYTICAL QUERY RESULTS") - 1:]
    results_path.write_text("\n".join(query_lines) + "\n", encoding="utf-8")
    print(f"\nLoad report saved to: {report}")
    print(f"Query results saved to: {results_path}")

    if failures:
        raise RuntimeError(f"{failures} row-count check(s) failed - see {report}")


if __name__ == "__main__":
    main()
