from odoo import fields, models


class HrDepartment(models.Model):
    _inherit = "hr.department"

    spkn_analytic_account_id = fields.Many2one(
        "account.analytic.account",
        "Akun Analitik",
        help="Jurnal gaji pegawai departemen ini otomatis membawa akun analitik ini.",
    )
