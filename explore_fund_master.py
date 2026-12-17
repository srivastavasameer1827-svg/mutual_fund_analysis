"""Day 1 - Phase 6: explore fund_master.csv and the AMFI code structure.

Prints and saves (to reports/) the distinct fund houses, categories,
sub-categories and risk grades, plus a short analysis of how AMFI scheme
codes are structured.
"""

from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
FUND_MASTER = BASE_DIR / "data" / "raw" / "01_fund_master.csv"
REPORT_PATH = BASE_DIR / "reports" / "fund_master_exploration.txt"


def main() -> None:
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def emit(line: str = "") -> None:
        lines.append(line)
        print(line)

    df = pd.read_csv(FUND_MASTER, dtype={"amfi_code": str})
    emit(f"fund_master shape: {df.shape[0]} rows x {df.shape[1]} columns")
    emit(f"columns: {', '.join(df.columns)}")

    emit("\n" + "=" * 70)
    emit("DISTINCT VALUES")
    emit("=" * 70)
    for col in ("fund_house", "category", "sub_category", "plan", "risk_category", "sebi_category_code"):
        values = df[col].dropna().unique()
        emit(f"\n{col}: {len(values)} unique")
        emit("  " + ", ".join(sorted(map(str, values))))

    emit("\n" + "=" * 70)
    emit("CROSS-TABS")
    emit("=" * 70)
    emit("\ncategory x sub_category:")
    emit(pd.crosstab(df["category"], df["sub_category"]).to_string())
    emit("\nfund_house x plan:")
    emit(pd.crosstab(df["fund_house"], df["plan"]).to_string())
    emit("\nrisk_category counts:")
    emit(df["risk_category"].value_counts().to_string())

    emit("\n" + "=" * 70)
    emit("AMFI SCHEME CODE STRUCTURE")
    emit("=" * 70)
    codes = df["amfi_code"].dropna()
    emit(f"all codes numeric: {codes.str.fullmatch(r'[0-9]+').all()}")
    emit(f"code lengths: {codes.str.len().value_counts().to_dict()}")
    emit(f"unique codes: {codes.nunique()} of {len(codes)} rows")
    emit(f"code range: {codes.astype(int).min()} - {codes.astype(int).max()}")

    ranges = (
        df.assign(code_int=df["amfi_code"].astype(int))
        .groupby("fund_house")["code_int"]
        .agg(["min", "max", "count"])
        .rename(columns={"min": "min_code", "max": "max_code", "count": "schemes"})
    )
    emit("\ncode ranges per fund house (ranges overlap -> codes are not grouped by house):")
    emit(ranges.to_string())

    base = df["scheme_name"].str.replace(
        r"\s*-\s*(Regular|Direct)\s+Plan\s*-\s*Growth", "", regex=True
    )
    pairs = df.assign(base=base).groupby("base")["amfi_code"].apply(list)
    two_code_pairs = [v for v in pairs if len(v) == 2]
    gaps = [abs(int(v[0]) - int(v[1])) for v in two_code_pairs]
    consecutive = sum(1 for g in gaps if g == 1)
    emit(
        f"\nschemes with both a Regular and a Direct variant: {len(two_code_pairs)}; "
        f"variants with consecutive codes (gap=1): {consecutive}"
    )
    emit("example pairs (base scheme -> [regular, direct]):")
    for name, codes_pair in list(pairs[pairs.map(len) == 2].items())[:5]:
        emit(f"  {name}: {sorted(codes_pair, key=int)}")

    emit("\nInterpretation:")
    emit("  AMFI assigns each scheme a unique numeric code (here 6 digits). The code")
    emit("  is an identifier, not an encoded description: it does not contain the fund")
    emit("  house, category or risk grade. Codes are allocated as schemes are registered,")
    emit("  so a Regular and its matching Direct plan are often (but not always)")
    emit("  consecutive numbers. Always join datasets on this code, never on the name.")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nFull exploration saved to: {REPORT_PATH}")


if __name__ == "__main__":
    main()
