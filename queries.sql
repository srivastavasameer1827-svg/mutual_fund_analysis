-- Day 2 - Phase 15: 10 analytical queries for bluestock_mf.db.
-- Run with: sqlite3 data/bluestock_mf.db < queries.sql
-- or execute each statement separately in Python / a SQL client.

-- 1. Top 5 funds by AUM
SELECT f.amfi_code, f.scheme_name, f.fund_house, f.category, f.plan,
       p.aum_crore
FROM dim_fund AS f
JOIN fact_performance AS p ON f.amfi_code = p.amfi_code
ORDER BY p.aum_crore DESC
LIMIT 5;

-- 2. Average NAV per month across all schemes
SELECT substr(date, 1, 7) AS month,
       ROUND(AVG(nav), 4) AS avg_nav,
       COUNT(*) AS nav_observations
FROM fact_nav
GROUP BY month
ORDER BY month;

-- 3. SIP inflow YoY growth (12-month lag)
SELECT month,
       sip_inflow_crore,
       LAG(sip_inflow_crore, 12) OVER (ORDER BY month) AS inflow_12m_ago,
       ROUND(100.0 * sip_inflow_crore
             / NULLIF(LAG(sip_inflow_crore, 12) OVER (ORDER BY month), 0) - 100, 2) AS yoy_growth_pct
FROM fact_sip_inflow
ORDER BY month;

-- 4. Transactions by state and type
SELECT state, transaction_type,
       COUNT(*) AS transaction_count,
       ROUND(SUM(amount_inr), 2) AS total_amount_inr
FROM fact_transactions
GROUP BY state, transaction_type
ORDER BY total_amount_inr DESC
LIMIT 15;

-- 5. Funds with expense ratio below 1%
SELECT f.amfi_code, f.scheme_name, f.plan, f.expense_ratio_pct,
       p.return_3yr_pct, p.sharpe_ratio
FROM dim_fund AS f
JOIN fact_performance AS p ON f.amfi_code = p.amfi_code
WHERE f.expense_ratio_pct < 1.0
ORDER BY f.expense_ratio_pct;

-- 6. Five funds with the highest expense ratio in each category
SELECT category, scheme_name, expense_ratio_pct
FROM (
    SELECT category, scheme_name, expense_ratio_pct,
           ROW_NUMBER() OVER (PARTITION BY category ORDER BY expense_ratio_pct DESC) AS rank_in_category
    FROM fact_performance
)
WHERE rank_in_category <= 5
ORDER BY category, expense_ratio_pct DESC;

-- 7. AUM share by fund house
WITH house AS (
    SELECT fund_house, SUM(aum_crore) AS total_aum
    FROM fact_performance
    GROUP BY fund_house
)
SELECT fund_house,
       ROUND(total_aum, 0) AS total_aum_crore,
       ROUND(100.0 * total_aum / (SELECT SUM(total_aum) FROM house), 2) AS pct_of_total_aum
FROM house
ORDER BY total_aum DESC;

-- 8. Ten schemes with the largest average absolute daily NAV move (volatility proxy)
WITH daily AS (
    SELECT amfi_code, nav,
           LAG(nav) OVER (PARTITION BY amfi_code ORDER BY date) AS prev_nav
    FROM fact_nav
), moves AS (
    SELECT amfi_code, ABS(nav / NULLIF(prev_nav, 0) - 1) AS abs_change
    FROM daily
    WHERE prev_nav IS NOT NULL AND prev_nav > 0
)
SELECT f.scheme_name,
       ROUND(AVG(m.abs_change) * 100, 4) AS avg_abs_daily_change_pct,
       COUNT(*) AS observations
FROM moves AS m
JOIN dim_fund AS f ON f.amfi_code = m.amfi_code
GROUP BY f.scheme_name
ORDER BY avg_abs_daily_change_pct DESC
LIMIT 10;

-- 9. Top sectors by total portfolio weight
SELECT sector,
       COUNT(*) AS holdings,
       ROUND(SUM(weight_pct), 2) AS total_weight_pct,
       ROUND(AVG(weight_pct), 2) AS avg_weight_pct
FROM fact_portfolio_holdings
GROUP BY sector
ORDER BY total_weight_pct DESC
LIMIT 10;

-- 10. Monthly transaction volume by type
SELECT substr(transaction_date, 1, 7) AS month,
       transaction_type,
       COUNT(*) AS transaction_count,
       ROUND(SUM(amount_inr), 2) AS total_amount_inr
FROM fact_transactions
GROUP BY month, transaction_type
ORDER BY month, transaction_type;
