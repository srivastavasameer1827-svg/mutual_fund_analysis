# Data Dictionary — Mutual Fund Analysis, Day 2

**Scope:** the 10 cleaned CSVs in `data/processed/`, the SQLite tables in `data/bluestock_mf.db` (DDL: `schema.sql`), and the fields derived during cleaning.

**Conventions**

| Term | Meaning |
|---|---|
| Crore | 10,000,000 Indian rupees |
| Lakh | 100,000 Indian rupees |
| AMFI code | Unique numeric scheme identifier assigned by AMFI (business key) |
| ISO date | `YYYY-MM-DD` stored as TEXT; ISO month is `YYYY-MM` |
| Direct / Regular | Plan type; Direct has no distributor commission, Regular does |
| Source | `data/raw/<NN_source.csv>`; cleaned copy is `data/processed/<name>.csv` |
| Flag field | Text column listing validation issues (`;`-separated); empty means clean |

**Cleaning policy:** types and date formats are standardised, exact duplicate rows are removed, and anomalies are *flagged, not deleted*. Row counts equal the source CSVs. No synthetic calendar rows were added.

---

## 1. Cleaned datasets

### 1.1 `fund_master.csv` — 40 rows
Source: `data/raw/01_fund_master.csv` → database table `dim_fund`.

| Column | Type | Business definition |
|---|---|---|
| amfi_code | INTEGER | Primary key; AMFI scheme identifier |
| fund_house | TEXT | Asset management company that manages the scheme |
| scheme_name | TEXT | Full scheme name including plan and option |
| category | TEXT | Broad asset class: Equity or Debt |
| sub_category | TEXT | Investment style, e.g. Large Cap, Mid Cap, Gilt |
| plan | TEXT | Direct or Regular |
| launch_date | TEXT | Date the scheme became available for allotment |
| benchmark | TEXT | Index used to measure scheme performance |
| expense_ratio_pct | REAL | Annual fund management expenses as % of AUM |
| exit_load_pct | REAL | Charge levied on early redemption, in % |
| min_sip_amount | INTEGER | Minimum systematic investment amount, INR |
| min_lumpsum_amount | INTEGER | Minimum one-time investment amount, INR |
| fund_manager | TEXT | Name of the scheme's fund manager |
| risk_category | TEXT | Risk grade: Low, Moderate, Moderately High, High, Very High |
| sebi_category_code | TEXT | SEBI categorisation code, e.g. EC01 (Large Cap), DC02 (Gilt) |

### 1.2 `nav_history.csv` — 46,000 rows
Source: `data/raw/02_nav_history.csv` → `fact_nav`. Sorted by `amfi_code`, `date`.

| Column | Type | Business definition |
|---|---|---|
| amfi_code | INTEGER | Foreign key to `dim_fund.amfi_code` |
| date | TEXT | NAV valuation date; foreign key to `dim_date.date` |
| nav | REAL | Net asset value per unit, INR |
| nav_imputed_flag | INTEGER | 1 when NAV was forward-filled from the previous trading day |
| nav_invalid_flag | INTEGER | 1 when NAV was still missing or <= 0 after filling |

### 1.3 `aum_by_fund_house.csv` — 90 rows
Source: `data/raw/03_aum_by_fund_house.csv` → `fact_aum`.

| Column | Type | Business definition |
|---|---|---|
| date | TEXT | Quarter-end reporting date; FK to `dim_date.date` |
| fund_house | TEXT | Asset management company (composite PK with `date`) |
| aum_lakh_crore | REAL | Assets under management in lakh crore INR |
| aum_crore | INTEGER | Assets under management in crore INR |
| num_schemes | INTEGER | Number of schemes run by the fund house |

### 1.4 `monthly_sip_inflows.csv` — 48 rows
Source: `data/raw/04_monthly_sip_inflows.csv` → `fact_sip_inflow`.

| Column | Type | Business definition |
|---|---|---|
| month | TEXT | Reporting month `YYYY-MM` (primary key) |
| sip_inflow_crore | REAL | Total SIP money flowing in during the month, INR crore |
| active_sip_accounts_crore | REAL | Active SIP accounts, in crore |
| new_sip_accounts_lakh | REAL | Newly registered SIP accounts, in lakh |
| sip_aum_lakh_crore | REAL | AUM attributable to SIPs, in lakh crore INR |
| yoy_growth_pct | REAL | Year-on-year growth in SIP inflow, % (null for first 12 months) |

### 1.5 `category_inflows.csv` — 144 rows
Source: `data/raw/05_category_inflows.csv` → `fact_category_inflow`.

| Column | Type | Business definition |
|---|---|---|
| month | TEXT | Reporting month `YYYY-MM` (composite PK with `category`) |
| category | TEXT | Fund category, e.g. Large Cap, Mid Cap |
| net_inflow_crore | REAL | Net inflows into the category during the month, INR crore |

### 1.6 `industry_folio_count.csv` — 21 rows
Source: `data/raw/06_industry_folio_count.csv` → `fact_folio_count`.

| Column | Type | Business definition |
|---|---|---|
| month | TEXT | Reporting month `YYYY-MM` (primary key) |
| total_folios_crore | REAL | Total investor folios across the industry, in crore |
| equity_folios_crore | REAL | Folios in equity schemes, in crore |
| debt_folios_crore | REAL | Folios in debt schemes, in crore |
| hybrid_folios_crore | REAL | Folios in hybrid schemes, in crore |
| others_folios_crore | REAL | Folios in other scheme types, in crore |

### 1.7 `scheme_performance.csv` — 40 rows
Source: `data/raw/07_scheme_performance.csv` → `fact_performance`.

| Column | Type | Business definition |
|---|---|---|
| amfi_code | INTEGER | Primary key / foreign key to `dim_fund` |
| scheme_name | TEXT | Scheme name (denormalised convenience attribute) |
| fund_house | TEXT | Fund house name (denormalised convenience attribute) |
| category | TEXT | Category (denormalised convenience attribute) |
| plan | TEXT | Direct or Regular |
| return_1yr_pct | REAL | Trailing 1-year return, % |
| return_3yr_pct | REAL | Trailing 3-year annualised return, % |
| return_5yr_pct | REAL | Trailing 5-year annualised return, % |
| benchmark_3yr_pct | REAL | 3-year annualised benchmark return, % |
| alpha | REAL | Excess return over the benchmark (risk-adjusted) |
| beta | REAL | Sensitivity of scheme returns to the benchmark |
| sharpe_ratio | REAL | Return per unit of total risk |
| sortino_ratio | REAL | Return per unit of downside risk |
| std_dev_ann_pct | REAL | Annualised standard deviation of returns, % |
| max_drawdown_pct | REAL | Largest peak-to-trough fall, % |
| aum_crore | REAL | Scheme assets under management, INR crore |
| expense_ratio_pct | REAL | Annual expense ratio, %; validated to be within 0.1–2.5 |
| morningstar_rating | INTEGER | Morningstar star rating (1–5) |
| risk_grade | TEXT | Risk classification of the scheme |
| quality_flags | TEXT | Validation flags, e.g. `RETURN_INVALID`, `EXPENSE_OUT_OF_RANGE` |

### 1.8 `investor_transactions.csv` — 32,778 rows
Source: `data/raw/08_investor_transactions.csv` → `fact_transactions`.

| Column | Type | Business definition |
|---|---|---|
| transaction_id | INTEGER | Surrogate primary key, generated 1..N during cleaning |
| investor_id | TEXT | Anonymised investor identifier |
| transaction_date | TEXT | Date of the transaction; FK to `dim_date.date` |
| amfi_code | INTEGER | Scheme transacted in; FK to `dim_fund.amfi_code` |
| transaction_type | TEXT | Standardised to SIP, Lumpsum or Redemption |
| amount_inr | REAL | Transaction amount, INR; validation checks > 0 |
| state | TEXT | Indian state of the investor |
| city | TEXT | City of the investor |
| city_tier | TEXT | City classification, e.g. T30, B30 |
| age_group | TEXT | Investor age band, e.g. 18-25, 56+ |
| gender | TEXT | Investor gender |
| annual_income_lakh | REAL | Annual income, INR lakh |
| payment_mode | TEXT | Payment channel, e.g. UPI, Cheque |
| kyc_status | TEXT | Verified or Pending |
| quality_flags | TEXT | Flags: `AMOUNT_INVALID`, `DATE_INVALID`, `KYC_UNKNOWN`, `TXN_TYPE_UNKNOWN` |

### 1.9 `portfolio_holdings.csv` — 322 rows
Source: `data/raw/09_portfolio_holdings.csv` → `fact_portfolio_holdings`.

| Column | Type | Business definition |
|---|---|---|
| amfi_code | INTEGER | Scheme holding the stock; FK to `dim_fund` |
| stock_symbol | TEXT | Exchange ticker of the holding |
| stock_name | TEXT | Company name |
| sector | TEXT | Industry sector of the company |
| weight_pct | REAL | Weight of the holding in the scheme portfolio, % |
| market_value_cr | REAL | Market value of the holding, INR crore |
| current_price_inr | REAL | Current price of the stock, INR |
| portfolio_date | TEXT | Portfolio snapshot date; FK to `dim_date.date` |

### 1.10 `benchmark_indices.csv` — 8,050 rows
Source: `data/raw/10_benchmark_indices.csv` → `fact_benchmark`.

| Column | Type | Business definition |
|---|---|---|
| date | TEXT | Trading date; FK to `dim_date.date` |
| index_name | TEXT | Benchmark index, e.g. NIFTY50 |
| close_value | REAL | Index closing value on that date |

---

## 2. Derived date dimension

`dim_date` is generated by `load_to_sqlite.py` from every date and month column in the cleaned datasets (months are represented by their first day). One row per calendar date.

| Column | Type | Business definition |
|---|---|---|
| date | TEXT | Primary key, ISO `YYYY-MM-DD` |
| year | INTEGER | Calendar year |
| month | TEXT | `YYYY-MM` period key |
| month_name | TEXT | Full month name |
| day | INTEGER | Day of month (1–31) |
| quarter | INTEGER | Calendar quarter (1–4) |
| day_of_week | TEXT | Full weekday name |
| is_weekend | INTEGER | 1 for Saturday/Sunday, else 0 |

---

## 3. Database table map

| Table | Grain / keys | Source |
|---|---|---|
| dim_fund | One scheme; PK `amfi_code` | `fund_master.csv` |
| dim_date | One calendar date; PK `date` | Derived from all date/month columns |
| fact_nav | One scheme per date; PK (`amfi_code`, `date`); FKs to both dimensions | `nav_history.csv` |
| fact_transactions | One transaction; PK `transaction_id`; FKs to fund and date | `investor_transactions.csv` |
| fact_performance | One scheme snapshot; PK/FK `amfi_code` | `scheme_performance.csv` |
| fact_aum | One fund-house per date; PK (`date`, `fund_house`); FK to date | `aum_by_fund_house.csv` |
| fact_sip_inflow | One month; PK `month` | `monthly_sip_inflows.csv` |
| fact_category_inflow | One category per month; PK (`month`, `category`) | `category_inflows.csv` |
| fact_folio_count | One month; PK `month` | `industry_folio_count.csv` |
| fact_portfolio_holdings | One stock per scheme per snapshot; PK (`amfi_code`, `stock_symbol`, `portfolio_date`) | `portfolio_holdings.csv` |
| fact_benchmark | One index per date; PK (`date`, `index_name`) | `benchmark_indices.csv` |

Note: month-grain facts use `YYYY-MM` as a logical period key aligned to `dim_date.month`; SQLite foreign keys are declared wherever a daily or scheme-level key exists.

---

## 4. Verification artifacts

- `reports/cleaning_log.txt` — source → cleaned row counts and flag totals.
- `reports/db_load_verification.txt` — table-by-table row counts against source CSVs, `dim_date` count and foreign-key check.
- `queries.sql` — 10 analytical queries; all were executed successfully against `data/bluestock_mf.db`.
