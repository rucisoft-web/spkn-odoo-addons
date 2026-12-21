from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SpknShopfloorFinish(models.TransientModel):
    _name = "spkn.shopfloor.finish"
    _description = "Selesaikan Operasi di Lantai Produksi"

    workorder_id = fields.Many2one("mrp.workorder", required=True, readonly=True)
    product_uom_id = fields.Many2one(related="workorder_id.product_uom_id")
    qty_expected = fields.Float(related="workorder_id.qty_remaining", string="Target")
    qty_good = fields.Float("Jumlah Jadi", digits="Product Unit of Measure")
    qty_rejected = fields.Float("Jumlah Rusak", digits="Product Unit of Measure")
    reject_reason = fields.Char("Alasan Rusak")
    close_operation = fields.Boolean(
        "Operasi Selesai",
        default=True,
        help="Kosongkan untuk mencatat hasil sebagian lalu menjeda operasi.",
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        wo = self.env["mrp.workorder"].browse(
            res.get("workorder_id") or self.env.context.get("active_id")
        )
        if wo:
            res["workorder_id"] = wo.id
            if "qty_good" in fields_list:
                res["qty_good"] = wo.qty_remaining
        return res

    def action_confirm(self):
        self.ensure_one()
        if self.qty_good < 0 or self.qty_rejected < 0:
            raise UserError(_("Jumlah tidak boleh negatif."))
        if self.qty_rejected and not self.reject_reason:
            raise UserError(_("Isi alasan rusak."))
        wo = self.workorder_id
        reasons = [r for r in (wo.spkn_reject_reason, self.reject_reason) if r]
        wo.write({
            "spkn_qty_good": wo.spkn_qty_good + self.qty_good,
            "spkn_qty_rejected": wo.spkn_qty_rejected + self.qty_rejected,
            "spkn_reject_reason": "; ".join(reasons) or False,
        })
        if self.qty_rejected:
            wo.production_id.message_post(
                body=_(
                    "%(op)s: %(qty)s %(uom)s rusak (%(reason)s).",
                    op=wo.name, qty=self.qty_rejected,
                    uom=wo.product_uom_id.name, reason=self.reject_reason,
                )
            )
        if self.close_operation:
            wo.button_finish()
        else:
            wo.button_pending()
        return {"type": "ir.actions.act_window_close"}
