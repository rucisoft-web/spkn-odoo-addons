from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    spkn_block_negative_stock = fields.Boolean(
        "Blokir Stok Negatif",
        default=True,
        help="Tolak pemindahan yang membuat stok di lokasi internal menjadi minus.",
    )
    spkn_require_complete_close = fields.Boolean(
        "Wajib Jam Kerja Lengkap Sebelum Order Ditutup",
        default=True,
        help="Perintah produksi tidak bisa diselesaikan bila ada perintah kerja "
        "tanpa catatan waktu.",
    )


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    spkn_block_negative_stock = fields.Boolean(
        related="company_id.spkn_block_negative_stock", readonly=False
    )
    spkn_require_complete_close = fields.Boolean(
        related="company_id.spkn_require_complete_close", readonly=False
    )
