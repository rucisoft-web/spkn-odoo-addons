from odoo.exceptions import UserError, ValidationError
from odoo.tests import Form, tagged

from .common import SpknMrpCommon


@tagged("post_install", "-at_install")
class TestMrpPrint(SpknMrpCommon):
    def test_allowance_from_operations(self):
        paper_line = self.bom.bom_line_ids.filtered(lambda l: l.product_id == self.paper)
        plate_line = self.bom.bom_line_ids.filtered(lambda l: l.product_id == self.plate)
        # bahan di operasi cetak menanggung rusak cetak (3%) + jilid (2%)
        self.assertAlmostEqual(paper_line.spkn_allowance_pct, 5.0)
        self.assertEqual(plate_line.spkn_allowance_pct, 0.0)

    def test_fixed_qty_and_allowance_on_mo(self):
        mo = self._create_mo(1000)
        paper_move = mo.move_raw_ids.filtered(lambda m: m.product_id == self.paper)
        plate_move = mo.move_raw_ids.filtered(lambda m: m.product_id == self.plate)
        self.assertAlmostEqual(paper_move.product_uom_qty, 4200.0)  # 4 x 1000 x 1,05
        self.assertAlmostEqual(plate_move.product_uom_qty, 8.0)  # tetap per order

        mo.action_confirm()
        wizard = Form(self.env["change.production.qty"].with_context(default_mo_id=mo.id))
        wizard.product_qty = 2000
        wizard.save().change_prod_qty()
        plate_move = mo.move_raw_ids.filtered(lambda m: m.product_id == self.plate)
        paper_move = mo.move_raw_ids.filtered(lambda m: m.product_id == self.paper)
        self.assertAlmostEqual(plate_move.product_uom_qty, 8.0)
        self.assertAlmostEqual(paper_move.product_uom_qty, 8400.0)

    def test_print_number_and_lot(self):
        mo1 = self._create_mo(500)
        mo1.action_confirm()
        mo2 = self._create_mo(500)
        mo2.action_confirm()
        self.assertEqual(mo1.spkn_print_number, 1)
        self.assertEqual(mo2.spkn_print_number, 2)
        self.assertEqual(self.title.last_print_number, 2)
        self.assertEqual(mo1.spkn_order_type, "reprint")
        mo2.action_generate_serial()
        self.assertRegex(mo2.lot_producing_id.name, r"^JDL007-C02-\d{4}$")

    def test_proof_blocks_print_start(self):
        mo = self._create_mo(100)
        mo.action_confirm()
        wo_print = mo.workorder_ids.filtered(lambda w: w.workcenter_id == self.wc_print)
        wo_bind = mo.workorder_ids.filtered(lambda w: w.workcenter_id == self.wc_bind)
        with self.assertRaises(UserError):
            wo_print.button_start()
        wo_bind.button_start()  # jilid tidak butuh proof
        mo.action_spkn_proof_approve()
        self.assertEqual(mo.spkn_proof_state, "approved")
        wo_print.button_start()
        self.assertEqual(wo_print.state, "progress")

    def test_close_requires_time_logs(self):
        mo = self._create_mo(10)
        mo.action_confirm()
        mo.action_spkn_proof_approve()
        mo.qty_producing = 10
        mo.action_generate_serial()
        with self.assertRaises(UserError):
            mo.button_mark_done()
        for wo in mo.workorder_ids:
            wo.button_start()
            wo.button_finish()
        mo.button_mark_done()
        self.assertEqual(mo.state, "done")
        self.assertEqual(mo.move_finished_ids.filtered(lambda m: m.product_id == self.book).quantity, 10)

    def test_reject_abnormal(self):
        mo = self._create_mo(1000)
        mo.action_confirm()
        wo = mo.workorder_ids.filtered(lambda w: w.workcenter_id == self.wc_print)
        wo.write({"spkn_qty_good": 950, "spkn_qty_rejected": 50})
        # normal 3% x 1000 = 30, sisanya 20 di atas normal
        self.assertAlmostEqual(wo.spkn_qty_rejected_abnormal, 20.0)
        self.assertAlmostEqual(mo.spkn_qty_rejected_abnormal, 20.0)

    def test_negative_stock_blocked(self):
        product = self.env["product.product"].create({"name": "Tinta", "is_storable": True})
        customer = self.env.ref("stock.stock_location_customers")
        picking = self.env["stock.picking"].create({
            "picking_type_id": self.env.ref("stock.picking_type_out").id,
            "location_id": self.stock_loc.id,
            "location_dest_id": customer.id,
            "move_ids": [(0, 0, {
                "name": "Tinta", "product_id": product.id, "product_uom_qty": 5,
                "product_uom": product.uom_id.id, "location_id": self.stock_loc.id,
                "location_dest_id": customer.id,
            })],
        })
        picking.action_confirm()
        picking.move_ids.quantity = 5
        picking.move_ids.picked = True
        with self.assertRaises(ValidationError):
            picking.button_validate()
        self.env.company.spkn_block_negative_stock = False
        picking.button_validate()
        self.assertEqual(picking.state, "done")
