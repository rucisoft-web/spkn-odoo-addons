from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .account_tax import WHT_TYPES

DOCUMENT_TYPES = [
    ("CommercialInvoice", "Faktur / Tagihan"),
    ("Contract", "Kontrak / Perjanjian"),
    ("PaymentProof", "Bukti Pembayaran"),
    ("Other", "Lainnya"),
]

# Jenis PPh yang dilaporkan lewat e-Bupot Unifikasi (BPPU)
BPPU_TYPES = ("pph22", "pph23", "pph4_2", "pph15")


class SpknWithholdingSlip(models.Model):
    _name = "spkn.withholding.slip"
    _description = "Bukti Potong PPh"
    _inherit = ["mail.thread"]
    _order = "date desc, id desc"

    name = fields.Char("Nomor", default=lambda self: _("Baru"), copy=False, readonly=True)
    direction = fields.Selection(
        [
            ("withheld", "Kita Potong (dari tagihan pemasok)"),
            ("received", "Dipotong Pelanggan"),
        ],
        "Arah",
        required=True,
        default="withheld",
    )
    state = fields.Selection(
        [("draft", "Draf"), ("posted", "Final"), ("exported", "Sudah Diekspor"), ("cancel", "Batal")],
        default="draft", tracking=True, copy=False,
    )
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    partner_id = fields.Many2one("res.partner", "Pihak Lawan", required=True, tracking=True)
    partner_tin = fields.Char("NPWP/NIK Lawan", compute="_compute_partner_tin", store=True, readonly=False)
    partner_nitku = fields.Char("NITKU Lawan", compute="_compute_partner_tin", store=True, readonly=False)
    date = fields.Date("Tanggal Pemotongan", required=True, default=fields.Date.context_today)
    period_month = fields.Integer("Masa", compute="_compute_period", store=True, readonly=False)
    period_year = fields.Integer("Tahun", compute="_compute_period", store=True, readonly=False)
    wht_type = fields.Selection(WHT_TYPES, "Jenis PPh", required=True, default="pph23")
    tax_id = fields.Many2one("account.tax", "Pajak")
    tax_object_code = fields.Char("Kode Objek Pajak")
    base_amount = fields.Monetary("DPP", required=True)
    rate = fields.Float("Tarif (%)", digits=(16, 4))
    amount = fields.Monetary("PPh", compute="_compute_amount", store=True, readonly=False)
    document_type = fields.Selection(DOCUMENT_TYPES, "Dokumen Dasar", default="CommercialInvoice")
    document_number = fields.Char("Nomor Dokumen")
    document_date = fields.Date("Tanggal Dokumen")
    move_id = fields.Many2one("account.move", "Faktur/Tagihan", ondelete="set null", index=True)
    settle_move_id = fields.Many2one("account.move", "Jurnal Pengakuan", readonly=True, copy=False)
    external_number = fields.Char(
        "Nomor Bukpot DJP", help="Nomor bukti potong dari Coretax (diisi setelah terbit)."
    )
    export_date = fields.Datetime("Diekspor pada", readonly=True, copy=False)
    note = fields.Text("Catatan")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Baru")) == _("Baru"):
                vals["name"] = self.env["ir.sequence"].next_by_code("spkn.withholding.slip") or _("Baru")
        return super().create(vals_list)

    @api.depends("partner_id")
    def _compute_partner_tin(self):
        for slip in self:
            partner = slip.partner_id.commercial_partner_id
            tin = "".join(c for c in (partner.vat or "") if c.isdigit())
            slip.partner_tin = tin
            tku = getattr(partner, "l10n_id_tku", False) or "000000"
            slip.partner_nitku = f"{tin}{tku}" if len(tin) == 16 else False

    @api.depends("date")
    def _compute_period(self):
        for slip in self:
            slip.period_month = slip.date.month if slip.date else 0
            slip.period_year = slip.date.year if slip.date else 0

    @api.depends("base_amount", "rate")
    def _compute_amount(self):
        for slip in self:
            slip.amount = slip.currency_id.round(slip.base_amount * slip.rate / 100.0) if slip.currency_id else 0.0

    @api.onchange("tax_id")
    def _onchange_tax_id(self):
        if self.tax_id:
            self.rate = abs(self.tax_id.amount)
            self.wht_type = self.tax_id.spkn_wht_type or self.wht_type
            self.tax_object_code = self.tax_id.spkn_tax_object_code or self.tax_object_code

    # ------------------------------------------------------------------
    def action_post(self):
        for slip in self.filtered(lambda s: s.state == "draft"):
            if slip.amount <= 0:
                raise UserError(_("Nilai PPh bukti potong %s harus lebih dari nol.", slip.name))
            if slip.direction == "received":
                slip.settle_move_id = slip._create_received_entry()
            slip.state = "posted"
        return True

    def _received_account(self):
        self.ensure_one()
        company = self.company_id
        if self.wht_type == "pph4_2":
            account = company.spkn_wht_prepaid42_account_id
        else:
            account = company.spkn_wht_prepaid23_account_id
        if not account:
            raise UserError(_("Isi akun PPh dibayar dimuka di Pengaturan Akuntansi > PPh Potong."))
        return account

    def _create_received_entry(self):
        """Dr PPh dibayar dimuka / Cr Piutang pelanggan, lalu cocokkan dengan faktur."""
        self.ensure_one()
        company = self.company_id
        journal = company.spkn_wht_journal_id or self.env["account.journal"].search(
            [("type", "=", "general"), ("company_id", "=", company.id)], limit=1
        )
        partner = self.partner_id.commercial_partner_id
        receivable = (
            self.move_id.line_ids.filtered(lambda l: l.account_id.account_type == "asset_receivable")[:1].account_id
            or partner.with_company(company).property_account_receivable_id
        )
        move = self.env["account.move"].create({
            "move_type": "entry",
            "journal_id": journal.id,
            "date": self.date,
            "ref": _("%(slip)s PPh dipotong %(partner)s", slip=self.name, partner=partner.name),
            "company_id": company.id,
            "line_ids": [
                (0, 0, {
                    "name": self.name,
                    "account_id": self._received_account().id,
                    "partner_id": partner.id,
                    "debit": self.amount,
                    "credit": 0.0,
                }),
                (0, 0, {
                    "name": self.name,
                    "account_id": receivable.id,
                    "partner_id": partner.id,
                    "debit": 0.0,
                    "credit": self.amount,
                }),
            ],
        })
        move.action_post()
        if self.move_id and self.move_id.state == "posted":
            lines = (move.line_ids | self.move_id.line_ids).filtered(
                lambda l: l.account_id == receivable and not l.reconciled
            )
            if len(lines) > 1:
                lines.reconcile()
        return move

    def action_cancel(self):
        for slip in self:
            if slip.state == "exported":
                raise UserError(_(
                    "Bukti potong %s sudah diekspor ke Coretax. Batalkan atau buat pembetulan di "
                    "Coretax lebih dulu, lalu kembalikan ke draf.", slip.name,
                ))
            if slip.settle_move_id:
                slip.settle_move_id.line_ids.remove_move_reconcile()
                slip.settle_move_id.button_cancel()
        self.write({"state": "cancel"})

    def action_draft(self):
        for slip in self:
            if slip.settle_move_id and slip.settle_move_id.state != "cancel":
                raise UserError(_("Batalkan bukti potong %s lebih dulu.", slip.name))
        self.write({"state": "draft", "export_date": False})

    def unlink(self):
        if any(slip.state in ("posted", "exported") for slip in self):
            raise UserError(_("Bukti potong final tidak bisa dihapus. Batalkan lebih dulu."))
        return super().unlink()
