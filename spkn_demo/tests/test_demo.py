from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestDemoData(TransactionCase):
    def test_demo_records(self):
        title = self.env["spkn.book.title"].search([("code", "=", "JDL001")])
        self.assertEqual(title.name, "Atlas Jawa Barat")
        self.assertGreaterEqual(title.last_print_number, 3)
        self.assertTrue(self.env["spkn.print.estimate"].search_count([("state", "=", "quoted")]))
        self.assertTrue(self.env["spkn.consignment.sale"].search_count([("state", "=", "invoiced")]))
        self.assertTrue(self.env["spkn.royalty.statement"].search_count([]))
        self.assertEqual(
            self.env["spkn.withholding.slip"].search_count([("state", "=", "posted")]), 2
        )
        slip = self.env["hr.payslip"].search([("employee_id.name", "=", "Budi Santoso")])
        self.assertTrue(slip.line_ids.filtered(lambda l: l.code == "PPH21"))
