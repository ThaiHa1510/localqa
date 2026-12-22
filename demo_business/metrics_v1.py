"""Read-only KPIs with a consistent database snapshot and explicit cutoff."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import json, re
from db_v1 import ROOT, connect, iso
from controls import check_sources, reconcile

VERSION = 'crm-v1.0'


def rate(n,d):
    return str((Decimal(n)*100/d).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) if d else None


def vat(net,bps):
    # Nonnegative VND. Python integers avoid overflow in the intermediate product.
    return (net*bps+5000)//10000


def bounds(month,as_of=None):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}',month):
        raise ValueError('Tháng phải có dạng YYYY-MM')
    first = date.fromisoformat(month+'-01')
    last = (first.replace(day=28)+timedelta(days=4)).replace(day=1)-timedelta(days=1)
    asof = iso(as_of) if as_of is not None else last.isoformat()
    if asof<first.isoformat():
        raise ValueError('Ngày chốt trước đầu kỳ')
    return dict(start=first.isoformat(),cut=min(last.isoformat(),asof),asof=asof)


def query(db,name,params):
    return db.execute((ROOT/'sql'/name).read_text(encoding='utf-8'),params)


def crm(db,params):
    states = Counter()
    groups = {key:defaultdict(Counter) for key in ('source','owner')}
    for row in query(db,'cohort.sql',params):
        states[row['state']]+=row['n']
        for key,group in groups.items():
            group[row[key]][row['state']]+=row['n']
    n = sum(states.values())
    closed = db.execute('SELECT count(*) FROM leads WHERE won_at BETWEEN :start AND :cut',params).fetchone()[0]
    result = dict(new_leads=n,qualified_leads=states['qualified'],open_new=states['new'],
                  won_from_cohort=states['won'],lost_from_cohort=states['lost'],
                  unknown_status=states['unknown'],won_leads=closed,
                  cohort_win_rate_percent=rate(states['won'],n))
    for key,group in groups.items():
        result['by_'+key]=[{key:name,'leads':sum(g.values()),'won':g['won'],
            'cohort_win_rate_percent':rate(g['won'],sum(g.values()))}
            for name,g in sorted(group.items(),key=lambda it:(-sum(it[1].values()),it[0]))]
    return result


def finance(db,p):
    totals=Counter()
    aging=dict(current=0,days_1_30=0,days_31_60=0,days_61_90=0,days_91_plus=0)
    for r in query(db,'balances.sql',p):
        net,bps=r['net_amount_vnd'],r['vat_rate_bps']
        after=net-r['credited']
        before=after+r['adjusted']
        current=r['issue_date']>=p['start']
        if current:
            totals['issued_net']+=net
            totals['output_vat']+=vat(net,bps)
            totals['invoice_count']+=1
        else:
            totals['opening_ar_net']+=before+vat(before,bps)-(r['paid']-r['received'])+(r['returned']-r['refunded'])
        totals['credit_net']+=r['adjusted']
        totals['credit_vat']+=vat(before,bps)-vat(after,bps)
        totals['cash_collected']+=r['received']
        totals['refunds']+=r['refunded']
        outstanding=after+vat(after,bps)-r['paid']+r['returned']
        if outstanding<0:
            totals['customer_credit']-=outstanding
        elif outstanding:
            totals['ar']+=outstanding
            days=(date.fromisoformat(p['cut'])-date.fromisoformat(r['due_date'])).days
            bucket=next((b for stop,b in [(0,'current'),(30,'days_1_30'),(60,'days_31_60'),(90,'days_61_90')] if days<=stop),'days_91_plus')
            aging[bucket]+=outstanding
            if days>0:
                totals['overdue']+=outstanding
                totals['overdue_count']+=1
    totals['cash_net']=totals['cash_collected']-totals['refunds']
    totals['issued_gross']=totals['issued_net']+totals['output_vat']
    for name in ('net','vat'):
        totals['adjusted_'+name]=totals['issued_net' if name=='net' else 'output_vat']-totals['credit_'+name]
    totals['adjusted_gross']=totals['adjusted_net']+totals['adjusted_vat']
    keys='issued_net output_vat issued_gross credit_net credit_vat adjusted_net adjusted_vat adjusted_gross cash_collected refunds cash_net opening_ar_net ar overdue customer_credit'
    return dict({k+'_vnd':totals[k] for k in keys.split()},aging_vnd=aging,
                invoice_count=totals['invoice_count'],overdue_count=totals['overdue_count'])


def compute(db,month,as_of=None):
    p=bounds(month,as_of)
    check_sources(db)
    report=dict(period=month,definitions_version=VERSION,through=p['cut'],cohort_as_of=p['asof'],
                crm=crm(db,p),finance=finance(db,p))
    report['audit']=reconcile(db,report,p)
    return report


def monthly_report(database,month,as_of=None):
    with closing(connect(database)) as db:
        db.execute('BEGIN')
        return compute(db,month,as_of)


def close_period(database,month):
    with closing(connect(database,True)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        report=compute(db,month)
        latest=db.execute('SELECT max(period) FROM closed_periods').fetchone()[0]
        if latest and month<=latest:
            raise ValueError('Kỳ đã khóa hoặc nằm trước kỳ đã khóa')
        db.execute('INSERT INTO closed_periods(period,through_date,report_json) VALUES(?,?,?)',
                   (month,report['through'],json.dumps(report,ensure_ascii=False,sort_keys=True)))
        return report


def verify_report(database,report):
    actual=monthly_report(database,report['period'],report['cohort_as_of'])
    if json.dumps(report,sort_keys=True)!=json.dumps(actual,sort_keys=True):
        raise ValueError('Báo cáo không còn khớp dữ liệu hoặc quy tắc V1')
    return True
