from odoo import fields, models


class SpknBookTitle(models.Model):
    _inherit = "spkn.book.title"

    royalty_ids = fields.One2many("spkn.book.title.royalty", "title_id", "Royalti")


class SpknBookTitleRoyalty(models.Model):
    _name = "spkn.book.title.royalty"
    _description = "Tarif Royalti Judul"

    title_id = fields.Many2one("spkn.book.title", required=True, ondelete="cascade")
    partner_id = fields.Many2one("res.partner", "Penulis / Penerima", required=True)
    rate_pct = fields.Float("Tarif (%)", required=True, default=10.0)
    basis = fields.Selection(
        [
            ("net", "Penjualan bersih (nilai faktur)"),
            ("list", "Harga jual katalog x jumlah"),
        ],
        "Dasar Royalti",
        required=True,
        default="net",
    )
    date_start = fields.Date("Berlaku Mulai")
    date_end = fields.Date("Berlaku Sampai")

    _sql_constraints = [
        ("rate_positive", "CHECK(rate_pct >= 0 AND rate_pct <= 100)", "Tarif royalti 0 sampai 100%."),
    ]
