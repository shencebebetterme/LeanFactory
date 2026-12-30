-- Deliberately wrong merchant allocation in the private demo database.
-- Matching arrivals to invoices by amount and rank swaps two equal orders.
WITH candidates AS (
    SELECT order_id, due, row_number() OVER (PARTITION BY due ORDER BY order_id) AS position
    FROM lf_credit.orders WHERE batch_id = 'wrong'
), arrivals AS (
    SELECT seq, signed_amount, row_number() OVER (PARTITION BY signed_amount ORDER BY seq) AS position
    FROM lf_credit.entry_log WHERE batch_id = 'wrong' AND cut_no = 0
)
UPDATE lf_credit.entry_log AS entries
SET invoice = candidates.order_id
FROM arrivals JOIN candidates ON candidates.due = arrivals.signed_amount
                            AND candidates.position = arrivals.position
WHERE entries.batch_id = 'wrong' AND entries.cut_no = 0 AND entries.seq = arrivals.seq;
