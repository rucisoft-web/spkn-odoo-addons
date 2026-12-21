from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged("post_install", "-at_install")
class TestConsignment(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id += cls.env.ref("spkn_book_title.group_spkn_manager")
        cls.warehouse = cls.env["stock.warehouse"].search([("company_id", "=", cls.env.company.id)], limit=1)
        cls.store = cls.env["res.partner"].create({"name": "Toko Buku Gramedia Merdeka",
                                                   "spkn_consignment_fee_pct": 30})
        cls.book = cls.env["product.product"].create({
            "name": "Atlas Indonesia", "is_storable": True, "list_price": 50_000,
            "property_account_income_id": cls.company_data["default_account_revenue"].id,
        })
        cls.env["stock.quant"]._update_available_quantity(cls.book, cls.warehouse.lot_stock_id, 100)

    def test_flow(self):
        self.store.action_spkn_create_consignment_location()
        location = self.store.spkn_consignment_location_id
        self.assertEqual(location.usage, "internal")
        self.assertEqual(location.location_id.name, "Konsinyasi")

        action = self.store.action_spkn_consignment_send()
        ctx = action["context"]
        picking = self.env["stock.picking"].create({
            "picking_type_id": ctx["default_picking_type_id"],
            "location_id": ctx["default_location_id"],
            "location_dest_id": ctx["default_location_dest_id"],
            "partner_id": self.store.id,
            "move_ids": [(0, 0, {
                "name": "Atlas", "product_id": self.book.id, "product_uom_qty": 40,
                "product_uom": self.book.uom_id.id,
                "location_id": ctx["default_location_id"],
                "location_dest_id": ctx["default_location_dest_id"],
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        picking.move_ids.picked = True
        picking.button_validate()
        self.assertEqual(self.env["stock.quant"]._get_available_quantity(self.book, location), 40)

        report = self.env["spkn.consignment.sale"].create({"partner_id": self.store.id})
        self.assertEqual(report.location_id, location)
        report.action_load_stock()
        self.assertEqual(report.line_ids.qty_on_hand, 40)
        report.line_ids.quantity = 15
        self.assertEqual(report.line_ids.discount, 30)
        self.assertAlmostEqual(report.amount_total, 15 * 50_000 * 0.7)
        report.action_confirm()
        self.assertEqual(report.state, "done")
        self.assertEqual(report.picking_id.state, "done")
        self.assertEqual(self.env["stock.quant"]._get_available_quantity(self.book, location), 25)

        report.action_create_invoice()
        invoice = report.invoice_id
        self.assertEqual(report.state, "invoiced")
        self.assertEqual(invoice.partner_id, self.store)
        self.assertAlmostEqual(invoice.amount_untaxed, 525_000)
