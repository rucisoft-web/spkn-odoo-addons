from odoo import api, fields, models


class MrpBom(models.Model):
    _inherit = "mrp.bom"

    spkn_title_id = fields.Many2one(
        related="product_tmpl_id.spkn_title_id", string="Judul Buku", store=True
    )
    spkn_estimate_ref = fields.Char("Kalkulasi Asal", copy=False)


class MrpBomLine(models.Model):
    _inherit = "mrp.bom.line"

    spkn_fixed_qty = fields.Boolean(
        "Jumlah Tetap per Order",
        help="Jumlah komponen tidak dikalikan jumlah produksi "
        "(misalnya plat dan bahan set-up mesin).",
    )
    spkn_allowance_pct = fields.Float(
        "Cadangan Rusak (%)",
        compute="_compute_spkn_allowance_pct",
        store=True,
        readonly=False,
        digits=(16, 2),
        help="Tambahan bahan untuk rusak normal. Default: jumlah persen rusak "
        "operasi tempat bahan dipakai dan semua operasi sesudahnya.",
    )

    @api.depends(
        "operation_id",
        "operation_id.sequence",
        "bom_id.operation_ids.spkn_scrap_pct",
        "bom_id.operation_ids.sequence",
        "spkn_fixed_qty",
    )
    def _compute_spkn_allowance_pct(self):
        for line in self:
            if line.spkn_fixed_qty or not line.operation_id:
                line.spkn_allowance_pct = 0.0
                continue
            ops = line.bom_id.operation_ids.filtered(
                lambda o, op=line.operation_id: (o.sequence, o.id) >= (op.sequence, op.id)
            )
            line.spkn_allowance_pct = sum(ops.mapped("spkn_scrap_pct"))
