from odoo.tests import tagged

from odoo.addons.spkn_mrp_print.tests.common import SpknMrpCommon


@tagged("post_install", "-at_install")
class TestShopfloor(SpknMrpCommon):
    def test_finish_wizard(self):
        mo = self._create_mo(1000)
        mo.action_confirm()
        mo.action_spkn_proof_approve()
        wo = mo.workorder_ids.filtered(lambda w: w.workcenter_id == self.wc_print)
        wo.button_start()
        wizard = self.env["spkn.shopfloor.finish"].with_context(active_id=wo.id).create({
            "qty_good": 980, "qty_rejected": 20, "reject_reason": "Register meleset",
        })
        self.assertEqual(wizard.workorder_id, wo)
        wizard.action_confirm()
        self.assertEqual(wo.state, "done")
        self.assertEqual(wo.spkn_qty_good, 980)
        self.assertEqual(wo.spkn_qty_rejected, 20)
        self.assertEqual(wo.spkn_reject_reason, "Register meleset")
        self.assertTrue(wo.time_ids)

    def test_partial_then_pause(self):
        mo = self._create_mo(100)
        mo.action_confirm()
        wo = mo.workorder_ids.filtered(lambda w: w.workcenter_id == self.wc_bind)
        wo.button_start()
        self.env["spkn.shopfloor.finish"].create({
            "workorder_id": wo.id, "qty_good": 40, "close_operation": False,
        }).action_confirm()
        self.assertNotEqual(wo.state, "done")
        self.assertFalse(wo.is_user_working)
        self.assertEqual(wo.spkn_qty_good, 40)
