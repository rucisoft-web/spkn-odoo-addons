from odoo import api, fields, models

from .pph21 import PTKP_STATUS, TER_CATEGORY


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    spkn_ptkp_status = fields.Selection(
        PTKP_STATUS, "Status PTKP", default="TK/0", groups="hr.group_hr_user", tracking=True
    )
    spkn_ter_category = fields.Selection(
        [("A", "A"), ("B", "B"), ("C", "C")],
        "Kategori TER",
        compute="_compute_spkn_ter_category",
        store=True,
        groups="hr.group_hr_user",
    )
    spkn_npwp = fields.Char("NPWP / NIK Pajak", groups="hr.group_hr_user")
    spkn_bpjs_kes_number = fields.Char("No. BPJS Kesehatan", groups="hr.group_hr_user")
    spkn_bpjs_tk_number = fields.Char("No. BPJS Ketenagakerjaan", groups="hr.group_hr_user")
    spkn_bpjs_kes_enrolled = fields.Boolean("Peserta BPJS Kesehatan", default=True, groups="hr.group_hr_user")
    spkn_bpjs_tk_enrolled = fields.Boolean("Peserta BPJS Ketenagakerjaan", default=True, groups="hr.group_hr_user")
    spkn_bpjs_jp_enrolled = fields.Boolean(
        "Peserta Jaminan Pensiun", default=True, groups="hr.group_hr_user",
        help="Kosongkan untuk pegawai yang sudah melewati usia pensiun JP.",
    )

    @api.depends("spkn_ptkp_status")
    def _compute_spkn_ter_category(self):
        for emp in self:
            emp.spkn_ter_category = TER_CATEGORY.get(emp.spkn_ptkp_status or "TK/0", "A")
