-- =============================================================================
-- 10 analytical queries for bluestock_mf.db
-- Run with:  python build_database.py   (executes and saves results)
-- Tables prefixed stg_ are the cleaned staging copies of the 10 CSVs;
-- dim_* / fact_* are the star-schema tables.
-- =============================================================================

-- QUERY 1: Top 5 funds by AUM (scheme level, from fact_performance)
SELECT
    f.scheme_name,
    f.fund_house,
    f.category,
    f.plan,
    p.aum_crore
FROM fact_performance AS p
JOIN dim_fund AS f ON p.fund_key = f.fund_key
ORDER BY p.aum_crore DESC
LIMIT 5;

-- QUERY 2: Average NAV per month across all funds
SELECT
    d.year_month,
    ROUND(AVG(n.nav), 4) AS avg_nav,
    COUNT(*) AS nav_observations
FROM fact_nav AS n
JOIN dim_date AS d ON n.date_key = d.date_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- QUERY 3: SIP YoY growth (monthly industry SIP inflow, latest 12 reported months)
SELECT
    month,
    sip_inflow_crore,
    active_sip_accounts_crore,
    ROUND(yoy_growth_pct, 2) AS yoy_growth_pct
FROM stg_monthly_sip_inflows
WHERE yoy_growth_pct IS NOT NULL
ORDER BY month DESC
LIMIT 12;

-- QUERY 4: Transactions by state (count and total value in crore)
SELECT
    state,
    COUNT(*) AS transactions,
    ROUND(SUM(amount_inr) / 10000000.0, 2) AS total_value_crore
FROM fact_transactions
GROUP BY state
ORDER BY total_value_crore DESC;

-- QUERY 5: Funds with expense ratio below 1%
SELECT
    f.amfi_code,
    f.scheme_name,
    f.fund_house,
    f.category,
    f.plan,
    f.expense_ratio_pct
FROM dim_fund AS f
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct ASC;

-- QUERY 6: Top 10 fund houses by total AUM at the latest reporting date
SELECT
    fund_house,
    aum_crore,
    aum_lakh_crore,
    num_schemes
FROM fact_aum
WHERE date_key = (SELECT MAX(date_key) FROM fact_aum)
ORDER BY aum_crore DESC
LIMIT 10;

-- QUERY 7: Monthly transaction mix by type (SIP vs Lumpsum vs Redemption)
SELECT
    d.year_month,
    t.transaction_type,
    COUNT(*) AS transactions,
    ROUND(SUM(t.amount_inr) / 10000000.0, 2) AS value_crore
FROM fact_transactions AS t
JOIN dim_date AS d ON t.date_key = d.date_key
GROUP BY d.year_month, t.transaction_type
ORDER BY d.year_month, t.transaction_type;

-- QUERY 8: Top 10 funds by alpha (risk-adjusted outperformance)
SELECT
    f.scheme_name,
    f.category,
    p.alpha,
    p.return_1yr_pct,
    p.sharpe_ratio
FROM fact_performance AS p
JOIN dim_fund AS f ON p.fund_key = f.fund_key
ORDER BY p.alpha DESC
LIMIT 10;

-- QUERY 9: NAV growth from first to last observation for each fund (top 10)
WITH bounds AS (
    SELECT fund_key, MIN(date_key) AS first_date, MAX(date_key) AS last_date
    FROM fact_nav
    GROUP BY fund_key
)
SELECT
    f.scheme_name,
    ROUND(first_nav.nav, 4) AS first_nav,
    ROUND(last_nav.nav, 4) AS last_nav,
    ROUND((last_nav.nav / first_nav.nav - 1) * 100, 2) AS nav_change_pct
FROM bounds AS b
JOIN fact_nav AS first_nav
    ON first_nav.fund_key = b.fund_key AND first_nav.date_key = b.first_date
JOIN fact_nav AS last_nav
    ON last_nav.fund_key = b.fund_key AND last_nav.date_key = b.last_date
JOIN dim_fund AS f ON f.fund_key = b.fund_key
ORDER BY nav_change_pct DESC
LIMIT 10;

-- QUERY 10: Average 1-year return by category (fund-performance view)
SELECT
    p.category,
    COUNT(*) AS funds,
    ROUND(AVG(p.return_1yr_pct), 2) AS avg_1yr_return_pct,
    ROUND(AVG(p.expense_ratio_pct), 2) AS avg_expense_ratio_pct
FROM fact_performance AS p
GROUP BY p.category
ORDER BY avg_1yr_return_pct DESC;
