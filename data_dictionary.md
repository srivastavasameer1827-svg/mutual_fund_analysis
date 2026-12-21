# Data Dictionary — bluestock_mf (Day 2)

**Scope:** the 10 cleaned CSVs in `data/processed/`, the star-schema tables in
`data/bluestock_mf.db` (DDL: `sql/schema.sql`), and the derived fields created
during cleaning/modelling.

**Conventions**

| Term | Meaning |
|---|---|
| `Crore` | 10 million (1e7) Indian rupees. |
| `Lakh` | 100,000 (1e5) Indian rupees. |
| `AMFI code` | Unique scheme identifier assigned by AMFI (natural business key). |
| ISO date | `YYYY-MM-DD`; ISO month `YYYY-MM`. |
| `date_key` | Integer `YYYYMMDD`, e.g. `20240115`. |
| `fund_key` | Surrogate integer key generated in `dim_fund`. |
| `src` | `data/raw/<file name>`; `clean` = `data/processed/<file name>`. |

---

## 1. Cleaning rules applied (audit trail: `reports/cleaning_report.txt`)

| Dataset | Rule |
|---|---|
| 02_nav_history | Parse `date` to datetime; drop unparseable dates; sort by `amfi_code, date`; remove duplicate `(amfi_code, date)` keeping last; forward-fill then back-fill missing `nav` within each fund; drop `nav <= 0` / still-missing rows; emit ISO dates. No calendar rows added, so row count is preserved. |
| 08_investor_transactions | Normalise `transaction_type` to `SIP`, `Lumpsum`, `Redemption` (unknown → `Unknown`); coerce `amount_inr` numeric and drop `<= 0`/missing; parse `transaction_date` and emit ISO; map `kyc_status` to `Verified`, `Pending`, `Not Verified`, `Rejected` (unknown → `Unknown`); remove exact duplicates. |
| 07_scheme_performance | Coerce all 10 return/risk columns to numeric; flag out-of-range returns, beta, alpha, Sharpe, std-dev, positive max drawdown, non-positive AUM, rating outside 1–5, and `expense_ratio_pct` outside 0.1–2.5; add `is_anomaly` + `anomaly_flags`. |
| All others | Strip whitespace from text, drop `Unnamed*` index columns, remove exact duplicate rows, convert date/month columns to ISO strings. |

---

## 2. Cleaned CSVs (`data/processed/`)

Cleaned files drop the `NN_` prefix from the source file name (e.g.
`data/raw/02_nav_history.csv` → `data/processed/nav_history.csv`).

### 2.1 `fund_master.csv` — 40 rows
Source: `data/raw/01_fund_master.csv` → becomes `dim_fund`.

| Column | Type | Business definition |
|---|---|---|
| `amfi_code` | INTEGER | AMFI scheme identifier; unique per scheme. Natural key. |
| `fund_house` | TEXT | Asset management company (e.g. `SBI Mutual Fund`). |
| `scheme_name` | TEXT | Full scheme name including plan/option. |
| `category` | TEXT | Broad SEBI category: Equity, Debt, Hybrid, Index/ETF, etc. |
| `sub_category` | TEXT | Narrow category, e.g. Large Cap, Mid Cap, Gilt. |
| `plan` | TEXT | `Regular` (with distributor commission) or `Direct`. |
| `launch_date` | TEXT (ISO date) | Date the scheme was launched. |
| `benchmark` | TEXT | Benchmark index name used for performance comparison. |
| `expense_ratio_pct` | REAL | Annual expense ratio as a percent of AUM. Validated range 0.1–2.5. |
| `exit_load_pct` | REAL | Exit load charged on redemption, percent. |
| `min_sip_amount` | INTEGER | Minimum SIP installment in INR. |
| `min_lumpsum_amount` | INTEGER | Minimum one-time investment in INR. |
| `fund_manager` | TEXT | Name of the scheme's fund manager. |
| `risk_category` | TEXT | Risk bucket, e.g. Moderate, Very High. |
| `sebi_category_code` | TEXT | SEBI categorical code, e.g. `EC01`. |

### 2.2 `nav_history.csv` — 46,000 rows
Source: `data/raw/02_nav_history.csv` → becomes `fact_nav`.

| Column | Type | Business definition |
|---|---|---|
| `amfi_code` | INTEGER | Scheme identifier (FK to `dim_fund.amfi_code`). |
| `date` | TEXT (ISO date) | NAV observation date; unique with `amfi_code`. |
| `nav` | REAL | Net Asset Value per unit on that date; strictly > 0. |

### 2.3 `aum_by_fund_house.csv` — 90 rows
Source: `data/raw/03_aum_by_fund_house.csv` → becomes `fact_aum`.

| Column | Type | Business definition |
|---|---|---|
| `date` | TEXT (ISO date) | Reporting date (half-yearly / quarter-end). |
| `fund_house` | TEXT | Asset management company. |
| `aum_lakh_crore` | REAL | AUM expressed in lakh-crore units. |
| `aum_crore` | INTEGER | AUM in INR crore. |
| `num_schemes` | INTEGER | Number of schemes offered by the fund house on that date. |

### 2.4 `monthly_sip_inflows.csv` — 48 rows
Source: `data/raw/04_monthly_sip_inflows.csv` → staging `stg_monthly_sip_inflows`.

| Column | Type | Business definition |
|---|---|---|
| `month` | TEXT (ISO month) | Calendar month of observation (`YYYY-MM`). |
| `sip_inflow_crore` | INTEGER | Industry-wide SIP inflow in INR crore. |
| `active_sip_accounts_crore` | REAL | Active SIP accounts in crore. |
| `new_sip_accounts_lakh` | REAL | New SIP accounts registered in lakh. |
| `sip_aum_lakh_crore` | REAL | SIP AUM in lakh-crore units. |
| `yoy_growth_pct` | REAL | Year-over-year growth in SIP inflow, percent. NULL for the first 12 months (no prior-year base). |

### 2.5 `category_inflows.csv` — 144 rows
Source: `data/raw/05_category_inflows.csv` → staging `stg_category_inflows`.

| Column | Type | Business definition |
|---|---|---|
| `month` | TEXT (ISO month) | Calendar month (`YYYY-MM`). |
| `category` | TEXT | Fund category receiving the flow. |
| `net_inflow_crore` | REAL | Net inflow into the category in INR crore (negative = outflow). |

### 2.6 `industry_folio_count.csv` — 21 rows
Source: `data/raw/06_industry_folio_count.csv` → staging `stg_industry_folio_count`.

| Column | Type | Business definition |
|---|---|---|
| `month` | TEXT (ISO month) | Observation month (`YYYY-MM`). |
| `total_folios_crore` | REAL | Total investor folios, crore. |
| `equity_folios_crore` | REAL | Equity folios, crore. |
| `debt_folios_crore` | REAL | Debt folios, crore. |
| `hybrid_folios_crore` | REAL | Hybrid folios, crore. |
| `others_folios_crore` | REAL | Other-category folios, crore. |

### 2.7 `scheme_performance.csv` — 40 rows
Source: `data/raw/07_scheme_performance.csv` → becomes `fact_performance`.

| Column | Type | Business definition |
|---|---|---|
| `amfi_code` | INTEGER | Scheme identifier (FK to `dim_fund`). |
| `scheme_name` | TEXT | Scheme name as reported in the performance file. |
| `fund_house` | TEXT | Asset management company. |
| `category` | TEXT | Scheme category. |
| `plan` | TEXT | Regular / Direct. |
| `return_1yr_pct` | REAL | 1-year trailing return, percent. Validated numeric. |
| `return_3yr_pct` | REAL | 3-year trailing annualised return, percent. Validated numeric. |
| `return_5yr_pct` | REAL | 5-year trailing annualised return, percent. Validated numeric. |
| `benchmark_3yr_pct` | REAL | 3-year benchmark return, percent. Validated numeric. |
| `alpha` | REAL | Risk-adjusted excess return vs benchmark. Validated numeric. |
| `beta` | REAL | Sensitivity to benchmark moves; anomaly if < 0 or > 3. |
| `sharpe_ratio` | REAL | Excess return per unit of total risk. |
| `sortino_ratio` | REAL | Excess return per unit of downside risk. |
| `std_dev_ann_pct` | REAL | Annualised standard deviation of returns, percent. |
| `max_drawdown_pct` | REAL | Largest peak-to-trough decline; expected negative, flagged if positive. |
| `aum_crore` | INTEGER | Scheme AUM in INR crore. |
| `expense_ratio_pct` | REAL | Annual expense ratio, percent; expected 0.1–2.5. |
| `morningstar_rating` | INTEGER | Star rating 1–5. |
| `risk_grade` | TEXT | Risk grade: Low, Moderate, Moderately High, High, Very High. |
| `is_anomaly` | INTEGER | **Derived flag** 0/1 = any anomaly rule triggered. |
| `anomaly_flags` | TEXT | **Derived** semicolon-separated list of triggered rule names; empty when clean. |

### 2.8 `investor_transactions.csv` — 32,778 rows
Source: `data/raw/08_investor_transactions.csv` → becomes `fact_transactions`.

| Column | Type | Business definition |
|---|---|---|
| `investor_id` | TEXT | Pseudonymous investor identifier. |
| `transaction_date` | TEXT (ISO date) | Date the transaction was booked. |
| `amfi_code` | INTEGER | Scheme transacted (FK to `dim_fund`). |
| `transaction_type` | TEXT | Standardised enum: `SIP`, `Lumpsum`, `Redemption`; `Unknown` if unmapped. |
| `amount_inr` | INTEGER | Transaction amount in INR; strictly > 0. |
| `state` | TEXT | Investor's Indian state. |
| `city` | TEXT | Investor's city. |
| `city_tier` | TEXT | City tier classification: `T30` / `B30` in this dataset. |
| `age_group` | TEXT | Investor age band: `18-25`, `26-35`, `36-45`, `46-55`, `56+`. |
| `gender` | TEXT | `Male` / `Female`. |
| `annual_income_lakh` | REAL | Self-reported annual income in INR lakh. |
| `payment_mode` | TEXT | `UPI`, `Net Banking`, `Cheque`, `Mandate`. |
| `kyc_status` | TEXT | Enum: `Verified`, `Pending`, `Not Verified`, `Rejected`; `Unknown` if unmapped. |

### 2.9 `portfolio_holdings.csv` — 322 rows
Source: `data/raw/09_portfolio_holdings.csv` → staging `stg_portfolio_holdings`.

| Column | Type | Business definition |
|---|---|---|
| `amfi_code` | INTEGER | Scheme whose holding is listed. |
| `stock_symbol` | TEXT | Exchange ticker of the held security. |
| `stock_name` | TEXT | Name of the held company/security. |
| `sector` | TEXT | Sector classification of the holding. |
| `weight_pct` | REAL | Weight of the holding in the scheme portfolio, percent. |
| `market_value_cr` | REAL | Market value of the holding in INR crore. |
| `current_price_inr` | REAL | Current price of the security in INR. |
| `portfolio_date` | TEXT (ISO date) | As-of date of the holdings snapshot. |

### 2.10 `benchmark_indices.csv` — 8,050 rows
Source: `data/raw/10_benchmark_indices.csv` → staging `stg_benchmark_indices`.

| Column | Type | Business definition |
|---|---|---|
| `date` | TEXT (ISO date) | Trading date. |
| `index_name` | TEXT | Benchmark index name, e.g. `NIFTY50`. |
| `close_value` | REAL | Closing index value on that date. |

---

## 3. Star-schema tables (`data/bluestock_mf.db`, DDL `sql/schema.sql`)

Grain: `dim_fund` = 1 row/scheme; `dim_date` = 1 row/day; `fact_nav` = 1 row/fund/day;
`fact_transactions` = 1 row/transaction; `fact_performance` = 1 row/fund/snapshot;
`fact_aum` = 1 row/fund-house/reporting-date.

### 3.1 `dim_fund` (40 rows)
PK `fund_key`; `amfi_code` UNIQUE. Source: cleaned `01_fund_master.csv`.

| Column | Type | Key | Business definition |
|---|---|---|---|
| `fund_key` | INTEGER | **PK** | Surrogate key auto-assigned on load. |
| `amfi_code` | INTEGER | UNIQUE | Natural AMFI scheme code. |
| `fund_house`, `scheme_name`, `category`, `sub_category`, `plan`, `launch_date`, `benchmark`, `expense_ratio_pct`, `exit_load_pct`, `min_sip_amount`, `min_lumpsum_amount`, `fund_manager`, `risk_category`, `sebi_category_code` | TEXT / REAL / INTEGER | — | Same definitions as §2.1. |

### 3.2 `dim_date` (1,331 rows)
PK `date_key`. Derived from all date columns used by the facts plus the performance
snapshot date. Conformed across every fact table.

| Column | Type | Key | Business definition |
|---|---|---|---|
| `date_key` | INTEGER | **PK** | `YYYYMMDD` integer. |
| `full_date` | TEXT | UNIQUE | ISO calendar date. |
| `year` | INTEGER | — | Calendar year. |
| `quarter` | INTEGER | — | Quarter 1–4. |
| `month` | INTEGER | — | Month 1–12. |
| `month_name` | TEXT | — | Full month name. |
| `day` | INTEGER | — | Day of month. |
| `day_of_week` | INTEGER | — | 0 = Monday … 6 = Sunday. |
| `day_name` | TEXT | — | Full weekday name. |
| `is_weekend` | INTEGER | — | 1 when day_of_week ≥ 5, else 0. |
| `year_month` | TEXT | — | `YYYY-MM` convenience key for monthly grouping. |

### 3.3 `fact_nav` (46,000 rows)
PK `nav_id`; FKs `fund_key → dim_fund`, `date_key → dim_date`; UNIQUE(`fund_key`,`date_key`).
Source: cleaned `02_nav_history.csv` (46,000 rows).

| Column | Type | Key | Business definition |
|---|---|---|---|
| `nav_id` | INTEGER | **PK** | Surrogate transaction-key for the fact row. |
| `fund_key` | INTEGER | FK | Resolved from `amfi_code` via `dim_fund`. |
| `date_key` | INTEGER | FK | Resolved from `date` via `dim_date`. |
| `nav` | REAL | — | NAV per unit; `CHECK (nav > 0)`. |

### 3.4 `fact_transactions` (32,778 rows)
PK `transaction_id`; FKs `fund_key`, `date_key`. Source: cleaned `08_investor_transactions.csv`.

| Column | Type | Key | Business definition |
|---|---|---|---|
| `transaction_id` | INTEGER | **PK** | Surrogate key for the fact row. |
| `fund_key` | INTEGER | FK | Scheme transacted. |
| `date_key` | INTEGER | FK | Booking date. |
| `investor_id` | TEXT | — | Pseudonymous investor ID. |
| `transaction_type` | TEXT | — | Enum with CHECK: `SIP`, `Lumpsum`, `Redemption`, `Unknown`. |
| `amount_inr` | REAL | — | Amount in INR; `CHECK (amount_inr > 0)`. |
| `state`, `city`, `city_tier`, `age_group`, `gender`, `annual_income_lakh`, `payment_mode`, `kyc_status` | TEXT / REAL | — | Same definitions as §2.8; `kyc_status` has a CHECK over the five valid enum values. |

### 3.5 `fact_performance` (40 rows)
PK `performance_id`; FKs `fund_key`, `snapshot_date_key`. Source: cleaned
`07_scheme_performance.csv`; the derived/`Unknown` cleaning columns are excluded.

| Column | Type | Key | Business definition |
|---|---|---|---|
| `performance_id` | INTEGER | **PK** | Surrogate key for the fact row. |
| `fund_key` | INTEGER | FK | Scheme measured. |
| `snapshot_date_key` | INTEGER | FK | As-of date for the snapshot, derived as MAX NAV date (`2026-05-29`). |
| `scheme_name`, `fund_house`, `category`, `plan` | TEXT | — | Descriptive attributes as supplied by the performance file. |
| `return_1yr_pct`, `return_3yr_pct`, `return_5yr_pct`, `benchmark_3yr_pct`, `alpha`, `beta`, `sharpe_ratio`, `sortino_ratio`, `std_dev_ann_pct`, `max_drawdown_pct`, `aum_crore`, `expense_ratio_pct`, `morningstar_rating`, `risk_grade` | REAL / INTEGER / TEXT | — | Same definitions as §2.7. |

### 3.6 `fact_aum` (90 rows)
PK `aum_id`; FK `date_key`; UNIQUE(`date_key`,`fund_house`). Source: cleaned
`03_aum_by_fund_house.csv` (90 rows).

| Column | Type | Key | Business definition |
|---|---|---|---|
| `aum_id` | INTEGER | **PK** | Surrogate key for the fact row. |
| `date_key` | INTEGER | FK | Reporting date. |
| `fund_house` | TEXT | — | Asset management company. |
| `aum_lakh_crore` | REAL | — | AUM in lakh-crore units. |
| `aum_crore` | INTEGER | — | AUM in INR crore. |
| `num_schemes` | INTEGER | — | Number of schemes at the reporting date. |

### 3.7 Staging tables (`stg_*`)
All 10 cleaned CSVs are also loaded verbatim into `stg_fund_master`,
`stg_nav_history`, `stg_aum_by_fund_house`, `stg_monthly_sip_inflows`,
`stg_category_inflows`, `stg_industry_folio_count`, `stg_scheme_performance`,
`stg_investor_transactions`, `stg_portfolio_holdings`, `stg_benchmark_indices`.
Their columns and definitions are identical to §2; they exist so that all 10
cleaned datasets are queryable and their row counts can be verified against the
source CSVs.

---

## 4. Validation & lineage summary

| Check | Result |
|---|---|
| Cleaned row count = source row count (all 10 CSVs) | PASS |
| `stg_*` row count = source row count (all 10) | PASS |
| `dim_fund` = 40 = `01_fund_master.csv` | PASS |
| `fact_nav` = 46,000 = `02_nav_history.csv` | PASS |
| `fact_aum` = 90 = `03_aum_by_fund_house.csv` | PASS |
| `fact_performance` = 40 = `07_scheme_performance.csv` | PASS |
| `fact_transactions` = 32,778 = `08_investor_transactions.csv` | PASS |
| `PRAGMA foreign_key_check` | 0 violations |
| NAV positivity / transaction amount positivity / enum conformance | Enforced by CHECK constraints |

Full evidence: `reports/cleaning_report.txt`, `reports/db_load_report.txt`,
`reports/query_results.txt`.

**Scripts:** `data_cleaning.py` (cleaning), `build_database.py` (schema + load +
verification + queries), `run.py` (runs both in order).
