-- Sales operations metrics in plain SQL (SQLite syntax).
-- Load the CSVs from data/ into tables with the same names, or run:
--   python src/run_sql.py
-- All data is synthetic.

-- 1. Bookings by quarter and segment
SELECT close_quarter,
       segment,
       COUNT(*)                         AS deals_won,
       ROUND(SUM(value_inr_lakh), 1)    AS bookings_inr_lakh
FROM opportunities
WHERE stage = 'Won'
GROUP BY close_quarter, segment
ORDER BY close_quarter, bookings_inr_lakh DESC;

-- 2. Win rate by segment and route to market (closed deals only)
SELECT segment,
       route,
       COUNT(*)                                                    AS closed_deals,
       ROUND(100.0 * SUM(stage = 'Won') / COUNT(*), 1)             AS win_rate_pct
FROM opportunities
WHERE stage IN ('Won', 'Lost')
GROUP BY segment, route
HAVING COUNT(*) >= 10
ORDER BY segment, win_rate_pct DESC;

-- 3. Loss reasons, with share of lost value
SELECT loss_reason,
       COUNT(*)                                                            AS deals_lost,
       ROUND(SUM(value_inr_lakh), 1)                                       AS value_lost,
       ROUND(100.0 * SUM(value_inr_lakh) /
             (SELECT SUM(value_inr_lakh) FROM opportunities WHERE stage = 'Lost'), 1) AS share_of_lost_value_pct
FROM opportunities
WHERE stage = 'Lost'
GROUP BY loss_reason
ORDER BY value_lost DESC;

-- 4. Forecast accuracy: week 4 commit call vs actual, closed quarters only
SELECT quarter,
       commit_inr_lakh                                                    AS week4_call,
       actual_inr_lakh                                                    AS actual,
       ROUND(100.0 * (commit_inr_lakh - actual_inr_lakh) / actual_inr_lakh, 1) AS error_pct,
       CASE WHEN ABS(commit_inr_lakh - actual_inr_lakh) <= 0.10 * actual_inr_lakh
            THEN 'within 10%' ELSE 'outside 10%' END                      AS verdict
FROM forecast_snapshots
WHERE week = 4 AND actual_inr_lakh IS NOT NULL
ORDER BY quarter;

-- 5. CRM hygiene: open deals with no activity for 30+ days, or a close date already passed
SELECT opp_id, account_manager, stage, value_inr_lakh, close_date, last_activity_date,
       CAST(julianday('2025-11-20') - julianday(last_activity_date) AS INT) AS days_since_activity
FROM opportunities
WHERE stage NOT IN ('Won', 'Lost')
  AND (julianday('2025-11-20') - julianday(last_activity_date) > 30
       OR close_date < '2025-11-20')
ORDER BY value_inr_lakh DESC;

-- 6. Tenders due in the next 14 days that are not ready
SELECT tender_id, opp_id, portal, bid_due_date, docs_ready_pct, emd_status
FROM tenders
WHERE bid_due_date BETWEEN '2025-11-20' AND date('2025-11-20', '+14 day')
  AND (docs_ready_pct < 100 OR emd_status IN ('Pending', 'Requested from Finance'))
ORDER BY bid_due_date;

-- 7. Lost tenders by L1 bidder: how close were we on price?
SELECT l1_bidder,
       COUNT(*)                                                                         AS tenders_lost,
       ROUND(AVG(100.0 * (our_price_inr_lakh - l1_price_inr_lakh) / l1_price_inr_lakh), 1) AS avg_gap_vs_l1_pct,
       SUM(100.0 * (our_price_inr_lakh - l1_price_inr_lakh) / l1_price_inr_lakh <= 5)   AS lost_within_5pct
FROM tenders
WHERE result = 'Lost' AND l1_price_inr_lakh IS NOT NULL AND l1_bidder <> 'Us'
GROUP BY l1_bidder
ORDER BY tenders_lost DESC;

-- 8. Receivables ageing (open invoices, days past due)
SELECT segment,
       ROUND(SUM(CASE WHEN julianday('2025-11-20') - julianday(due_date) <= 0  THEN amount_inr_lakh ELSE 0 END), 1) AS not_due,
       ROUND(SUM(CASE WHEN julianday('2025-11-20') - julianday(due_date) BETWEEN 1 AND 30  THEN amount_inr_lakh ELSE 0 END), 1) AS d1_30,
       ROUND(SUM(CASE WHEN julianday('2025-11-20') - julianday(due_date) BETWEEN 31 AND 60 THEN amount_inr_lakh ELSE 0 END), 1) AS d31_60,
       ROUND(SUM(CASE WHEN julianday('2025-11-20') - julianday(due_date) BETWEEN 61 AND 90 THEN amount_inr_lakh ELSE 0 END), 1) AS d61_90,
       ROUND(SUM(CASE WHEN julianday('2025-11-20') - julianday(due_date) > 90 THEN amount_inr_lakh ELSE 0 END), 1) AS d90_plus
FROM invoices
WHERE paid_date IS NULL OR paid_date = ''
GROUP BY segment
ORDER BY d90_plus DESC;

-- 9. Review discipline: action closure by owner
SELECT owner,
       COUNT(*)                                             AS actions,
       SUM(status = 'Closed')                               AS closed,
       SUM(status = 'Overdue')                              AS overdue,
       ROUND(100.0 * SUM(status = 'Closed') / COUNT(*), 0)  AS closure_pct
FROM action_log
GROUP BY owner
ORDER BY overdue DESC, closure_pct;
