from odoo import _, api, fields, models
from odoo.exceptions import UserError


class SpknConsignmentSale(models.Model):
    _name = "spkn.consignment.sale"
    _description = "Laporan Laku Konsinyasi"
    _inherit = ["mail.thread"]
    _order = "date desc, id desc"

    name = fields.Char("Nomor", default=lambda self: _("Baru"), copy=False, readonly=True)
    partner_id = fields.Many2one(
        "res.partner", "Toko", required=True, tracking=True,
        domain=[("spkn_consignment_location_id", "!=", False)],
    )
    location_id = fields.Many2one(
        "stock.location", "Lokasi Titipan", compute="_compute_location_id", store=True, precompute=True,
        readonly=False, required=True,
    )
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related="company_id.currency_id")
    date = fields.Date("Tanggal Laporan", required=True, default=fields.Date.context_today)
    period_start = fields.Date("Periode Dari")
    period_end = fields.Date("Periode Sampai")
    line_ids = fields.One2many("spkn.consignment.sale.line", "sale_id", "Buku Laku", copy=True)
    state = fields.Selection(
        [("draft", "Draf"), ("done", "Stok Dikurangi"), ("invoiced", "Ditagih"), ("cancel", "Batal")],
        default="draft", tracking=True, copy=False,
    )
    picking_id = fields.Many2one("stock.picking", "Pengeluaran Stok", copy=False, readonly=True)
    invoice_id = fields.Many2one("account.move", "Tagihan", copy=False, readonly=True)
    amount_total = fields.Monetary("Total", compute="_compute_amount_total", store=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Baru")) == _("Baru"):
                vals["name"] = self.env["ir.sequence"].next_by_code("spkn.consignment.sale") or _("Baru")
        return super().create(vals_list)

    @api.depends("partner_id")
    def _compute_location_id(self):
        for rec in self:
            rec.location_id = rec.partner_id.commercial_partner_id.spkn_consignment_location_id or (
                rec.partner_id.spkn_consignment_location_id
            )

    @api.depends("line_ids.price_subtotal")
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.line_ids.mapped("price_subtotal"))

    def action_load_stock(self):
        """Isi baris dari stok titipan saat ini (jumlah laku diisi toko)."""
        for rec in self.filtered(lambda r: r.state == "draft"):
            quants = self.env["stock.quant"].search([
                ("location_id", "child_of", rec.location_id.id), ("quantity", ">", 0),
            ])
            existing = rec.line_ids.mapped(lambda line: (line.product_id.id, line.lot_id.id))
            vals = []
            for quant in quants:
                if (quant.product_id.id, quant.lot_id.id) in existing:
                    continue
                vals.append((0, 0, {
                    "product_id": quant.product_id.id,
                    "lot_id": quant.lot_id.id,
                    "qty_on_hand": quant.quantity,
                    "quantity": 0.0,
                }))
            rec.line_ids = vals
        return True

    def action_confirm(self):
        for rec in self:
            if rec.state != "draft":
                continue
            lines = rec.line_ids.filtered(lambda line: line.quantity > 0)
            if not lines:
                raise UserError(_("Isi jumlah buku yang laku lebih dulu."))
            rec.line_ids.filtered(lambda line: line.quantity <= 0).unlink()
            rec.picking_id = rec._create_picking(lines)
            rec.state = "done"
        return True

    def _create_picking(self, lines):
        self.ensure_one()
        warehouse = self.env["stock.warehouse"].search(
            [("company_id", "=", self.company_id.id)], limit=1
        )
        customer_loc = self.env.ref("stock.stock_location_customers")
        picking = self.env["stock.picking"].create({
            "picking_type_id": warehouse.out_type_id.id,
            "partner_id": self.partner_id.id,
            "location_id": self.location_id.id,
            "location_dest_id": customer_loc.id,
            "origin": self.name,
            "move_ids": [
                (0, 0, {
                    "name": line.product_id.display_name,
                    "product_id": line.product_id.id,
                    "product_uom_qty": line.quantity,
                    "product_uom": line.product_id.uom_id.id,
                    "location_id": self.location_id.id,
                    "location_dest_id": customer_loc.id,
                    "company_id": self.company_id.id,
                })
                for line in lines
            ],
        })
        picking.action_confirm()
        for move, line in zip(picking.move_ids, lines):
            move.move_line_ids.unlink()
            self.env["stock.move.line"].create({
                "move_id": move.id,
                "picking_id": picking.id,
                "product_id": line.product_id.id,
                "product_uom_id": line.product_id.uom_id.id,
                "lot_id": line.lot_id.id,
                "quantity": line.quantity,
                "location_id": self.location_id.id,
                "location_dest_id": customer_loc.id,
            })
            move.picked = True
        picking.with_context(skip_backorder=True, skip_sms=True).button_validate()
        return picking

    def action_create_invoice(self):
        for rec in self:
            if rec.state != "done":
                raise UserError(_("Kurangi stok (konfirmasi) laporan %s lebih dulu.", rec.name))
            rec.invoice_id = self.env["account.move"].create({
                "move_type": "out_invoice",
                "partner_id": rec.partner_id.id,
                "invoice_date": rec.date,
                "invoice_origin": rec.name,
                "company_id": rec.company_id.id,
                "invoice_line_ids": [
                    (0, 0, {
                        "product_id": line.product_id.id,
                        "quantity": line.quantity,
                        "price_unit": line.price_unit,
                        "discount": line.discount,
                    })
                    for line in rec.line_ids
                ],
            })
            rec.state = "invoiced"
        if len(self) == 1:
            return {
                "type": "ir.actions.act_window",
                "res_model": "account.move",
                "res_id": self.invoice_id.id,
                "view_mode": "form",
            }
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state != "draft":
                raise UserError(_("Hanya laporan draf yang bisa dibatalkan."))
        self.write({"state": "cancel"})


class SpknConsignmentSaleLine(models.Model):
    _name = "spkn.consignment.sale.line"
    _description = "Baris Laporan Laku Konsinyasi"

    sale_id = fields.Many2one("spkn.consignment.sale", required=True, ondelete="cascade")
    currency_id = fields.Many2one(related="sale_id.currency_id")
    product_id = fields.Many2one("product.product", "Buku", required=True)
    lot_id = fields.Many2one(
        "stock.lot", "Lot Cetakan", domain="[('product_id', '=', product_id)]"
    )
    qty_on_hand = fields.Float("Stok di Toko", digits="Product Unit of Measure", readonly=True)
    quantity = fields.Float("Jumlah Laku", digits="Product Unit of Measure")
    price_unit = fields.Monetary(
        "Harga Jual", compute="_compute_price_unit", store=True, readonly=False
    )
    discount = fields.Float(
        "Komisi Toko (%)", compute="_compute_discount", store=True, readonly=False
    )
    price_subtotal = fields.Monetary("Subtotal", compute="_compute_price_subtotal", store=True)

    @api.depends("product_id")
    def _compute_price_unit(self):
        for line in self:
            line.price_unit = line.product_id.lst_price

    @api.depends("sale_id.partner_id")
    def _compute_discount(self):
        for line in self:
            line.discount = line.sale_id.partner_id.spkn_consignment_fee_pct

    @api.depends("quantity", "price_unit", "discount")
    def _compute_price_subtotal(self):
        for line in self:
            line.price_subtotal = line.quantity * line.price_unit * (1 - line.discount / 100.0)
