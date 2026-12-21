from odoo import _, fields, models
from odoo.exceptions import UserError


class ResPartner(models.Model):
    _inherit = "res.partner"

    spkn_consignment_location_id = fields.Many2one(
        "stock.location",
        "Lokasi Konsinyasi",
        company_dependent=True,
        domain=[("usage", "=", "internal")],
        help="Lokasi stok titipan di toko ini. Stok tetap milik perusahaan sampai laku.",
    )
    spkn_consignment_fee_pct = fields.Float(
        "Komisi Toko (%)", help="Potongan harga untuk toko atas buku yang laku."
    )

    def _spkn_consignment_parent_location(self):
        company = self.env.company
        warehouse = self.env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
        if not warehouse:
            raise UserError(_("Belum ada gudang untuk perusahaan %s.", company.name))
        Location = self.env["stock.location"]
        parent = Location.search(
            [
                ("name", "=", "Konsinyasi"),
                ("location_id", "=", warehouse.view_location_id.id),
                ("company_id", "=", company.id),
            ],
            limit=1,
        )
        if not parent:
            parent = Location.create({
                "name": "Konsinyasi",
                "usage": "view",
                "location_id": warehouse.view_location_id.id,
                "company_id": company.id,
            })
        return parent

    def action_spkn_create_consignment_location(self):
        for partner in self.filtered(lambda p: not p.spkn_consignment_location_id):
            parent = partner._spkn_consignment_parent_location()
            partner.spkn_consignment_location_id = self.env["stock.location"].create({
                "name": partner.name,
                "usage": "internal",
                "location_id": parent.id,
                "company_id": self.env.company.id,
            })
        return True

    def action_spkn_consignment_send(self):
        """Buka transfer internal baru dari gudang ke lokasi titipan toko."""
        self.ensure_one()
        if not self.spkn_consignment_location_id:
            self.action_spkn_create_consignment_location()
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", self.env.company.id)], limit=1
        )
        return {
            "type": "ir.actions.act_window",
            "name": _("Kirim Titipan ke %s", self.name),
            "res_model": "stock.picking",
            "view_mode": "form",
            "context": {
                "default_picking_type_id": warehouse.int_type_id.id,
                "default_location_id": warehouse.lot_stock_id.id,
                "default_location_dest_id": self.spkn_consignment_location_id.id,
                "default_partner_id": self.id,
                "default_origin": _("Titipan %s", self.name),
            },
        }

    def action_spkn_consignment_stock(self):
        self.ensure_one()
        action = self.env["ir.actions.act_window"]._for_xml_id("stock.dashboard_open_quants")
        action.update({
            "name": _("Stok Titipan %s", self.name),
            "domain": [("location_id", "child_of", self.spkn_consignment_location_id.id)],
            "context": {"search_default_productgroup": 1},
        })
        return action
