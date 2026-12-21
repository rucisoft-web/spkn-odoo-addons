from odoo import _, fields, models
from odoo.exceptions import UserError


class SpknRoyaltyGenerate(models.TransientModel):
    _name = "spkn.royalty.generate"
    _description = "Hitung Royalti Semua Penulis"

    date_from = fields.Date("Dari", required=True)
    date_to = fields.Date("Sampai", required=True)

    def action_generate(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(_("Tanggal awal harus sebelum tanggal akhir."))
        statements = self.env["spkn.royalty.statement"]._generate_for_period(self.date_from, self.date_to)
        return {
            "type": "ir.actions.act_window",
            "name": _("Laporan Royalti"),
            "res_model": "spkn.royalty.statement",
            "view_mode": "list,form",
            "domain": [("id", "in", statements.ids)],
        }
