"""Day 1 - Phases 4 and 5: fetch live NAV history from mfapi.in.

Fetches six schemes by AMFI code:
  * 125497 - labelled "HDFC Top 100 Direct" in the task brief
             (the API actually returns SBI Small Cap Fund - Direct - Growth)
  * 119551 - SBI Bluechip
  * 120503 - ICICI Bluechip
  * 118632 - Nippon Large Cap
  * 119092 - Axis Bluechip
  * 120841 - Kotak Bluechip

Each response is parsed and saved as a raw CSV in data/raw/, and all six are
also combined into a single file for later analysis.
"""

import time
from pathlib import Path

import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
API_URL = "https://api.mfapi.in/mf/{code}"
TIMEOUT = 30
RETRIES = 3

SCHEMES = {
    "125497": "HDFC Top 100 Direct (task label)",
    "119551": "SBI Bluechip",
    "120503": "ICICI Bluechip",
    "118632": "Nippon Large Cap",
    "119092": "Axis Bluechip",
    "120841": "Kotak Bluechip",
}


def fetch_scheme(code: str, session: requests.Session) -> dict | None:
    """Return the parsed JSON for one scheme, or None if all attempts fail."""
    for attempt in range(1, RETRIES + 1):
        try:
            response = session.get(API_URL.format(code=code), timeout=TIMEOUT)
            response.raise_for_status()
            payload = response.json()
            if payload.get("status") != "SUCCESS" or not payload.get("data"):
                raise ValueError("API returned no NAV data")
            return payload
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"  attempt {attempt}/{RETRIES} failed for {code}: {exc}")
            if attempt < RETRIES:
                time.sleep(1)
    return None


def to_frame(code: str, payload: dict) -> pd.DataFrame:
    """Turn one API payload into a tidy DataFrame."""
    meta = payload.get("meta", {})
    df = pd.DataFrame(payload["data"])
    df.insert(0, "amfi_code", int(code))
    df.insert(1, "scheme_name", meta.get("scheme_name"))
    df.insert(2, "fund_house", meta.get("fund_house"))
    df.insert(3, "scheme_category", meta.get("scheme_category"))
    return df[["amfi_code", "scheme_name", "fund_house", "scheme_category", "date", "nav"]]


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []
    failures: list[str] = []

    with requests.Session() as session:
        session.headers.update({"User-Agent": "mf-analysis-internship/1.0"})
        for code, label in SCHEMES.items():
            print(f"\nFetching {code} ({label}) ...")
            payload = fetch_scheme(code, session)
            if payload is None:
                failures.append(code)
                continue

            df = to_frame(code, payload)
            out = RAW_DIR / f"live_nav_{code}.csv"
            df.to_csv(out, index=False)
            frames.append(df)

            meta = payload.get("meta", {})
            print(f"  API name: {meta.get('scheme_name')}")
            print(f"  rows: {len(df):,}  |  latest: {df.iloc[0]['date']} = {df.iloc[0]['nav']}")
            print(f"  saved: {out}")

    if frames:
        combined = pd.concat(frames, ignore_index=True)
        combined_path = RAW_DIR / "live_nav_all_schemes.csv"
        combined.to_csv(combined_path, index=False)
        print(f"\nCombined {len(frames)} schemes, {len(combined):,} rows -> {combined_path}")

    if failures:
        print(f"\nFAILED scheme codes: {failures}")
    else:
        print("\nAll 6 schemes fetched successfully.")


if __name__ == "__main__":
    main()
