from odoo import fields, models

WHT_TYPES = [
    ("pph21", "PPh 21"),
    ("pph22", "PPh 22"),
    ("pph23", "PPh 23"),
    ("pph4_2", "PPh 4 ayat (2)"),
    ("pph15", "PPh 15"),
    ("pph26", "PPh 26"),
]


class AccountTax(models.Model):
    _inherit = "account.tax"

    spkn_wht_type = fields.Selection(
        WHT_TYPES,
        "Jenis PPh Potong",
        help="Pajak bertanda jenis PPh membuat bukti potong saat tagihan diposting.",
    )
    spkn_tax_object_code = fields.Char(
        "Kode Objek Pajak", help="Kode objek pajak e-Bupot, contoh 28-403-01."
    )
