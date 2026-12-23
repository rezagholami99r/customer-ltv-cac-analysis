-- Input grain: one retained signed transaction line, supplied by the Python cleaning policy.
-- Independent SQLite cohort derivation: first observed positive sale, then complete 180-day windows.
WITH first_purchase AS (
    SELECT customer, MIN(date) AS acquired
    FROM transactions
    WHERE net > 0
    GROUP BY customer
),
eligible AS (
    SELECT customer, acquired, substr(acquired, 1, 7) AS cohort
    FROM first_purchase
    WHERE acquired >= '2010-03-01'
      AND date(acquired, 'start of month', '+1 month', '-1 day', '+180 days') <= '2011-12-09'
),
customer_180 AS (
    SELECT e.cohort, e.customer, SUM(t.net) AS net_gbp,
           SUM(CASE WHEN t.net > 0 THEN t.net ELSE 0 END) AS gross_gbp,
           SUM(CASE WHEN t.net < 0 THEN -t.net ELSE 0 END) AS refunds_gbp,
           COUNT(DISTINCT CASE WHEN t.net > 0 THEN t.invoice ELSE NULL END) AS orders
    FROM eligible e JOIN transactions t ON t.customer = e.customer
        AND t.date >= e.acquired AND t.date < date(e.acquired, '+180 days')
    GROUP BY e.cohort, e.customer
)
SELECT cohort, COUNT(*) AS customers, SUM(net_gbp) AS net_gbp,
       SUM(gross_gbp) AS gross_gbp, SUM(refunds_gbp) AS refunds_gbp,
       AVG(CASE WHEN orders >= 2 THEN 1.0 ELSE 0.0 END) AS repeat_rate
FROM customer_180
GROUP BY cohort
ORDER BY cohort;
