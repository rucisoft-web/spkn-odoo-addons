from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    spkn_royalty_expense_account_id = fields.Many2one(
        "account.account", "Akun Beban Royalti", check_company=True
    )
    spkn_royalty_journal_id = fields.Many2one(
        "account.journal", "Jurnal Tagihan Royalti", domain=[("type", "=", "purchase")],
        check_company=True,
    )


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    spkn_royalty_expense_account_id = fields.Many2one(
        related="company_id.spkn_royalty_expense_account_id", readonly=False
    )
    spkn_royalty_journal_id = fields.Many2one(
        related="company_id.spkn_royalty_journal_id", readonly=False
    )
