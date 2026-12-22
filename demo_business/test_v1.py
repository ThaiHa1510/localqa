import io
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile

from campaigns import install, examples, SAMPLE, aggregate
from db_v1 import ROOT, initialize, connect
from import_crm_csv import import_leads
from metrics_v1 import monthly_report, close_period, verify_report, vat
from reporting import render_markdown
from scale_demo import generate


class V1(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.path=initialize(self.folder/'demo.sqlite3')

    def insert(self,sql):
        with closing(connect(self.path,True)) as db, db:
            db.execute(sql)

    def report(self,period='2026-11',cut=None):
        return monthly_report(self.path,period,cut)

    def test_non_destructive_migration(self):
        src=self.folder/'legacy.sqlite3'
        with closing(sqlite3.connect(src)) as db:
            for f in ['schema','seed']:
                db.executescript((ROOT/f'sql/{f}.sql').read_text())
            db.execute("INSERT INTO customers VALUES('x','x','demo','2025-01-01')")
            db.commit()
        raw=src.read_bytes()
        dest=initialize(self.folder/'new.sqlite3',src)
        with closing(connect(dest)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM customers').fetchone()[0],7)
        self.assertEqual(raw,src.read_bytes())
        with self.assertRaises(FileExistsError):
            initialize(dest)
        self.assertEqual(monthly_report(dest,'2026-11'),self.report())

    def test_cohort_cut(self):
        a,b=self.report(),self.report(cut='2026-12-06')
        self.assertEqual((a['crm']['cohort_win_rate_percent'],b['crm']['cohort_win_rate_percent']),('20.00','40.00'))
        self.assertEqual(a['finance'],b['finance'])
        self.assertEqual(a['crm']['unknown_status'],1)
        self.assertEqual(a['crm']['qualified_leads'],2)
        self.assertEqual(a['crm']['by_source'][0]['won'],0)
        self.assertEqual(self.report(cut='2026-11-09')['finance']['issued_net_vnd'],200000000)
        self.assertEqual(self.report(cut='2026-11-09')['crm']['new_leads'],2)
        for cut in ('2026-10-31','2026-11-31'):
            with self.assertRaises(ValueError):
                self.report(cut=cut)

    def test_known_loss(self):
        self.insert("INSERT INTO loss_dates VALUES('LED-006','2026-11-22')")
        self.assertEqual(self.report()['crm']['lost_from_cohort'],1)
        self.assertEqual(self.report(cut='2026-11-21')['crm']['lost_from_cohort'],0)

    def test_empty_period(self):
        r=self.report('2024-02')
        self.assertIsNone(r['crm']['cohort_win_rate_percent'])
        self.assertIn('N/A',render_markdown(r))
        self.assertEqual(r['finance']['ar_vnd'],0)

    def test_debt(self):
        f=self.report('2026-12')['finance']
        self.assertEqual(f['issued_net_vnd'],200000000)
        self.assertEqual(f['cash_collected_vnd'],237000000)
        self.assertEqual(f['ar_vnd'],236000000)
        self.assertEqual(f['overdue_vnd'],115000000)
        self.assertEqual(f['aging_vnd']['current'],121000000)
        self.assertEqual(self.report('2026-12','2026-12-20')['finance']['overdue_vnd'],0)
        self.assertEqual(self.report('2026-12','2026-12-21')['finance']['overdue_vnd'],165000000)
        self.assertEqual(self.report('2027-05')['finance']['aging_vnd']['days_91_plus'],236000000)

    def test_rounding_credits_and_multiple_refunds(self):
        self.assertEqual(vat(100005,1000),10001)
        self.assertEqual(vat(100004,1000),10000)
        self.insert("INSERT INTO invoices VALUES('i','CUS-001','2026-12-20','2026-12-30',5,1000,'issued')")
        self.insert("INSERT INTO credit_notes VALUES('n','i','2026-12-25',1)")
        self.insert("INSERT INTO credit_notes VALUES('x','INV-001','2026-12-25',10000000)")
        self.insert("INSERT INTO refunds VALUES('r','PAY-001','2026-12-26',2000000)")
        self.insert("INSERT INTO refunds VALUES('t','PAY-001','2026-12-26',3000000)")
        f=self.report('2026-12')['finance']
        self.assertEqual(f['credit_vat_vnd'],1000001)
        self.assertEqual(f['customer_credit_vnd'],6000000)
        self.assertEqual(f['cash_net_vnd'],232000000)
        self.assertEqual(f['ar_vnd'],236000004)
        self.assertEqual(self.report()['finance']['refunds_vnd'],0)

    def test_stop_invalid_money(self):
        for sql in ["INSERT INTO refunds VALUES('r','PAY-001','2026-12-01',132000001)",
                    "INSERT INTO credit_notes VALUES('c','INV-003','2026-12-01',150000001)",
                    "INSERT INTO payments VALUES('p','INV-006','2026-12-25',100)",
                    "INSERT INTO payments VALUES('p','INV-002','2026-10-25',100)"]:
            with closing(connect(self.path,True)) as db:
                from controls import check_sources
                db.execute(sql)
                with self.assertRaises(ValueError):
                    check_sources(db)
                db.rollback()

    def test_lock(self):
        r=close_period(self.path,'2026-11')
        for sql in ["DELETE FROM payments WHERE payment_id='PAY-001'",
                    "UPDATE invoices SET status='void' WHERE invoice_id='INV-002'",
                    "INSERT INTO payments VALUES('p','INV-003','2026-11-29',100)",
                    "DELETE FROM closed_periods"]:
            with self.assertRaises(sqlite3.IntegrityError):
                self.insert(sql)
        self.insert("INSERT INTO payments VALUES('p','INV-003','2026-12-01',100)")
        self.assertEqual(r,self.report())
        with self.assertRaises(ValueError):
            close_period(self.path,'2026-11')

    def test_verify_tampering(self):
        r=self.report()
        self.assertTrue(verify_report(self.path,r))
        r['finance']['issued_gross_vnd']+=1
        with self.assertRaises(ValueError):
            verify_report(self.path,r)

    def test_csv_rollback(self):
        path=self.folder/'lead.csv'
        source=(ROOT/'imports/leads_example.csv').read_text()
        path.write_text(source.strip()+'\n'+source.splitlines()[1]+'\n')
        with self.assertRaises(sqlite3.IntegrityError):
            import_leads(self.path,path)
        path.write_text(source.replace('2027-01-04','2027-02-31'))
        with self.assertRaises(ValueError):
            import_leads(self.path,path)
        self.assertEqual(import_leads(self.path,ROOT/'imports/leads_example.csv'),1)

    def test_open_data_isolation(self):
        before=self.report()
        with closing(connect(self.path,True)) as db,db:
            counts=install(db,SAMPLE)
            self.assertEqual(counts,dict(groups=328,observations=8358,yes=284))
            self.assertEqual(install(db,SAMPLE),counts)
            splits=examples(db)
            self.assertEqual([len(s) for s in splits.values()],[204,36,36])
            seen=set()
            for split in splits.values():
                days={r['messages'][1]['content'].split('UCI222/')[1][:5] for r in split}
                self.assertFalse(seen & days)
                seen.update(days)
        self.assertEqual(before,self.report())

    def test_raw_uci_nested_zip(self):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            z.writestr('bank-full.csv','"month";"day";"campaign";"y"\n"may";5;1;"yes"\n')
        path=self.folder/'bank.zip'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('bank.zip',buf.getvalue())
        self.assertEqual(aggregate(path),[(5,5,1,0,1)])

    def test_scale_smoke(self):
        path=generate(self.folder/'scale.db',100,1500)
        self.assertTrue(all(monthly_report(path,'2025-06')['audit'].values()))
