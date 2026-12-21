-- =============================================================================
-- bluestock_mf.db - SQLite star schema
-- Day 2 deliverable.  2 dimensions + 5 fact tables.
-- Grain of each fact table is documented inline.
-- =============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS fact_aum;
DROP TABLE IF EXISTS fact_performance;
DROP TABLE IF EXISTS fact_transactions;
DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_date;
DROP TABLE IF EXISTS dim_fund;

-- -----------------------------------------------------------------------------
-- DIMENSION: dim_fund
-- One row per mutual-fund scheme (natural key = AMFI code).
-- Source: data/processed/01_fund_master.csv
-- -----------------------------------------------------------------------------
CREATE TABLE dim_fund (
    fund_key            INTEGER PRIMARY KEY AUTOINCREMENT,  -- surrogate key
    amfi_code           INTEGER NOT NULL UNIQUE,            -- natural / business key
    fund_house          TEXT NOT NULL,
    scheme_name         TEXT NOT NULL,
    category            TEXT,
    sub_category        TEXT,
    plan                TEXT,                               -- Regular / Direct
    launch_date         TEXT,                               -- ISO YYYY-MM-DD
    benchmark           TEXT,
    expense_ratio_pct   REAL,
    exit_load_pct       REAL,
    min_sip_amount      INTEGER,
    min_lumpsum_amount  INTEGER,
    fund_manager        TEXT,
    risk_category       TEXT,
    sebi_category_code  TEXT
);

-- -----------------------------------------------------------------------------
-- DIMENSION: dim_date
-- One row per calendar day referenced by any fact (conformed date dimension).
-- date_key = YYYYMMDD integer, e.g. 20240115.
-- Derived from the cleaned date columns of the source datasets.
-- -----------------------------------------------------------------------------
CREATE TABLE dim_date (
    date_key    INTEGER PRIMARY KEY,       -- YYYYMMDD
    full_date   TEXT NOT NULL UNIQUE,      -- ISO YYYY-MM-DD
    year        INTEGER NOT NULL,
    quarter     INTEGER NOT NULL,          -- 1..4
    month       INTEGER NOT NULL,          -- 1..12
    month_name  TEXT NOT NULL,
    day         INTEGER NOT NULL,
    day_of_week INTEGER NOT NULL,          -- 0 = Monday .. 6 = Sunday
    day_name    TEXT NOT NULL,
    is_weekend  INTEGER NOT NULL,          -- 0/1
    year_month  TEXT NOT NULL              -- YYYY-MM, useful for monthly grouping
);

-- -----------------------------------------------------------------------------
-- FACT: fact_nav
-- Grain: one row per fund per date (daily NAV observation).
-- Source: data/processed/02_nav_history.csv
-- -----------------------------------------------------------------------------
CREATE TABLE fact_nav (
    nav_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_key   INTEGER NOT NULL,
    date_key   INTEGER NOT NULL,
    nav        REAL NOT NULL CHECK (nav > 0),
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    UNIQUE (fund_key, date_key)
);

-- -----------------------------------------------------------------------------
-- FACT: fact_transactions
-- Grain: one row per investor transaction.
-- Source: data/processed/08_investor_transactions.csv
-- -----------------------------------------------------------------------------
CREATE TABLE fact_transactions (
    transaction_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_key             INTEGER NOT NULL,
    date_key             INTEGER NOT NULL,
    investor_id          TEXT NOT NULL,
    transaction_type     TEXT NOT NULL
                         CHECK (transaction_type IN ('SIP', 'Lumpsum', 'Redemption', 'Unknown')),
    amount_inr           REAL NOT NULL CHECK (amount_inr > 0),
    state                TEXT,
    city                 TEXT,
    city_tier            TEXT,
    age_group            TEXT,
    gender               TEXT,
    annual_income_lakh   REAL,
    payment_mode         TEXT,
    kyc_status           TEXT
                         CHECK (kyc_status IN
                                ('Verified', 'Pending', 'Not Verified', 'Rejected', 'Unknown')),
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key),
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key)
);

-- -----------------------------------------------------------------------------
-- FACT: fact_performance
-- Grain: one row per fund per performance snapshot (source contains one row per
-- fund; snapshot_date_key is the latest NAV date used as the as-of date).
-- Source: data/processed/07_scheme_performance.csv
-- -----------------------------------------------------------------------------
CREATE TABLE fact_performance (
    performance_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    fund_key           INTEGER NOT NULL,
    snapshot_date_key  INTEGER NOT NULL,
    scheme_name        TEXT,
    fund_house         TEXT,
    category           TEXT,
    plan               TEXT,
    return_1yr_pct     REAL,
    return_3yr_pct     REAL,
    return_5yr_pct     REAL,
    benchmark_3yr_pct  REAL,
    alpha              REAL,
    beta               REAL,
    sharpe_ratio       REAL,
    sortino_ratio      REAL,
    std_dev_ann_pct    REAL,
    max_drawdown_pct   REAL,
    aum_crore          INTEGER,
    expense_ratio_pct  REAL,
    morningstar_rating INTEGER,
    risk_grade         TEXT,
    FOREIGN KEY (fund_key) REFERENCES dim_fund(fund_key),
    FOREIGN KEY (snapshot_date_key) REFERENCES dim_date(date_key),
    UNIQUE (fund_key, snapshot_date_key)
);

-- -----------------------------------------------------------------------------
-- FACT: fact_aum
-- Grain: one row per fund house per reporting date (half-yearly / quarter-end).
-- Source: data/processed/03_aum_by_fund_house.csv
-- -----------------------------------------------------------------------------
CREATE TABLE fact_aum (
    aum_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date_key         INTEGER NOT NULL,
    fund_house       TEXT NOT NULL,
    aum_lakh_crore   REAL,
    aum_crore        INTEGER,
    num_schemes      INTEGER,
    FOREIGN KEY (date_key) REFERENCES dim_date(date_key),
    UNIQUE (date_key, fund_house)
);
