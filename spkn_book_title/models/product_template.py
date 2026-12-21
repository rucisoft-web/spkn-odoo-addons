from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = "product.template"

    spkn_title_id = fields.Many2one(
        "spkn.book.title", "Judul Buku", index=True, copy=False
    )
    spkn_is_paper = fields.Boolean(
        "Kertas", help="Bahan kertas: gramatur dan ukuran plano dipakai kalkulator cetak."
    )
    spkn_paper_gsm = fields.Float("Gramatur (gsm)")
    spkn_plano_width_cm = fields.Float("Lebar Plano (cm)", default=65.0)
    spkn_plano_height_cm = fields.Float("Tinggi Plano (cm)", default=100.0)
    spkn_sheets_per_ream = fields.Integer("Lembar per Rim", default=500)
    spkn_sheet_weight_kg = fields.Float(
        "Berat per Lembar (kg)",
        compute="_compute_spkn_sheet_weight",
        digits=(16, 6),
        store=True,
    )

    @api.depends("spkn_paper_gsm", "spkn_plano_width_cm", "spkn_plano_height_cm")
    def _compute_spkn_sheet_weight(self):
        for tmpl in self:
            area_m2 = (tmpl.spkn_plano_width_cm / 100.0) * (tmpl.spkn_plano_height_cm / 100.0)
            tmpl.spkn_sheet_weight_kg = area_m2 * tmpl.spkn_paper_gsm / 1000.0

    def spkn_kg_to_sheets(self, kg):
        """Konversi berat kertas (kg, misalnya kertas roll) ke jumlah lembar plano."""
        self.ensure_one()
        if not self.spkn_sheet_weight_kg:
            return 0.0
        return kg / self.spkn_sheet_weight_kg

    def spkn_sheets_to_kg(self, sheets):
        self.ensure_one()
        return sheets * self.spkn_sheet_weight_kg
