CREATE TABLE loss_dates (
 lead_id TEXT PRIMARY KEY NOT NULL REFERENCES leads(lead_id),
 lost_at TEXT NOT NULL
);
CREATE VIEW lead_status_history AS
 SELECT lead_id,created_at AS event_date,'new' AS state FROM leads
 UNION ALL SELECT lead_id,qualified_at,'qualified' FROM leads WHERE qualified_at IS NOT NULL
 UNION ALL SELECT lead_id,won_at,'won' FROM leads WHERE won_at IS NOT NULL
 UNION ALL SELECT lead_id,lost_at,'lost' FROM loss_dates;

CREATE TABLE refunds (
 refund_id TEXT PRIMARY KEY NOT NULL,
 payment_id TEXT NOT NULL REFERENCES payments(payment_id),
 refunded_at TEXT NOT NULL,
 amount_vnd INTEGER NOT NULL CHECK(typeof(amount_vnd)='integer' AND amount_vnd>0)
);
CREATE TABLE credit_notes (
 credit_id TEXT PRIMARY KEY NOT NULL,
 invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id),
 credited_at TEXT NOT NULL,
 net_vnd INTEGER NOT NULL CHECK(typeof(net_vnd)='integer' AND net_vnd>0)
);
CREATE TABLE closed_periods (
 period TEXT PRIMARY KEY NOT NULL,
 through_date TEXT NOT NULL,
 report_json TEXT NOT NULL,
 closed_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TRIGGER freeze_closed_update BEFORE UPDATE ON closed_periods
 BEGIN SELECT RAISE(ABORT,'Snapshot locked'); END;
CREATE TRIGGER freeze_closed_delete BEFORE DELETE ON closed_periods
 BEGIN SELECT RAISE(ABORT,'Snapshot locked'); END;
CREATE INDEX payments_invoice ON payments(invoice_id,paid_at);
CREATE INDEX credits_invoice ON credit_notes(invoice_id,credited_at);
CREATE INDEX refunds_payment ON refunds(payment_id,refunded_at);
CREATE INDEX leads_won ON leads(won_at);
CREATE TABLE campaign_counts (
 month INTEGER NOT NULL CHECK(month BETWEEN 1 AND 12),
 day INTEGER NOT NULL CHECK(day BETWEEN 1 AND 31),
 contacts INTEGER NOT NULL CHECK(contacts>0),
 negatives INTEGER NOT NULL CHECK(negatives>=0),
 positives INTEGER NOT NULL CHECK(positives>=0),
 PRIMARY KEY(month,day,contacts)
);
PRAGMA user_version=1;
