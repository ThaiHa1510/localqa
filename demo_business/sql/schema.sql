PRAGMA foreign_keys = ON;

CREATE TABLE customers (
  customer_id TEXT PRIMARY KEY,
  company_name TEXT NOT NULL,
  industry TEXT NOT NULL,
  created_at TEXT NOT NULL CHECK (date(created_at) IS NOT NULL)
);

CREATE TABLE leads (
  lead_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(customer_id),
  source TEXT NOT NULL CHECK (source IN ('Website', 'Facebook', 'Referral', 'Event')),
  status TEXT NOT NULL CHECK (status IN ('new', 'qualified', 'won', 'lost')),
  owner TEXT NOT NULL,
  created_at TEXT NOT NULL CHECK (date(created_at) IS NOT NULL),
  qualified_at TEXT CHECK (qualified_at IS NULL OR date(qualified_at) IS NOT NULL),
  won_at TEXT CHECK (won_at IS NULL OR date(won_at) IS NOT NULL),
  CHECK ((status = 'won' AND won_at IS NOT NULL) OR (status != 'won' AND won_at IS NULL))
);

CREATE TABLE invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL REFERENCES customers(customer_id),
  issue_date TEXT NOT NULL CHECK (date(issue_date) IS NOT NULL),
  due_date TEXT NOT NULL CHECK (date(due_date) IS NOT NULL),
  net_amount_vnd INTEGER NOT NULL CHECK (net_amount_vnd >= 0),
  vat_rate_bps INTEGER NOT NULL CHECK (vat_rate_bps BETWEEN 0 AND 10000),
  status TEXT NOT NULL CHECK (status IN ('issued', 'void'))
);

CREATE TABLE payments (
  payment_id TEXT PRIMARY KEY,
  invoice_id TEXT NOT NULL REFERENCES invoices(invoice_id),
  paid_at TEXT NOT NULL CHECK (date(paid_at) IS NOT NULL),
  amount_vnd INTEGER NOT NULL CHECK (amount_vnd > 0)
);

CREATE INDEX leads_created_idx ON leads(created_at);
CREATE INDEX invoices_issue_idx ON invoices(issue_date);
CREATE INDEX payments_paid_idx ON payments(paid_at);
