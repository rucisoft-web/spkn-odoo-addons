from collections import defaultdict

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SpknRoyaltyStatement(models.Model):
    _name = "spkn.royalty.statement"
    _description = "Laporan Royalti Penulis"
    _inherit = ["mail.thread"]
    _order = "date_to desc, id desc"

    name = fields.Char("Nomor", default=lambda self: _("Baru"), copy=False, readonly=True)
    partner_id = fields.Many2one("res.partner", "Penulis", required=True, tracking=True)
    date_from = fields.Date("Dari", required=True)
    date_to = fields.Date("Sampai", required=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    line_ids = fields.One2many("spkn.royalty.statement.line", "statement_id", "Rincian")
    amount_total = fields.Monetary("Total Royalti", compute="_compute_amount_total", store=True)
    state = fields.Selection(
        [("draft", "Draf"), ("confirmed", "Disetujui"), ("billed", "Ditagihkan"), ("cancel", "Batal")],
        default="draft", tracking=True, copy=False,
    )
    bill_id = fields.Many2one("account.move", "Tagihan Royalti", copy=False, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Baru")) == _("Baru"):
                vals["name"] = self.env["ir.sequence"].next_by_code("spkn.royalty.statement") or _("Baru")
        return super().create(vals_list)

    @api.depends("line_ids.royalty_amount")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.line_ids.mapped("royalty_amount"))

    def _royalty_rules(self):
        self.ensure_one()
        rules = self.env["spkn.book.title.royalty"].search([
            ("partner_id", "=", self.partner_id.id),
            ("title_id.company_id", "=", self.company_id.id),
            "|", ("date_start", "=", False), ("date_start", "<=", self.date_to),
            "|", ("date_end", "=", False), ("date_end", ">=", self.date_from),
        ])
        return rules.filtered(lambda r: r.title_id.product_tmpl_id)

    def action_compute(self):
        for rec in self:
            if rec.state != "draft":
                continue
            rec.line_ids.unlink()
            vals = []
            for rule in rec._royalty_rules():
                qty, net = rec._sales_for_template(rule.title_id.product_tmpl_id)
                if not qty and not net:
                    continue
                if rule.basis == "list":
                    base = qty * rule.title_id.product_tmpl_id.list_price
                else:
                    base = net
                vals.append((0, 0, {
                    "title_id": rule.title_id.id,
                    "qty_sold": qty,
                    "amount_sales": net,
                    "amount_basis": base,
                    "rate_pct": rule.rate_pct,
                    "royalty_amount": rec.currency_id.round(base * rule.rate_pct / 100.0),
                }))
            rec.line_ids = vals
        return True

    def _sales_for_template(self, template):
        """Jumlah dan nilai bersih (mata uang perusahaan) dari faktur & nota kredit terposting."""
        self.ensure_one()
        lines = self.env["account.move.line"].search([
            ("move_id.state", "=", "posted"),
            ("move_id.move_type", "in", ("out_invoice", "out_refund")),
            ("move_id.invoice_date", ">=", self.date_from),
            ("move_id.invoice_date", "<=", self.date_to),
            ("company_id", "=", self.company_id.id),
            ("display_type", "=", "product"),
            ("product_id.product_tmpl_id", "=", template.id),
        ])
        qty = net = 0.0
        for line in lines:
            sign = -1 if line.move_id.move_type == "out_refund" else 1
            qty += sign * line.product_uom_id._compute_quantity(line.quantity, template.uom_id)
            net += -line.balance
        return qty, net

    def action_confirm(self):
        for rec in self:
            if not rec.line_ids:
                raise UserError(_("Laporan %s belum punya rincian. Klik Hitung lebih dulu.", rec.name))
        self.write({"state": "confirmed"})

    def action_create_bill(self):
        for rec in self.filtered(lambda r: r.state == "confirmed" and not r.bill_id):
            company = rec.company_id
            if not company.spkn_royalty_expense_account_id:
                raise UserError(_("Isi Akun Beban Royalti di Pengaturan > Penerbitan & Cetak."))
            vals = {
                "move_type": "in_invoice",
                "partner_id": rec.partner_id.id,
                "invoice_date": rec.date_to,
                "ref": rec.name,
                "invoice_origin": rec.name,
                "company_id": company.id,
                "invoice_line_ids": [
                    (0, 0, {
                        "name": _(
                            "Royalti %(title)s periode %(start)s s.d. %(end)s",
                            title=line.title_id.display_name, start=rec.date_from, end=rec.date_to,
                        ),
                        "quantity": 1,
                        "price_unit": line.royalty_amount,
                        "account_id": company.spkn_royalty_expense_account_id.id,
                        "tax_ids": [(5, 0, 0)],
                    })
                    for line in rec.line_ids if line.royalty_amount
                ],
            }
            if company.spkn_royalty_journal_id:
                vals["journal_id"] = company.spkn_royalty_journal_id.id
            rec.bill_id = self.env["account.move"].create(vals)
            rec.state = "billed"
        return True

    def action_cancel(self):
        if any(rec.state == "billed" for rec in self):
            raise UserError(_("Laporan yang sudah ditagihkan tidak bisa dibatalkan."))
        self.write({"state": "cancel"})

    def action_draft(self):
        self.filtered(lambda r: r.state in ("confirmed", "cancel")).write({"state": "draft"})

    @api.model
    def _generate_for_period(self, date_from, date_to):
        rules = self.env["spkn.book.title.royalty"].search([
            ("title_id.company_id", "=", self.env.company.id),
        ])
        by_partner = defaultdict(lambda: self.env["spkn.book.title.royalty"])
        for rule in rules:
            by_partner[rule.partner_id] |= rule
        statements = self.browse()
        for partner in by_partner:
            stmt = self.create({"partner_id": partner.id, "date_from": date_from, "date_to": date_to})
            stmt.action_compute()
            if stmt.line_ids:
                statements |= stmt
            else:
                stmt.unlink()
        return statements


class SpknRoyaltyStatementLine(models.Model):
    _name = "spkn.royalty.statement.line"
    _description = "Rincian Laporan Royalti"

    statement_id = fields.Many2one("spkn.royalty.statement", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="statement_id.currency_id")
    title_id = fields.Many2one("spkn.book.title", "Judul", required=True)
    qty_sold = fields.Float("Eksemplar Terjual")
    amount_sales = fields.Monetary("Penjualan Bersih")
    amount_basis = fields.Monetary("Dasar Royalti")
    rate_pct = fields.Float("Tarif (%)")
    royalty_amount = fields.Monetary("Royalti")
