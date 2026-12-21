from odoo import fields, models


class MrpWorkcenter(models.Model):
    _inherit = "mrp.workcenter"

    spkn_requires_proof = fields.Boolean(
        "Butuh Proof Disetujui",
        help="Perintah kerja di work center ini (misalnya CTP dan cetak) "
        "tidak bisa dimulai sebelum proof order disetujui.",
    )


class MrpRoutingWorkcenter(models.Model):
    _inherit = "mrp.routing.workcenter"

    spkn_scrap_pct = fields.Float(
        "Rusak Normal (%)",
        digits=(16, 2),
        help="Persen rusak normal di operasi ini. Bahan yang dipakai di operasi ini "
        "atau sebelumnya ditambah sebesar persen ini (insheet).",
    )
