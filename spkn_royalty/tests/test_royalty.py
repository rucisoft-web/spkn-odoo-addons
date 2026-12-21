from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestRoyalty(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id += cls.env.ref("spkn_book_title.group_spkn_manager")
        cls.author = cls.env["res.partner"].create({"name": "Dr. Penulis"})
        cls.title = cls.env["spkn.book.title"].create({
            "name": "Sejarah Sunda", "code": "SJS01",
            "royalty_ids": [(0, 0, {"partner_id": cls.author.id, "rate_pct": 10, "basis": "net"})],
        })
        cls.title.action_create_product()
        cls.book = cls.title.product_id
        cls.book.list_price = 80_000
        cls.env.company.spkn_royalty_expense_account_id = cls.company_data["default_account_expense"]

    def _invoice(self, move_type, qty, price, date):
        return self.env["account.move"].create({
            "move_type": move_type,
            "partner_id": self.partner_a.id,
            "invoice_date": date,
            "invoice_line_ids": [(0, 0, {
                "product_id": self.book.id, "quantity": qty, "price_unit": price, "tax_ids": [(5, 0, 0)],
            })],
        })

    def test_statement(self):
        self._invoice("out_invoice", 100, 60_000, "2027-08-10").action_post()
        self._invoice("out_refund", 10, 60_000, "2027-08-20").action_post()
        self._invoice("out_invoice", 50, 60_000, "2027-10-01").action_post()  # di luar periode
        self._invoice("out_invoice", 50, 60_000, "2027-08-15")  # draf, tidak dihitung

        wizard = self.env["spkn.royalty.generate"].create({"date_from": "2027-07-01", "date_to": "2027-09-30"})
        wizard.action_generate()
        stmt = self.env["spkn.royalty.statement"].search([("partner_id", "=", self.author.id)])
        self.assertEqual(len(stmt), 1)
        line = stmt.line_ids
        self.assertEqual(line.qty_sold, 90)
        self.assertAlmostEqual(line.amount_sales, 5_400_000)
        self.assertAlmostEqual(line.royalty_amount, 540_000)

        self.title.royalty_ids.basis = "list"
        stmt.action_compute()
        self.assertAlmostEqual(stmt.amount_total, 90 * 80_000 * 0.10)

        stmt.action_confirm()
        stmt.action_create_bill()
        self.assertEqual(stmt.state, "billed")
        self.assertEqual(stmt.bill_id.move_type, "in_invoice")
        self.assertEqual(stmt.bill_id.partner_id, self.author)
        self.assertAlmostEqual(stmt.bill_id.amount_total, 720_000)
