"""Validate source rows and reconcile independent report totals."""
from db_v1 import iso


def validate_lead(row):
    start = iso(row['created_at'])
    if not all(str(row[k] or '').strip() for k in ('owner','lead_id','customer_id')):
        raise ValueError('Lead thiếu định danh')
    q,w = row['qualified_at'],row['won_at']
    if q is not None and iso(q)<start or w is not None and iso(w)<(q or start):
        raise ValueError('Sai thứ tự ngày của lead')
    if (row['status']=='won') != (w is not None) or (row['status']=='qualified' and not q) or (row['status']=='new' and q):
        raise ValueError('Trạng thái lead không khớp mốc ngày')


def check_sources(db):
    if db.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Khóa ngoại không hợp lệ')
    for row in db.execute('SELECT created_at FROM customers'):
        iso(row[0])
    for r in db.execute('SELECT l.*,d.lost_at FROM leads l LEFT JOIN loss_dates d USING(lead_id)'):
        validate_lead(r)
        if r['lost_at'] is not None and (r['status']!='lost' or iso(r['lost_at'])<(r['qualified_at'] or r['created_at'])):
            raise ValueError('Ngày mất lead không hợp lệ')
    for r in db.execute('SELECT * FROM invoices'):
        if (iso(r['due_date'])<iso(r['issue_date']) or type(r['net_amount_vnd'])!=int
                or type(r['vat_rate_bps'])!=int or not r['invoice_id']):
            raise ValueError('Hóa đơn không hợp lệ')
    for r in db.execute('''SELECT p.*,i.issue_date,i.status FROM payments p JOIN invoices i USING(invoice_id)'''):
        if (r['status']!='issued' or iso(r['paid_at'])<r['issue_date']
                or type(r['amount_vnd'])!=int or not r['payment_id']):
            raise ValueError('Thanh toán không hợp lệ')
    for r in db.execute('''SELECT r.refunded_at,p.paid_at FROM refunds r JOIN payments p USING(payment_id)'''):
        if iso(r[0])<r[1]:
            raise ValueError('Hoàn trước khi thu')
    for r in db.execute('''SELECT c.credited_at,i.issue_date,i.status FROM credit_notes c JOIN invoices i USING(invoice_id)'''):
        if r[2]!='issued' or iso(r[0])<r[1]:
            raise ValueError('Điều chỉnh hóa đơn không hợp lệ')
    if db.execute('''SELECT payment_id FROM refunds JOIN payments USING(payment_id)
        GROUP BY payment_id HAVING sum(refunds.amount_vnd)>payments.amount_vnd''').fetchone():
        raise ValueError('Hoàn vượt khoản thu')
    if db.execute('''SELECT invoice_id FROM credit_notes JOIN invoices USING(invoice_id)
        GROUP BY invoice_id HAVING sum(net_vnd)>net_amount_vnd''').fetchone():
        raise ValueError('Giảm vượt hóa đơn')


def reconcile(db, report, params):
    c,f = report['crm'], report['finance']
    counts = db.execute('''SELECT count(*),count(CASE WHEN won_at<=:asof THEN 1 END)
      FROM leads WHERE created_at BETWEEN :start AND :cut''',params).fetchone()
    totals = db.execute('''SELECT
      (SELECT coalesce(sum(net_amount_vnd),0) FROM invoices WHERE status='issued' AND issue_date BETWEEN :start AND :cut),
      (SELECT coalesce(sum(amount_vnd),0) FROM payments WHERE paid_at BETWEEN :start AND :cut),
      (SELECT coalesce(sum(amount_vnd),0) FROM refunds WHERE refunded_at BETWEEN :start AND :cut),
      (SELECT coalesce(sum(net_vnd),0) FROM credit_notes WHERE credited_at BETWEEN :start AND :cut)''',params).fetchone()
    checks = {
        'cohort': tuple(counts)==(c['new_leads'],c['won_from_cohort']),
        'segments': all(sum(r['leads'] for r in c[k])==counts[0] and sum(r['won'] for r in c[k])==counts[1]
                        for k in ('by_source','by_owner')),
        'ledger': tuple(totals)==tuple(f[k] for k in ('issued_net_vnd','cash_collected_vnd','refunds_vnd','credit_net_vnd')),
        'gross': f['adjusted_gross_vnd']==f['adjusted_net_vnd']+f['adjusted_vat_vnd'],
        'receivables': f['opening_ar_net_vnd']+f['adjusted_gross_vnd']-f['cash_net_vnd']==f['ar_vnd']-f['customer_credit_vnd'],
        'aging': sum(f['aging_vnd'].values())==f['ar_vnd'] and f['ar_vnd']-f['aging_vnd']['current']==f['overdue_vnd']
    }
    if not all(checks.values()):
        raise ValueError('Không cân đối: '+str([k for k,v in checks.items() if not v]))
    return checks
