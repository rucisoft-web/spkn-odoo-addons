from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    spkn_bpjs_kes_cap = fields.Float(
        "Batas Upah BPJS Kesehatan", default=12_000_000,
        help="Batas atas upah untuk iuran BPJS Kesehatan (Perpres 64/2020).",
    )
    spkn_bpjs_jp_cap = fields.Float(
        "Batas Upah Jaminan Pensiun", default=10_547_400,
        help="Batas upah JP. BPJS Ketenagakerjaan menyesuaikan angka ini setiap Maret.",
    )
    spkn_bpjs_jkk_rate = fields.Float(
        "Tarif JKK (%)", default=0.24, digits=(16, 2),
        help="Sesuai tingkat risiko lingkungan kerja: 0,24 / 0,54 / 0,89 / 1,27 / 1,74.",
    )


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    spkn_bpjs_kes_cap = fields.Float(related="company_id.spkn_bpjs_kes_cap", readonly=False)
    spkn_bpjs_jp_cap = fields.Float(related="company_id.spkn_bpjs_jp_cap", readonly=False)
    spkn_bpjs_jkk_rate = fields.Float(related="company_id.spkn_bpjs_jkk_rate", readonly=False)
