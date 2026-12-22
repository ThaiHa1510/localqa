import tempfile, unittest
from pathlib import Path
from setup_database import create_database
from reporting import monthly_report, render_markdown

class ReportingTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)/'test.sqlite3'
        create_database(self.path)
    def test_november_is_exact(self):
        result = monthly_report(self.path, '2026-11')
        self.assertEqual(result['crm']['new_leads'], 5)
        self.assertEqual(result['crm']['won_from_cohort'], 1)
        self.assertEqual(monthly_report(self.path, '2026-11','2026-12-06')['crm']['won_from_cohort'], 2)
        self.assertEqual(result['crm']['won_leads'], 3)
        self.assertEqual(result['finance']['issued_net_vnd'], 350000000)
        self.assertEqual(result['finance']['output_vat_vnd'], 35000000)
        self.assertEqual(result['finance']['issued_gross_vnd'], 385000000)
        self.assertEqual(result['finance']['cash_collected_vnd'], 132000000)
    def test_render_declares_limits(self):
        self.assertIn('mô phỏng', render_markdown(monthly_report(self.path, '2026-11')))
    def test_month_validation(self):
        with self.assertRaises(ValueError):
            monthly_report(self.path, 'Nov-2026')
