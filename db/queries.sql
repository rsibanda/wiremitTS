-- Wiremit transfers: reporting queries (PostgreSQL)

-- (a) PENDING transfers older than 1 hour, with customer and recipient names.
--     Oldest first, because those are the most urgent to look at.
SELECT t.id,
       c.full_name AS customer_name,
       r.full_name AS recipient_name,
       t.amount,
       t.fee,
       t.total,
       t.created_at,
       now() - t.created_at AS pending_for
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - INTERVAL '1 hour'
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer for this month, highest first.
--     "This month" is the calendar month in Harare time (UTC+2), not UTC.
--     FAILED and CANCELLED transfers are left out: no money moved and no fee
--     was earned. PENDING and PAID are counted (see README assumptions).
SELECT c.id,
       c.full_name,
       count(*)      AS transfer_count,
       sum(t.amount) AS total_amount,
       sum(t.fee)    AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status IN ('PENDING', 'PAID')
  AND t.created_at >= date_trunc('month', now() AT TIME ZONE 'Africa/Harare') AT TIME ZONE 'Africa/Harare'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC;

-- (c) Customers who have never sent a transfer (of any status).
SELECT c.id,
       c.full_name,
       c.email,
       c.created_at
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers t WHERE t.customer_id = c.id
)
ORDER BY c.id;
