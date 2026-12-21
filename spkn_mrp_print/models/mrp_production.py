from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_round


class MrpProduction(models.Model):
    _inherit = "mrp.production"

    spkn_title_id = fields.Many2one(
        related="product_id.product_tmpl_id.spkn_title_id",
        string="Judul Buku",
        store=True,
    )
    spkn_order_type = fields.Selection(
        [("job", "Cetak Pesanan"), ("reprint", "Cetak Ulang Judul Sendiri")],
        "Jenis Order",
        compute="_compute_spkn_order_type",
        store=True,
        readonly=False,
    )
    spkn_sale_id = fields.Many2one(
        "sale.order",
        "Pesanan Penjualan",
        compute="_compute_spkn_sale_id",
        store=True,
        readonly=False,
    )
    spkn_partner_id = fields.Many2one(
        "res.partner",
        "Pelanggan",
        compute="_compute_spkn_sale_id",
        store=True,
        readonly=False,
    )
    spkn_print_number = fields.Integer("Cetakan ke-", copy=False, tracking=True)
    spkn_proof_state = fields.Selection(
        [
            ("none", "Tidak Perlu"),
            ("pending", "Menunggu Persetujuan"),
            ("approved", "Disetujui"),
            ("rejected", "Ditolak / Revisi"),
        ],
        "Status Proof",
        default="pending",
        tracking=True,
        copy=False,
    )
    spkn_proof_date = fields.Datetime("Tanggal Proof Disetujui", copy=False)
    spkn_proof_user_id = fields.Many2one("res.users", "Disetujui oleh", copy=False)
    spkn_material_plan_cost = fields.Monetary(
        "Biaya Bahan Rencana", compute="_compute_spkn_material_cost", currency_field="spkn_currency_id"
    )
    spkn_material_actual_cost = fields.Monetary(
        "Biaya Bahan Realisasi", compute="_compute_spkn_material_cost", currency_field="spkn_currency_id"
    )
    spkn_material_variance = fields.Monetary(
        "Selisih Bahan", compute="_compute_spkn_material_cost", currency_field="spkn_currency_id"
    )
    spkn_currency_id = fields.Many2one(related="company_id.currency_id")
    spkn_qty_rejected = fields.Float(
        "Jumlah Rusak", compute="_compute_spkn_rejects", digits="Product Unit of Measure"
    )
    spkn_qty_rejected_abnormal = fields.Float(
        "Rusak di Atas Normal",
        compute="_compute_spkn_rejects",
        digits="Product Unit of Measure",
    )

    @api.depends("procurement_group_id", "origin")
    def _compute_spkn_sale_id(self):
        for mo in self:
            sale = mo.procurement_group_id.sale_id
            if not sale and mo.origin:
                sale = self.env["sale.order"].search(
                    [("name", "=", mo.origin), ("company_id", "=", mo.company_id.id)], limit=1
                )
            mo.spkn_sale_id = sale
            mo.spkn_partner_id = sale.partner_id

    @api.depends("spkn_sale_id", "spkn_title_id.own_title")
    def _compute_spkn_order_type(self):
        for mo in self:
            if mo.spkn_sale_id or (mo.spkn_title_id and not mo.spkn_title_id.own_title):
                mo.spkn_order_type = "job"
            else:
                mo.spkn_order_type = "reprint"

    @api.depends(
        "move_raw_ids.product_uom_qty", "move_raw_ids.quantity", "move_raw_ids.state"
    )
    def _compute_spkn_material_cost(self):
        for mo in self:
            plan = actual = 0.0
            for move in mo.move_raw_ids.filtered(lambda m: m.state != "cancel"):
                price = move.product_id.standard_price
                plan += move.product_qty * price
                actual += move.product_uom._compute_quantity(
                    move.quantity, move.product_id.uom_id
                ) * price
            mo.spkn_material_plan_cost = plan
            mo.spkn_material_actual_cost = actual
            mo.spkn_material_variance = actual - plan

    @api.depends("workorder_ids.spkn_qty_rejected", "workorder_ids.spkn_qty_rejected_abnormal")
    def _compute_spkn_rejects(self):
        for mo in self:
            mo.spkn_qty_rejected = sum(mo.workorder_ids.mapped("spkn_qty_rejected"))
            mo.spkn_qty_rejected_abnormal = sum(
                mo.workorder_ids.mapped("spkn_qty_rejected_abnormal")
            )

    # ------------------------------------------------------------------
    # Bahan: jumlah tetap per order dan cadangan rusak
    # ------------------------------------------------------------------
    def _get_move_raw_values(
        self, product, product_uom_qty, product_uom, operation_id=False, bom_line=False
    ):
        if bom_line:
            product_uom_qty = self._spkn_component_qty(bom_line, product_uom_qty)
        return super()._get_move_raw_values(
            product, product_uom_qty, product_uom, operation_id, bom_line
        )

    def _spkn_component_qty(self, bom_line, qty):
        if bom_line.spkn_fixed_qty:
            return bom_line.product_qty
        if bom_line.spkn_allowance_pct:
            qty = qty * (1 + bom_line.spkn_allowance_pct / 100.0)
            qty = float_round(
                qty, precision_rounding=bom_line.product_uom_id.rounding, rounding_method="UP"
            )
        return qty

    def _update_raw_moves(self, factor):
        """Komponen berjumlah tetap tidak ikut berubah saat jumlah produksi diubah."""
        self.ensure_one()
        fixed = self.move_raw_ids.filtered(lambda m: m.bom_line_id.spkn_fixed_qty)
        fixed_qty = {move.id: move.product_uom_qty for move in fixed}
        update_info = super()._update_raw_moves(factor)
        result = []
        for move, old_qty, new_qty in update_info:
            if move.id in fixed_qty:
                move.write({"product_uom_qty": fixed_qty[move.id]})
                continue
            result.append((move, old_qty, new_qty))
        return result

    # ------------------------------------------------------------------
    # Cetakan ke-n dan nomor lot
    # ------------------------------------------------------------------
    def action_confirm(self):
        for mo in self:
            if mo.spkn_title_id and not mo.spkn_print_number:
                title = mo.spkn_title_id.sudo()
                number = title._next_print_number()
                title.last_print_number = number
                mo.spkn_print_number = number
        return super().action_confirm()

    def _prepare_stock_lot_values(self):
        vals = super()._prepare_stock_lot_values()
        name = self._spkn_lot_name()
        if name:
            vals["name"] = name
        return vals

    def _spkn_lot_name(self):
        """Nomor lot cetakan: KODEJUDUL-Cnn-YYMM, misalnya JDL001-C03-2701."""
        self.ensure_one()
        title = self.spkn_title_id
        if not title:
            return False
        code = title.code or self.product_id.default_code or f"JDL{title.id:03d}"
        date = fields.Date.context_today(self, self.date_start or fields.Datetime.now())
        base = f"{code}-C{(self.spkn_print_number or 0):02d}-{date:%y%m}"
        name = base
        suffix = 1
        Lot = self.env["stock.lot"]
        while Lot.search_count(
            [("product_id", "=", self.product_id.id), ("name", "=", name)], limit=1
        ):
            suffix += 1
            name = f"{base}-{suffix}"
        return name

    # ------------------------------------------------------------------
    # Proof
    # ------------------------------------------------------------------
    def action_spkn_proof_approve(self):
        self.write(
            {
                "spkn_proof_state": "approved",
                "spkn_proof_date": fields.Datetime.now(),
                "spkn_proof_user_id": self.env.user.id,
            }
        )

    def action_spkn_proof_reject(self):
        self.write({"spkn_proof_state": "rejected", "spkn_proof_date": False})

    def action_spkn_proof_reset(self):
        self.write({"spkn_proof_state": "pending", "spkn_proof_date": False})

    # ------------------------------------------------------------------
    # Penutupan order
    # ------------------------------------------------------------------
    def button_mark_done(self):
        self._spkn_check_complete()
        return super().button_mark_done()

    def _spkn_check_complete(self):
        for mo in self:
            if not mo.company_id.spkn_require_complete_close:
                continue
            missing = mo.workorder_ids.filtered(
                lambda wo: wo.state != "cancel" and not wo.time_ids
            )
            if missing:
                raise UserError(
                    _(
                        "Order %(mo)s belum bisa ditutup: perintah kerja berikut belum "
                        "punya catatan jam kerja: %(wo)s",
                        mo=mo.name,
                        wo=", ".join(missing.mapped("name")),
                    )
                )
