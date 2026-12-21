from odoo import _, api, fields, models
from odoo.exceptions import UserError


class MrpWorkorder(models.Model):
    _inherit = "mrp.workorder"

    spkn_qty_good = fields.Float("Jumlah Jadi", digits="Product Unit of Measure", copy=False)
    spkn_qty_rejected = fields.Float("Jumlah Rusak", digits="Product Unit of Measure", copy=False)
    spkn_reject_reason = fields.Char("Alasan Rusak", copy=False)
    spkn_scrap_pct = fields.Float(related="operation_id.spkn_scrap_pct", string="Rusak Normal (%)")
    spkn_qty_rejected_abnormal = fields.Float(
        "Rusak di Atas Normal",
        compute="_compute_spkn_qty_rejected_abnormal",
        store=True,
        digits="Product Unit of Measure",
    )
    spkn_operator_ids = fields.Many2many(
        "res.users", string="Operator", compute="_compute_spkn_operator_ids"
    )
    spkn_proof_state = fields.Selection(related="production_id.spkn_proof_state")

    @api.depends("spkn_qty_rejected", "spkn_qty_good", "operation_id.spkn_scrap_pct")
    def _compute_spkn_qty_rejected_abnormal(self):
        for wo in self:
            base = (wo.spkn_qty_good + wo.spkn_qty_rejected) or wo.qty_production
            normal = base * (wo.operation_id.spkn_scrap_pct or 0.0) / 100.0
            wo.spkn_qty_rejected_abnormal = max(wo.spkn_qty_rejected - normal, 0.0)

    @api.depends("time_ids.user_id")
    def _compute_spkn_operator_ids(self):
        for wo in self:
            wo.spkn_operator_ids = wo.time_ids.user_id

    def button_start(self, raise_on_invalid_state=False):
        for wo in self:
            if (
                wo.workcenter_id.spkn_requires_proof
                and wo.production_id.spkn_proof_state not in ("approved", "none")
            ):
                raise UserError(
                    _(
                        "Perintah kerja %(wo)s belum bisa dimulai: proof order %(mo)s "
                        "belum disetujui.",
                        wo=wo.name,
                        mo=wo.production_id.name,
                    )
                )
        return super().button_start(raise_on_invalid_state=raise_on_invalid_state)
