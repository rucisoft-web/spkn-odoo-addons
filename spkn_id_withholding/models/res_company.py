from odoo import _, fields, models
from odoo.exceptions import UserError

# (xml key, nama, jenis, tarif, kode objek pajak, kode akun l10n_id utang PPh)
DEFAULT_WHT_TAXES = [
    ("pph23_jasa", "PPh 23 Jasa 2%", "pph23", 2.0, False, "21210020"),
    ("pph23_sewa", "PPh 23 Sewa Harta 2%", "pph23", 2.0, False, "21210020"),
    ("pph23_royalti", "PPh 23 Royalti 15%", "pph23", 15.0, False, "21210020"),
    ("pph42_sewa", "PPh 4(2) Sewa Tanah/Bangunan 10%", "pph4_2", 10.0, "28-403-01", False),
    ("pph21_bukan_pegawai", "PPh 21 Bukan Pegawai", "pph21", 2.5, False, "21210010"),
]


class ResCompany(models.Model):
    _inherit = "res.company"

    spkn_wht_nitku = fields.Char(
        "NITKU Pemotong",
        help="Nomor Identitas Tempat Kegiatan Usaha (22 digit: NPWP 16 digit + 6 digit TKU).",
    )
    spkn_wht_prepaid23_account_id = fields.Many2one(
        "account.account", "Akun PPh 23 Dibayar Dimuka", check_company=True,
        help="Dipakai saat pelanggan memotong PPh 23 atas tagihan kita.",
    )
    spkn_wht_prepaid42_account_id = fields.Many2one(
        "account.account", "Akun PPh 4(2) Dibayar Dimuka", check_company=True,
    )
    spkn_wht_payable21_account_id = fields.Many2one(
        "account.account", "Akun Utang PPh 21", check_company=True,
    )
    spkn_wht_payable23_account_id = fields.Many2one(
        "account.account", "Akun Utang PPh 23", check_company=True,
    )
    spkn_wht_payable42_account_id = fields.Many2one(
        "account.account", "Akun Utang PPh 4(2)", check_company=True,
    )
    spkn_wht_journal_id = fields.Many2one(
        "account.journal", "Jurnal PPh Dipotong Pelanggan", check_company=True,
        domain=[("type", "=", "general")],
    )

    def _spkn_account_by_code(self, code):
        self.ensure_one()
        if not code:
            return self.env["account.account"]
        return self.env["account.account"].with_company(self).search(
            [("code", "=", code), ("company_ids", "in", self.id)], limit=1
        )

    def action_spkn_create_wht_taxes(self):
        """Buat pajak PPh potong (tarif negatif) di tagihan pemasok bila belum ada."""
        Tax = self.env["account.tax"]
        for company in self:
            group = self.env["account.tax.group"].search(
                [("name", "=", "PPh Potong"), ("company_id", "=", company.id)], limit=1
            ) or self.env["account.tax.group"].create({"name": "PPh Potong", "company_id": company.id})
            for _key, name, wht_type, rate, object_code, account_code in DEFAULT_WHT_TAXES:
                if Tax.search_count([("name", "=", name), ("company_id", "=", company.id)]):
                    continue
                account = {
                    "pph21": company.spkn_wht_payable21_account_id,
                    "pph23": company.spkn_wht_payable23_account_id,
                    "pph4_2": company.spkn_wht_payable42_account_id,
                }.get(wht_type) or company._spkn_account_by_code(account_code)
                if not account:
                    raise UserError(_(
                        "Akun utang untuk %(tax)s tidak ditemukan. Isi akun utang PPh di "
                        "Pengaturan Akuntansi > PPh Potong Pungut.", tax=name,
                    ))
                repartition = [
                    (0, 0, {"document_type": doc, "repartition_type": "base"})
                    for doc in ("invoice", "refund")
                ] + [
                    (0, 0, {"document_type": doc, "repartition_type": "tax", "account_id": account.id})
                    for doc in ("invoice", "refund")
                ]
                Tax.create({
                    "name": name,
                    "company_id": company.id,
                    "type_tax_use": "purchase",
                    "amount_type": "percent",
                    "amount": -rate,
                    "tax_group_id": group.id,
                    "spkn_wht_type": wht_type,
                    "spkn_tax_object_code": object_code,
                    "repartition_line_ids": repartition,
                })
        return True


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    spkn_wht_nitku = fields.Char(related="company_id.spkn_wht_nitku", readonly=False)
    spkn_wht_prepaid23_account_id = fields.Many2one(
        related="company_id.spkn_wht_prepaid23_account_id", readonly=False
    )
    spkn_wht_prepaid42_account_id = fields.Many2one(
        related="company_id.spkn_wht_prepaid42_account_id", readonly=False
    )
    spkn_wht_payable21_account_id = fields.Many2one(
        related="company_id.spkn_wht_payable21_account_id", readonly=False
    )
    spkn_wht_payable23_account_id = fields.Many2one(
        related="company_id.spkn_wht_payable23_account_id", readonly=False
    )
    spkn_wht_payable42_account_id = fields.Many2one(
        related="company_id.spkn_wht_payable42_account_id", readonly=False
    )
    spkn_wht_journal_id = fields.Many2one(related="company_id.spkn_wht_journal_id", readonly=False)

    def action_spkn_create_wht_taxes(self):
        return self.company_id.action_spkn_create_wht_taxes()
