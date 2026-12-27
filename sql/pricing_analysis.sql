-- ============================================================================
-- European Travel & E-Commerce Dynamic Pricing & Demand SQL Analytics
-- Database: data/pricing_bookings.db (SQLite)
-- ============================================================================

-- 1. Executive Commercial Summary
SELECT
    COUNT(*) AS total_listings,
    SUM(units_sold) AS total_units_sold,
    ROUND(AVG(price_eur), 2) AS avg_price_eur,
    ROUND(SUM(revenue_eur), 2) AS total_revenue_eur,
    ROUND(SUM(gross_profit_eur), 2) AS total_gross_profit_eur,
    ROUND(100.0 * SUM(gross_profit_eur) / SUM(revenue_eur), 2) AS gross_margin_pct
FROM bookings;

-- 2. Performance by Route / Market Segment
SELECT
    market_segment,
    COUNT(*) AS observations,
    ROUND(AVG(price_eur), 2) AS avg_price_eur,
    ROUND(AVG(units_sold), 2) AS avg_daily_demand,
    ROUND(SUM(revenue_eur), 2) AS total_revenue_eur,
    ROUND(SUM(gross_profit_eur), 2) AS total_profit_eur
FROM bookings
GROUP BY market_segment
ORDER BY total_profit_eur DESC;

-- 3. Seasonality & Weekend Demand Premium
SELECT
    season,
    CASE WHEN is_weekend = 1 THEN 'Weekend' ELSE 'Weekday' END AS day_type,
    COUNT(*) AS observations,
    ROUND(AVG(price_eur), 2) AS avg_price_eur,
    ROUND(AVG(units_sold), 2) AS avg_units_sold,
    ROUND(SUM(gross_profit_eur), 2) AS total_profit_eur
FROM bookings
GROUP BY season, day_type
ORDER BY avg_units_sold DESC;

-- 4. Competitor Price Gap Impact on Conversion & Demand
SELECT
    CASE
        WHEN price_eur < competitor_price_eur * 0.95 THEN '1. Undercutting (>5% cheaper)'
        WHEN price_eur <= competitor_price_eur * 1.05 THEN '2. Price Parity (+/-5%)'
        ELSE '3. Premium (>5% more expensive)'
    END AS competitive_position,
    COUNT(*) AS observations,
    ROUND(AVG(units_sold), 2) AS avg_units_sold,
    ROUND(AVG(gross_profit_eur), 2) AS avg_profit_per_slot_eur
FROM bookings
GROUP BY competitive_position
ORDER BY competitive_position;

-- 5. Booking Lead-Time Window Analysis
SELECT
    CASE
        WHEN days_before_event <= 3 THEN '01. Last-Minute (0-3d)'
        WHEN days_before_event <= 14 THEN '02. Short-Lead (4-14d)'
        WHEN days_before_event <= 30 THEN '03. Mid-Lead (15-30d)'
        ELSE '04. Early-Bird (31+d)'
    END AS lead_window,
    COUNT(*) AS observations,
    ROUND(AVG(price_eur), 2) AS avg_price_eur,
    ROUND(AVG(units_sold), 2) AS avg_units_sold,
    ROUND(SUM(gross_profit_eur), 2) AS total_profit_eur
FROM bookings
GROUP BY lead_window
ORDER BY lead_window;

-- 6. Top Profit-Generating Slots by Segment (CTE + Window Function)
WITH ranked_slots AS (
    SELECT
        record_id,
        market_segment,
        season,
        price_eur,
        units_sold,
        gross_profit_eur,
        RANK() OVER (
            PARTITION BY market_segment
            ORDER BY gross_profit_eur DESC
        ) AS profit_rank
    FROM bookings
)
SELECT
    record_id,
    market_segment,
    season,
    price_eur,
    units_sold,
    gross_profit_eur,
    profit_rank
FROM ranked_slots
WHERE profit_rank <= 3
ORDER BY market_segment, profit_rank;
