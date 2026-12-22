-- Sum each event table separately to avoid multiplying amounts on joins.
WITH paid AS (
 SELECT invoice_id, sum(amount_vnd) paid,
  sum(CASE WHEN paid_at>=:start THEN amount_vnd ELSE 0 END) received
 FROM payments WHERE paid_at<=:cut GROUP BY invoice_id
), returned AS (
 SELECT p.invoice_id,sum(r.amount_vnd) returned,
  sum(CASE WHEN r.refunded_at>=:start THEN r.amount_vnd ELSE 0 END) refunded
 FROM refunds r JOIN payments p USING(payment_id)
 WHERE r.refunded_at<=:cut GROUP BY p.invoice_id
), credit AS (
 SELECT invoice_id,sum(net_vnd) credited,
  sum(CASE WHEN credited_at>=:start THEN net_vnd ELSE 0 END) adjusted
 FROM credit_notes WHERE credited_at<=:cut GROUP BY invoice_id
)
SELECT i.*, coalesce(paid,0) paid,coalesce(received,0) received,
 coalesce(returned,0) returned,coalesce(refunded,0) refunded,
 coalesce(credited,0) credited,coalesce(adjusted,0) adjusted
FROM invoices i LEFT JOIN paid USING(invoice_id)
 LEFT JOIN returned USING(invoice_id) LEFT JOIN credit USING(invoice_id)
WHERE i.issue_date<=:cut AND i.status='issued' ORDER BY i.invoice_id;
