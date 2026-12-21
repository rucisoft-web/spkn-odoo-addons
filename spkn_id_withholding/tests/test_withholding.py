import base64

from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install_l10n", "post_install", "-at_install")
class TestWithholding(AccountTestInvoicingCommon):
    @classmethod
    @AccountTestInvoicingCommon.setup_chart_template("id")
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.company.partner_id.with_context(no_vat_validation=True).vat = "0123456789012345"
        cls.company.spkn_wht_nitku = "0123456789012345000000"
        cls.company.spkn_wht_payable42_account_id = cls.company_data["default_account_payable"].copy(
            {"code": "21210090", "name": "Utang PPh 4(2)", "account_type": "liability_current"}
        )
        cls.company.action_spkn_create_wht_taxes()
        cls.tax_pph23 = cls.env["account.tax"].search([
            ("name", "=", "PPh 23 Jasa 2%"), ("company_id", "=", cls.company.id),
        ])
        cls.tax_pph23.spkn_tax_object_code = "24-104-14"
        cls.vendor = cls.env["res.partner"].with_context(no_vat_validation=True).create(
            {"name": "CV Jilid Benang", "vat": "0987654321098765"}
        )

    def test_taxes_created(self):
        self.assertEqual(self.tax_pph23.amount, -2.0)
        self.assertEqual(self.tax_pph23.spkn_wht_type, "pph23")
        tax_line = self.tax_pph23.invoice_repartition_line_ids.filtered(lambda r: r.repartition_type == "tax")
        self.assertEqual(tax_line.account_id.code, "21210020")
        sewa = self.env["account.tax"].search([
            ("name", "like", "PPh 4(2) Sewa"), ("company_id", "=", self.company.id),
        ])
        self.assertEqual(sewa.spkn_tax_object_code, "28-403-01")

    def _vendor_bill(self, amount=10_000_000):
        bill = self.init_invoice(
            "in_invoice", partner=self.vendor, invoice_date="2027-07-15",
            amounts=[amount], taxes=self.tax_pph23, post=False,
        )
        bill.ref = "INV-JB-001"
        bill.action_post()
        return bill

    def test_slip_from_vendor_bill_and_export(self):
        bill = self._vendor_bill()
        self.assertAlmostEqual(bill.amount_total, 9_800_000)
        slip = bill.spkn_wht_slip_ids
        self.assertEqual(len(slip), 1)
        self.assertEqual(slip.state, "draft")
        self.assertEqual(slip.wht_type, "pph23")
        self.assertAlmostEqual(slip.base_amount, 10_000_000)
        self.assertAlmostEqual(slip.amount, 200_000)
        self.assertEqual(slip.rate, 2.0)
        self.assertEqual((slip.period_month, slip.period_year), (7, 2027))
        self.assertEqual(slip.partner_tin, "0987654321098765")
        self.assertEqual(slip.document_number, "INV-JB-001")

        # tagihan bisa dikembalikan ke draf selama bukti potong masih draf
        bill.button_draft()
        self.assertFalse(bill.spkn_wht_slip_ids)
        bill.action_post()
        slip = bill.spkn_wht_slip_ids
        slip.action_post()
        with self.assertRaises(UserError):
            bill.button_draft()

        wizard = self.env["spkn.withholding.export"].create({"period_month": 7, "period_year": 2027})
        wizard.action_export()
        self.assertEqual(wizard.slip_count, 1)
        self.assertEqual(slip.state, "exported")
        root = etree.fromstring(base64.b64decode(wizard.file_data))
        self.assertEqual(root.tag, "BpuBulk")
        self.assertEqual(root.findtext("TIN"), "0123456789012345")
        bpu = root.find("ListOfBpu/Bpu")
        self.assertEqual(bpu.findtext("TaxObjectCode"), "24-104-14")
        self.assertEqual(bpu.findtext("TaxBase"), "10000000")
        self.assertEqual(bpu.findtext("Rate"), "2")
        self.assertEqual(bpu.findtext("CounterpartTin"), "0987654321098765")
        self.assertEqual(bpu.findtext("IDPlaceOfBusinessActivity"), "0123456789012345000000")
        with self.assertRaises(UserError):
            slip.action_cancel()

    def test_export_requires_object_code(self):
        self.tax_pph23.spkn_tax_object_code = False
        self._vendor_bill().spkn_wht_slip_ids.action_post()
        wizard = self.env["spkn.withholding.export"].create({"period_month": 7, "period_year": 2027})
        with self.assertRaises(UserError):
            wizard.action_export()

    def test_customer_withholding(self):
        prepaid = self.env["account.account"].search([
            ("code", "=", "11510030"), ("company_ids", "in", self.company.id),
        ])
        self.company.spkn_wht_prepaid23_account_id = prepaid
        invoice = self.init_invoice(
            "out_invoice", partner=self.partner_a, invoice_date="2027-07-20",
            amounts=[5_000_000], taxes=self.env["account.tax"], post=True,
        )
        action = invoice.action_spkn_customer_withholding()
        slip = self.env["spkn.withholding.slip"].with_context(**action["context"]).create({})
        self.assertEqual(slip.direction, "received")
        self.assertAlmostEqual(slip.amount, 100_000)
        slip.action_post()
        entry = slip.settle_move_id
        self.assertEqual(entry.state, "posted")
        self.assertAlmostEqual(
            sum(entry.line_ids.filtered(lambda l: l.account_id == prepaid).mapped("debit")), 100_000
        )
        self.assertAlmostEqual(invoice.amount_residual, 4_900_000)
        slip.action_cancel()
        self.assertEqual(entry.state, "cancel")
        self.assertAlmostEqual(invoice.amount_residual, 5_000_000)
