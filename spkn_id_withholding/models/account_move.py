from odoo import _, fields, models
from odoo.exceptions import UserError


class AccountMove(models.Model):
    _inherit = "account.move"

    spkn_wht_slip_ids = fields.One2many("spkn.withholding.slip", "move_id", "Bukti Potong")
    spkn_wht_slip_count = fields.Integer(compute="_compute_spkn_wht_slip_count")

    def _compute_spkn_wht_slip_count(self):
        for move in self:
            move.spkn_wht_slip_count = len(move.spkn_wht_slip_ids)

    def _post(self, soft=True):
        posted = super()._post(soft=soft)
        posted.filtered(lambda m: m.move_type in ("in_invoice", "in_refund"))._spkn_create_wht_slips()
        return posted

    def _spkn_create_wht_slips(self):
        Slip = self.env["spkn.withholding.slip"]
        for move in self:
            if move.spkn_wht_slip_ids.filtered(lambda s: s.state != "cancel"):
                continue
            sign = -1 if move.move_type == "in_refund" else 1
            for line in move.line_ids.filtered(lambda l: l.tax_line_id.spkn_wht_type):
                tax = line.tax_line_id
                Slip.create({
                    "direction": "withheld",
                    "company_id": move.company_id.id,
                    "partner_id": move.commercial_partner_id.id,
                    "date": move.invoice_date or move.date,
                    "wht_type": tax.spkn_wht_type,
                    "tax_id": tax.id,
                    "tax_object_code": tax.spkn_tax_object_code,
                    "base_amount": sign * abs(line.tax_base_amount),
                    "rate": abs(tax.amount),
                    "amount": sign * abs(line.balance),
                    "document_type": "CommercialInvoice",
                    "document_number": move.ref or move.name,
                    "document_date": move.invoice_date or move.date,
                    "move_id": move.id,
                    "state": "draft",
                })

    def button_draft(self):
        slips = self.spkn_wht_slip_ids.filtered(lambda s: s.direction == "withheld")
        if slips.filtered(lambda s: s.state in ("posted", "exported")):
            raise UserError(_(
                "Tagihan ini punya bukti potong final. Batalkan bukti potongnya lebih dulu."
            ))
        slips.filtered(lambda s: s.state == "draft").unlink()
        return super().button_draft()

    def action_spkn_view_wht_slips(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Bukti Potong"),
            "res_model": "spkn.withholding.slip",
            "view_mode": "list,form",
            "domain": [("move_id", "=", self.id)],
            "context": {"default_move_id": self.id},
        }

    def action_spkn_customer_withholding(self):
        """Catat PPh yang dipotong pelanggan atas faktur ini."""
        self.ensure_one()
        if self.move_type != "out_invoice" or self.state != "posted":
            raise UserError(_("Hanya untuk faktur pelanggan yang sudah diposting."))
        return {
            "type": "ir.actions.act_window",
            "name": _("PPh Dipotong Pelanggan"),
            "res_model": "spkn.withholding.slip",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_direction": "received",
                "default_partner_id": self.commercial_partner_id.id,
                "default_move_id": self.id,
                "default_base_amount": self.amount_untaxed_signed,
                "default_rate": 2.0,
                "default_wht_type": "pph23",
                "default_document_type": "CommercialInvoice",
                "default_document_number": self.name,
                "default_document_date": self.invoice_date,
                "default_company_id": self.company_id.id,
            },
        }
