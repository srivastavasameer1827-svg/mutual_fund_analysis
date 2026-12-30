"""Simple risk-appetite fund recommender.

Ranks funds by annualized Sharpe ratio within the risk grades matching a
requested appetite (Low / Moderate / High), using the analytics outputs in
fund_scorecard.csv and processed master/performance tables.

Usage:
    python recommender.py --risk Moderate
    python recommender.py --risk Low --top 3
    python recommender.py --risk all
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "processed"

# Appetite -> accepted SEBI risk_grade values
RISK_GRADE_MAP = {
    "Low": ["Low"],
    "Moderate": ["Moderate", "Moderately High"],
    "High": ["High", "Very High"],
}


def load_universe() -> pd.DataFrame:
    master = pd.read_csv(DATA / "fund_master.csv")
    perf = pd.read_csv(DATA / "scheme_performance.csv")[["amfi_code", "risk_grade"]]
    scorecard = pd.read_csv(ROOT / "fund_scorecard.csv")[
        ["amfi_code", "sharpe_ratio", "sortino_ratio", "cagr_3yr", "max_drawdown", "score"]
    ]
    df = master.merge(perf, on="amfi_code", how="inner").merge(scorecard, on="amfi_code", how="inner")
    return df


def recommend(risk_appetite: str, top_n: int = 3, universe: pd.DataFrame | None = None) -> pd.DataFrame:
    """Return the top `top_n` funds by Sharpe ratio for the given risk appetite."""
    key = risk_appetite.strip().title()
    if key not in RISK_GRADE_MAP:
        raise ValueError(f"Unknown risk appetite {risk_appetite!r}; choose from {list(RISK_GRADE_MAP)}")

    df = load_universe() if universe is None else universe
    pool = df[df["risk_grade"].isin(RISK_GRADE_MAP[key])].copy()
    if pool.empty:
        raise ValueError(f"No funds found for risk appetite {key!r}")

    pool = pool.sort_values("sharpe_ratio", ascending=False).head(top_n).reset_index(drop=True)
    pool.insert(0, "rank", range(1, len(pool) + 1))
    pool.insert(0, "risk_appetite", key)
    return pool[
        ["risk_appetite", "rank", "amfi_code", "scheme_name", "fund_house",
         "category", "sub_category", "risk_grade", "sharpe_ratio", "sortino_ratio",
         "cagr_3yr", "max_drawdown", "expense_ratio_pct", "score"]
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Recommend top mutual funds by Sharpe ratio for a risk appetite.")
    parser.add_argument("--risk", default="Moderate", choices=[*RISK_GRADE_MAP, "all"],
                        help="Risk appetite (default: Moderate); 'all' prints tables for all three.")
    parser.add_argument("--top", type=int, default=3, help="Number of funds to recommend (default: 3).")
    args = parser.parse_args()

    risks = list(RISK_GRADE_MAP) if args.risk == "all" else [args.risk]
    for risk in risks:
        recs = recommend(risk, top_n=args.top)
        grades = ", ".join(RISK_GRADE_MAP[risk])
        print(f"\n=== {risk} risk appetite  |  risk_grade in [{grades}]  |  ranked by Sharpe ratio ===")
        out = recs.copy()
        for col, fmt in [("sharpe_ratio", "{:.3f}"), ("sortino_ratio", "{:.3f}"),
                         ("cagr_3yr", "{:.2%}"), ("max_drawdown", "{:.2%}"),
                         ("expense_ratio_pct", "{:.2f}"), ("score", "{:.2f}")]:
            out[col] = [fmt.format(v) for v in out[col]]
        print(out[["rank", "amfi_code", "scheme_name", "risk_grade", "sharpe_ratio",
                   "sortino_ratio", "cagr_3yr", "max_drawdown", "expense_ratio_pct", "score"]]
              .to_string(index=False))


if __name__ == "__main__":
    main()
