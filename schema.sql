-- Day 2 - SQLite star schema for the mutual fund analysis project.
-- Grain: dim_fund = one AMFI scheme, dim_date = one calendar date.
-- Facts keep the cleaned CSV column names so row counts can be verified
-- directly against data/processed/*.csv.
-- Month-grain facts use 'YYYY-MM' as their period key (no daily FK).

-- ============================ DIMENSIONS ============================

CREATE TABLE dim_fund (
    amfi_code           INTEGER PRIMARY KEY,
    fund_house          TEXT,
    scheme_name         TEXT,
    category            TEXT,
    sub_category        TEXT,
    plan                TEXT,
    launch_date         TEXT,
    benchmark           TEXT,
    expense_ratio_pct   REAL,
    exit_load_pct       REAL,
    min_sip_amount      INTEGER,
    min_lumpsum_amount  INTEGER,
    fund_manager        TEXT,
    risk_category       TEXT,
    sebi_category_code  TEXT
);

CREATE TABLE dim_date (
    date        TEXT PRIMARY KEY,          -- YYYY-MM-DD
    year        INTEGER,
    month       TEXT,                      -- YYYY-MM
    month_name  TEXT,
    day         INTEGER,
    quarter     INTEGER,
    day_of_week TEXT,
    is_weekend  INTEGER
);

-- ============================== FACTS ===============================

CREATE TABLE fact_nav (
    amfi_code        INTEGER NOT NULL,
    date             TEXT    NOT NULL,
    nav              REAL,
    nav_imputed_flag INTEGER DEFAULT 0,   -- 1 = value was forward-filled
    nav_invalid_flag INTEGER DEFAULT 0,   -- 1 = NAV missing or <= 0 after fill
    PRIMARY KEY (amfi_code, date),
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (date)      REFERENCES dim_date(date)
);

CREATE TABLE fact_transactions (
    transaction_id      INTEGER PRIMARY KEY,  -- surrogate key
    investor_id         TEXT,
    transaction_date    TEXT,
    amfi_code           INTEGER,
    transaction_type    TEXT,                 -- SIP | Lumpsum | Redemption
    amount_inr          REAL,
    state               TEXT,
    city                TEXT,
    city_tier           TEXT,
    age_group           TEXT,
    gender              TEXT,
    annual_income_lakh  REAL,
    payment_mode        TEXT,
    kyc_status          TEXT,                 -- Verified | Pending
    quality_flags       TEXT,
    FOREIGN KEY (amfi_code)        REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (transaction_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_performance (
    amfi_code          INTEGER PRIMARY KEY,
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
    aum_crore          REAL,
    expense_ratio_pct  REAL,
    morningstar_rating INTEGER,
    risk_grade         TEXT,
    quality_flags      TEXT,
    FOREIGN KEY (amfi_code) REFERENCES dim_fund(amfi_code)
);

CREATE TABLE fact_aum (
    date            TEXT NOT NULL,
    fund_house      TEXT NOT NULL,
    aum_lakh_crore  REAL,
    aum_crore       INTEGER,
    num_schemes     INTEGER,
    PRIMARY KEY (date, fund_house),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

CREATE TABLE fact_sip_inflow (
    month                     TEXT PRIMARY KEY,   -- YYYY-MM
    sip_inflow_crore          REAL,
    active_sip_accounts_crore REAL,
    new_sip_accounts_lakh     REAL,
    sip_aum_lakh_crore        REAL,
    yoy_growth_pct            REAL
);

CREATE TABLE fact_category_inflow (
    month            TEXT NOT NULL,
    category         TEXT NOT NULL,
    net_inflow_crore REAL,
    PRIMARY KEY (month, category)
);

CREATE TABLE fact_folio_count (
    month                TEXT PRIMARY KEY,
    total_folios_crore   REAL,
    equity_folios_crore  REAL,
    debt_folios_crore    REAL,
    hybrid_folios_crore  REAL,
    others_folios_crore  REAL
);

CREATE TABLE fact_portfolio_holdings (
    amfi_code         INTEGER NOT NULL,
    stock_symbol      TEXT    NOT NULL,
    stock_name        TEXT,
    sector            TEXT,
    weight_pct        REAL,
    market_value_cr   REAL,
    current_price_inr REAL,
    portfolio_date    TEXT    NOT NULL,
    PRIMARY KEY (amfi_code, stock_symbol, portfolio_date),
    FOREIGN KEY (amfi_code)      REFERENCES dim_fund(amfi_code),
    FOREIGN KEY (portfolio_date) REFERENCES dim_date(date)
);

CREATE TABLE fact_benchmark (
    date        TEXT NOT NULL,
    index_name  TEXT NOT NULL,
    close_value REAL,
    PRIMARY KEY (date, index_name),
    FOREIGN KEY (date) REFERENCES dim_date(date)
);

-- Helpful indexes for the analytical queries in queries.sql
CREATE INDEX idx_nav_date        ON fact_nav(date);
CREATE INDEX idx_tx_state        ON fact_transactions(state);
CREATE INDEX idx_tx_type         ON fact_transactions(transaction_type);
CREATE INDEX idx_holdings_sector ON fact_portfolio_holdings(sector);
