"""Day 1 - Phase 7: validate AMFI codes and write the data quality summary.

Core check: every amfi_code in fund_master must also appear in nav_history.
Additional checks cover duplicates, date parsing, NAV sanity and coverage of
amfi_code in the other datasets. The known mismatch between the task's scheme
labels and the live mfapi.in responses is recorded at the end.
"""

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
REPORT_PATH = BASE_DIR / "reports" / "data_quality_summary.txt"

LIVE_CODES = ["125497", "119551", "120503", "118632", "119092", "120841"]


def load(name: str) -> pd.DataFrame:
    return pd.read_csv(RAW_DIR / name, low_memory=False)


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def emit(line: str = "") -> None:
        lines.append(line)
        print(line)

    master = load("01_fund_master.csv")
    nav = load("02_nav_history.csv")

    emit("=" * 72)
    emit("DATA QUALITY SUMMARY - Day 1")
    emit("=" * 72)

    emit("\n1. AMFI CODE VALIDATION: fund_master -> nav_history")
    emit("-" * 72)
    master_codes = set(master["amfi_code"].dropna().astype(int))
    nav_codes = set(nav["amfi_code"].dropna().astype(int))
    missing = sorted(master_codes - nav_codes)
    extra = sorted(nav_codes - master_codes)

    emit(f"fund_master codes: {len(master_codes)} unique")
    emit(f"nav_history codes: {len(nav_codes)} unique")
    emit(f"fund_master codes found in nav_history: {len(master_codes) - len(missing)}/{len(master_codes)}")
    emit(f"missing from nav_history: {missing if missing else 'none'}")
    emit(f"nav_history codes not in fund_master: {extra if extra else 'none'}")
    emit(f"VERDICT: {'PASS - every fund_master code has NAV history' if not missing else 'FAIL - see missing codes above'}")

    emit("\n2. NAV HISTORY INTEGRITY")
    emit("-" * 72)
    per_code = nav.groupby("amfi_code").size()
    emit(f"total NAV rows: {len(nav):,}")
    emit(f"rows per code: min {per_code.min():,}, max {per_code.max():,}, mean {per_code.mean():,.0f}")
    parsed = pd.to_datetime(nav["date"], format="%Y-%m-%d", errors="coerce")
    emit(f"unparseable dates: {int(parsed.isna().sum())}")
    emit(f"date range: {parsed.min().date()} to {parsed.max().date()}")
    dupes = int(nav.duplicated(subset=["amfi_code", "date"]).sum())
    emit(f"duplicate (amfi_code, date) pairs: {dupes}")
    emit(f"missing NAV values: {int(nav['nav'].isna().sum())}")
    emit(f"non-positive NAV values: {int((pd.to_numeric(nav['nav'], errors='coerce') <= 0).sum())}")

    emit("\n3. AMFI CODE COVERAGE IN OTHER FILES")
    emit("-" * 72)
    for name in (
        "07_scheme_performance.csv",
        "08_investor_transactions.csv",
        "09_portfolio_holdings.csv",
        "live_nav_all_schemes.csv",
    ):
        df = load(name)
        codes = set(df["amfi_code"].dropna().astype(int))
        unknown = sorted(codes - master_codes)
        emit(
            f"{name}: {len(codes)} unique codes, {len(codes & master_codes)} in fund_master, "
            f"{len(unknown)} unknown -> {unknown[:10]}{' ...' if len(unknown) > 10 else ''}"
        )

    emit("\n4. KNOWN ISSUES FROM PHASES 3-5")
    emit("-" * 72)
    emit("- monthly_sip_inflows.yoy_growth_pct: 12/48 values missing (first year, expected).")
    emit("- fund_master.min_sip_amount and portfolio_holdings.portfolio_date are constant.")
    emit("- date/period columns load as text and need conversion before time-series work.")
    emit("- provided CSVs appear to be sample data: their AMFI codes do not match the")
    emit("  schemes returned by the live mfapi.in API for the same codes.")

    emit("\n5. LIVE API CODE LABEL CHECK (as fetched in Phases 4-5)")
    emit("-" * 72)
    emit(f"{'code':<8} {'fund_master scheme':<52} {'mfapi.in scheme'}")
    for code in LIVE_CODES:
        live = load(f"live_nav_{code}.csv")
        api_name = str(live["scheme_name"].iloc[0])
        master_name = str(master.loc[master["amfi_code"] == int(code), "scheme_name"].iloc[0])
        emit(f"{code:<8} {master_name[:50]:<52} {api_name}")
    emit("\nOnly 118632 broadly agrees (plan differs); the other five codes resolve to")
    emit("different schemes on the live API. Files were kept as fetched, per instruction.")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nFull summary saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
