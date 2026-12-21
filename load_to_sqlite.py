"""Day 2 - Phase 13/14: create the SQLite star schema and load cleaned data.

Uses SQLAlchemy create_engine + DataFrame.to_sql(), then verifies that every
table's row count matches the cleaned CSV it came from. dim_date is derived
from all date/month columns in the cleaned data.
"""

from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

BASE_DIR = Path(__file__).resolve().parent
PROCESSED_DIR = BASE_DIR / "data" / "processed"
DB_PATH = BASE_DIR / "data" / "bluestock_mf.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
VERIFY_PATH = BASE_DIR / "reports" / "db_load_verification.txt"

TABLE_SOURCES = {
    "dim_fund": "fund_master.csv",
    "fact_nav": "nav_history.csv",
    "fact_transactions": "investor_transactions.csv",
    "fact_performance": "scheme_performance.csv",
    "fact_aum": "aum_by_fund_house.csv",
    "fact_sip_inflow": "monthly_sip_inflows.csv",
    "fact_category_inflow": "category_inflows.csv",
    "fact_folio_count": "industry_folio_count.csv",
    "fact_portfolio_holdings": "portfolio_holdings.csv",
    "fact_benchmark": "benchmark_indices.csv",
}


def read_csv(name: str) -> pd.DataFrame:
    return pd.read_csv(PROCESSED_DIR / name, low_memory=False)


def build_dim_date(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per calendar date, including the first day of each month."""
    values: set[str] = set()
    for name, col in (
        ("fund_master.csv", "launch_date"),
        ("nav_history.csv", "date"),
        ("aum_by_fund_house.csv", "date"),
        ("investor_transactions.csv", "transaction_date"),
        ("portfolio_holdings.csv", "portfolio_date"),
        ("benchmark_indices.csv", "date"),
    ):
        values.update(frames[name][col].dropna().astype(str))
    for name in ("monthly_sip_inflows.csv", "category_inflows.csv", "industry_folio_count.csv"):
        values.update(frames[name]["month"].dropna().astype(str) + "-01")

    dates = pd.to_datetime(pd.Series(sorted(values)), format="mixed")
    return pd.DataFrame(
        {
            "date": dates.dt.strftime("%Y-%m-%d"),
            "year": dates.dt.year,
            "month": dates.dt.strftime("%Y-%m"),
            "month_name": dates.dt.strftime("%B"),
            "day": dates.dt.day,
            "quarter": dates.dt.quarter,
            "day_of_week": dates.dt.strftime("%A"),
            "is_weekend": (dates.dt.weekday >= 5).astype(int),
        }
    )


def table_rows(engine: Engine, table: str) -> int:
    with engine.connect() as conn:
        return int(conn.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar_one())


def main() -> None:
    if DB_PATH.exists():
        DB_PATH.unlink()

    engine = create_engine(f"sqlite:///{DB_PATH.resolve().as_posix()}")
    frames = {name: read_csv(name) for name in set(TABLE_SOURCES.values())}
    dim_date = build_dim_date(frames)

    with engine.begin() as conn:
        conn.exec_driver_sql("PRAGMA foreign_keys = ON")
    with engine.raw_connection() as raw:
        raw.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        raw.commit()

    dim_date.to_sql("dim_date", engine, if_exists="append", index=False)
    for table, source in TABLE_SOURCES.items():
        frames[source].to_sql(table, engine, if_exists="append", index=False)

    lines = ["Day 2 - SQLite load verification", "=" * 66]
    all_ok = True
    for table, source in TABLE_SOURCES.items():
        expected = len(frames[source])
        actual = table_rows(engine, table)
        ok = expected == actual
        all_ok &= ok
        line = f"{table:<26} <- {source:<30} expected {expected:>6,} | in DB {actual:>6,} | {'PASS' if ok else 'FAIL'}"
        print(line)
        lines.append(line)

    expected = len(dim_date)
    actual = table_rows(engine, "dim_date")
    line = f"{'dim_date (derived)':<26} <- {'all date/month columns':<30} expected {expected:>6,} | in DB {actual:>6,} | {'PASS' if expected == actual else 'FAIL'}"
    print(line)
    lines.append(line)

    with engine.connect() as conn:
        violations = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    line = f"Foreign key violations: {len(violations)}"
    print(line)
    lines.append(line)

    verdict = "ALL CHECKS PASSED" if all_ok and expected == actual and not violations else "CHECK FAILED"
    print(f"\n{verdict}\nDatabase: {DB_PATH}")
    lines.append(verdict)
    VERIFY_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
