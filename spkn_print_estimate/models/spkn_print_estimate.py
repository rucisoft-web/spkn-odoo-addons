import math

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from odoo.addons.spkn_book_title.models.spkn_book_title import BINDING_TYPES


def _fit(sheet_w, sheet_h, item_w, item_h):
    """Jumlah potongan item yang muat di satu sisi lembar, mencoba dua arah."""
    if min(sheet_w, sheet_h, item_w, item_h) <= 0:
        return 0
    straight = math.floor(sheet_w / item_w) * math.floor(sheet_h / item_h)
    rotated = math.floor(sheet_w / item_h) * math.floor(sheet_h / item_w)
    return max(straight, rotated)


class SpknPrintEstimate(models.Model):
    _name = "spkn.print.estimate"
    _description = "Kalkulasi Cetak"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(
        "Nomor", required=True, copy=False, readonly=True, default=lambda self: _("Baru")
    )
    state = fields.Selection(
        [("draft", "Draf"), ("quoted", "Penawaran Dibuat"), ("cancel", "Batal")],
        default="draft",
        tracking=True,
    )
    company_id = fields.Many2one(
        "res.company", required=True, default=lambda self: self.env.company
    )
    currency_id = fields.Many2one(related="company_id.currency_id")
    partner_id = fields.Many2one("res.partner", "Pelanggan", required=True, tracking=True)
    title_id = fields.Many2one("spkn.book.title", "Judul Buku")
    product_id = fields.Many2one(
        "product.product",
        "Produk Barang Jadi",
        help="Kosongkan untuk dibuat otomatis dari judul saat membuat penawaran.",
    )
    quantity = fields.Integer("Jumlah Eksemplar", required=True, default=1000, tracking=True)

    # Spesifikasi
    width_mm = fields.Float("Lebar (mm)", default=148.0)
    height_mm = fields.Float("Tinggi (mm)", default=210.0)
    page_count = fields.Integer("Halaman Isi", default=100)
    interior_colors = fields.Integer("Warna Isi", default=1)
    cover_colors = fields.Integer("Warna Sampul", default=4)
    paper_interior_id = fields.Many2one(
        "product.product", "Kertas Isi", domain=[("spkn_is_paper", "=", True)]
    )
    paper_cover_id = fields.Many2one(
        "product.product", "Kertas Sampul", domain=[("spkn_is_paper", "=", True)]
    )
    binding_type = fields.Selection(BINDING_TYPES, "Jilid", default="perfect")
    cover_finish = fields.Selection(
        [
            ("none", "Tanpa finishing"),
            ("laminate_doff", "Laminasi doff"),
            ("laminate_glossy", "Laminasi glossy"),
            ("uv", "UV"),
            ("uv_spot", "UV spot"),
        ],
        "Finishing Sampul",
        default="laminate_doff",
    )

    # Parameter teknis
    bleed_mm = fields.Float("Bleed (mm)", default=3.0)
    gripper_mm = fields.Float("Gripper + Margin Mesin (mm)", default=10.0)
    pages_per_signature = fields.Integer("Halaman per Katern", default=16)
    paper_bulk = fields.Float(
        "Bulk Kertas Isi", default=1.25, help="Tebal (mikron) per gsm, untuk lebar punggung."
    )
    spoilage_pct = fields.Float("Insheet Jalan (%)", default=3.0)
    setup_sheets_per_form = fields.Integer("Insheet Set-up per Plat Set", default=50)
    press_units = fields.Integer("Unit Warna Mesin", default=4)
    press_speed = fields.Integer("Kecepatan Mesin (lembar/jam)", default=6000)
    setup_hours_per_form = fields.Float("Waktu Set-up per Plat Set (jam)", default=0.5)

    # Tarif
    workcenter_print_id = fields.Many2one("mrp.workcenter", "Mesin Cetak")
    workcenter_bind_id = fields.Many2one("mrp.workcenter", "Work Center Jilid")
    machine_rate = fields.Monetary(
        "Tarif Mesin per Jam",
        compute="_compute_machine_rate",
        store=True,
        readonly=False,
    )
    plate_product_id = fields.Many2one("product.product", "Plat CTP")
    plate_price = fields.Monetary(
        "Harga Plat", compute="_compute_plate_price", store=True, readonly=False
    )
    ink_cost_per_1000 = fields.Monetary("Tinta per 1.000 Impresi per Warna", default=15000)
    binding_cost_per_copy = fields.Monetary("Jilid per Eksemplar", default=1500)
    finish_cost_per_sheet = fields.Monetary("Finishing Sampul per Lembar Plano", default=1200)
    margin_pct = fields.Float("Margin (%)", default=20.0)

    # Hasil: isi
    spine_mm = fields.Float("Lebar Punggung (mm)", compute="_compute_estimate", store=True)
    signature_count = fields.Integer("Jumlah Katern", compute="_compute_estimate", store=True)
    up_interior = fields.Integer("Halaman per Sisi Plano", compute="_compute_estimate", store=True)
    form_count = fields.Integer("Jumlah Plat Set Isi", compute="_compute_estimate", store=True)
    sheets_interior_net = fields.Integer("Plano Isi Bersih", compute="_compute_estimate", store=True)
    sheets_interior_spoil = fields.Integer("Insheet Isi", compute="_compute_estimate", store=True)
    sheets_interior_total = fields.Integer("Plano Isi Total", compute="_compute_estimate", store=True)
    plates_interior = fields.Integer("Plat Isi", compute="_compute_estimate", store=True)
    impressions_interior = fields.Integer("Impresi Isi", compute="_compute_estimate", store=True)
    # Hasil: sampul
    up_cover = fields.Integer("Sampul per Plano", compute="_compute_estimate", store=True)
    sheets_cover_net = fields.Integer("Plano Sampul Bersih", compute="_compute_estimate", store=True)
    sheets_cover_spoil = fields.Integer("Insheet Sampul", compute="_compute_estimate", store=True)
    sheets_cover_total = fields.Integer("Plano Sampul Total", compute="_compute_estimate", store=True)
    plates_cover = fields.Integer("Plat Sampul", compute="_compute_estimate", store=True)
    impressions_cover = fields.Integer("Impresi Sampul", compute="_compute_estimate", store=True)
    machine_hours = fields.Float("Jam Mesin Cetak", compute="_compute_estimate", store=True)
    # Hasil: biaya
    cost_paper = fields.Monetary("Biaya Kertas", compute="_compute_estimate", store=True)
    cost_plate = fields.Monetary("Biaya Plat", compute="_compute_estimate", store=True)
    cost_ink = fields.Monetary("Biaya Tinta", compute="_compute_estimate", store=True)
    cost_machine = fields.Monetary("Biaya Mesin", compute="_compute_estimate", store=True)
    cost_binding = fields.Monetary("Biaya Jilid", compute="_compute_estimate", store=True)
    cost_finishing = fields.Monetary("Biaya Finishing", compute="_compute_estimate", store=True)
    cost_total = fields.Monetary("Total Biaya", compute="_compute_estimate", store=True)
    price_total = fields.Monetary("Harga Penawaran", compute="_compute_estimate", store=True)
    price_unit = fields.Monetary("Harga per Eksemplar", compute="_compute_estimate", store=True)

    sale_order_id = fields.Many2one("sale.order", "Penawaran", copy=False, readonly=True)
    bom_id = fields.Many2one("mrp.bom", "BoM Order", copy=False, readonly=True)
    note = fields.Text("Catatan")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", _("Baru")) == _("Baru"):
                vals["name"] = self.env["ir.sequence"].next_by_code("spkn.print.estimate") or _("Baru")
        return super().create(vals_list)

    @api.onchange("title_id")
    def _onchange_title_id(self):
        title = self.title_id
        if not title:
            return
        self.update(
            {
                "width_mm": title.width_mm,
                "height_mm": title.height_mm,
                "page_count": title.page_count,
                "interior_colors": int(title.interior_colors or 1),
                "cover_colors": int(title.cover_colors or 4),
                "paper_interior_id": title.paper_interior_id,
                "paper_cover_id": title.paper_cover_id,
                "binding_type": title.binding_type,
                "cover_finish": title.cover_finish,
                "product_id": title.product_id,
            }
        )
        if not self.partner_id and title.customer_id:
            self.partner_id = title.customer_id

    @api.depends("workcenter_print_id")
    def _compute_machine_rate(self):
        for rec in self:
            rec.machine_rate = rec.workcenter_print_id.costs_hour

    @api.depends("plate_product_id")
    def _compute_plate_price(self):
        for rec in self:
            rec.plate_price = rec.plate_product_id.standard_price

    @api.depends(
        "quantity", "width_mm", "height_mm", "page_count", "interior_colors", "cover_colors",
        "paper_interior_id", "paper_cover_id", "bleed_mm", "gripper_mm", "pages_per_signature",
        "paper_bulk", "spoilage_pct", "setup_sheets_per_form", "press_units", "press_speed",
        "setup_hours_per_form", "machine_rate", "plate_price", "ink_cost_per_1000",
        "binding_cost_per_copy", "finish_cost_per_sheet", "margin_pct", "cover_finish",
    )
    def _compute_estimate(self):
        for rec in self:
            rec.update(rec._calculate())

    def _plano_size_mm(self, paper):
        if not paper:
            return 650.0, 1000.0
        return paper.spkn_plano_width_cm * 10.0, paper.spkn_plano_height_cm * 10.0

    def _calculate(self):
        """Hitung kebutuhan cetak. Satu plat set (form) = satu sisi lembar plano."""
        self.ensure_one()
        qty = max(self.quantity, 0)
        spoil = (self.spoilage_pct or 0.0) / 100.0
        units = max(self.press_units, 1)

        # --- Isi ---
        gsm = self.paper_interior_id.spkn_paper_gsm or 70.0
        spine = (self.page_count / 2.0) * gsm * (self.paper_bulk or 1.0) / 1000.0
        pw, ph = self._plano_size_mm(self.paper_interior_id)
        usable_w, usable_h = pw - self.gripper_mm, ph - self.gripper_mm
        page_w = self.width_mm + 2 * self.bleed_mm
        page_h = self.height_mm + 2 * self.bleed_mm
        up = _fit(usable_w, usable_h, page_w, page_h)
        forms = math.ceil(self.page_count / up) if up and self.page_count else 0
        signatures = (
            math.ceil(self.page_count / self.pages_per_signature)
            if self.pages_per_signature and self.page_count
            else 0
        )
        sheets_net = math.ceil(qty * forms / 2.0)
        sheets_spoil = math.ceil(sheets_net * spoil) + math.ceil(
            forms * self.setup_sheets_per_form / 2.0
        )
        passes_int = math.ceil(self.interior_colors / units) if self.interior_colors else 0
        impressions_int = math.ceil(qty * (1 + spoil) * forms * passes_int)
        plates_int = forms * self.interior_colors

        # --- Sampul (satu sisi) ---
        cw, ch = self._plano_size_mm(self.paper_cover_id)
        cover_w = 2 * self.width_mm + spine + 2 * self.bleed_mm
        cover_h = self.height_mm + 2 * self.bleed_mm
        up_cover = _fit(cw - self.gripper_mm, ch - self.gripper_mm, cover_w, cover_h)
        cover_net = math.ceil(qty / up_cover) if up_cover else 0
        cover_spoil = math.ceil(cover_net * spoil) + (self.setup_sheets_per_form if cover_net else 0)
        passes_cov = math.ceil(self.cover_colors / units) if self.cover_colors else 0
        impressions_cov = math.ceil(cover_net * (1 + spoil) * passes_cov)
        plates_cov = self.cover_colors if cover_net else 0

        speed = max(self.press_speed, 1)
        setups = forms * passes_int + (passes_cov if cover_net else 0)
        hours = (impressions_int + impressions_cov) / speed + setups * self.setup_hours_per_form

        sheets_int_total = sheets_net + sheets_spoil
        sheets_cov_total = cover_net + cover_spoil
        cost_paper = sheets_int_total * self.paper_interior_id.standard_price + (
            sheets_cov_total * self.paper_cover_id.standard_price
        )
        cost_plate = (plates_int + plates_cov) * self.plate_price
        cost_ink = (
            (impressions_int * self.interior_colors / max(passes_int, 1))
            + (impressions_cov * self.cover_colors / max(passes_cov, 1))
        ) / 1000.0 * self.ink_cost_per_1000
        cost_machine = hours * self.machine_rate
        cost_binding = qty * self.binding_cost_per_copy
        cost_finishing = (
            sheets_cov_total * self.finish_cost_per_sheet if self.cover_finish != "none" else 0.0
        )
        cost_total = cost_paper + cost_plate + cost_ink + cost_machine + cost_binding + cost_finishing
        price_total = cost_total * (1 + (self.margin_pct or 0.0) / 100.0)
        return {
            "spine_mm": spine,
            "signature_count": signatures,
            "up_interior": up,
            "form_count": forms,
            "sheets_interior_net": sheets_net,
            "sheets_interior_spoil": sheets_spoil,
            "sheets_interior_total": sheets_int_total,
            "plates_interior": plates_int,
            "impressions_interior": impressions_int,
            "up_cover": up_cover,
            "sheets_cover_net": cover_net,
            "sheets_cover_spoil": cover_spoil,
            "sheets_cover_total": sheets_cov_total,
            "plates_cover": plates_cov,
            "impressions_cover": impressions_cov,
            "machine_hours": hours,
            "cost_paper": cost_paper,
            "cost_plate": cost_plate,
            "cost_ink": cost_ink,
            "cost_machine": cost_machine,
            "cost_binding": cost_binding,
            "cost_finishing": cost_finishing,
            "cost_total": cost_total,
            "price_total": price_total,
            "price_unit": price_total / qty if qty else 0.0,
        }

    # ------------------------------------------------------------------
    # Aksi
    # ------------------------------------------------------------------
    def _ensure_product(self):
        self.ensure_one()
        if self.product_id:
            return self.product_id
        if self.title_id:
            self.title_id.action_create_product()
            self.product_id = self.title_id.product_id
            return self.product_id
        raise UserError(_("Isi Judul Buku atau Produk Barang Jadi lebih dulu."))

    def action_create_bom(self):
        for rec in self:
            if not rec.up_interior or not rec.form_count:
                raise UserError(_("Ukuran buku tidak muat di kertas plano isi. Periksa spesifikasi."))
            product = rec._ensure_product()
            if rec.bom_id:
                continue
            rec.bom_id = self.env["mrp.bom"].create(rec._prepare_bom_vals(product))
        return self._action_open(self.bom_id)

    def _prepare_bom_vals(self, product):
        self.ensure_one()
        operations = []
        if self.workcenter_print_id:
            operations.append(
                (0, 0, {
                    "name": _("Cetak isi"),
                    "workcenter_id": self.workcenter_print_id.id,
                    "sequence": 10,
                    "time_mode": "manual",
                    "time_cycle_manual": self.machine_hours * 60.0,
                })
            )
        if self.workcenter_bind_id:
            operations.append(
                (0, 0, {
                    "name": _("Lipat, komplit, jilid, potong"),
                    "workcenter_id": self.workcenter_bind_id.id,
                    "sequence": 20,
                    "time_mode": "manual",
                    "time_cycle_manual": 0.0,
                })
            )
        lines = []
        if self.paper_interior_id:
            lines.append((0, 0, {
                "product_id": self.paper_interior_id.id,
                "product_qty": self.sheets_interior_total,
                "product_uom_id": self.paper_interior_id.uom_id.id,
                "spkn_allowance_pct": 0.0,
            }))
        if self.paper_cover_id:
            lines.append((0, 0, {
                "product_id": self.paper_cover_id.id,
                "product_qty": self.sheets_cover_total,
                "product_uom_id": self.paper_cover_id.uom_id.id,
                "spkn_allowance_pct": 0.0,
            }))
        if self.plate_product_id and (self.plates_interior + self.plates_cover):
            lines.append((0, 0, {
                "product_id": self.plate_product_id.id,
                "product_qty": self.plates_interior + self.plates_cover,
                "product_uom_id": self.plate_product_id.uom_id.id,
                "spkn_fixed_qty": True,
            }))
        return {
            "product_tmpl_id": product.product_tmpl_id.id,
            "product_id": product.id,
            "product_qty": self.quantity,
            "type": "normal",
            "code": self.name,
            "spkn_estimate_ref": self.name,
            "company_id": self.company_id.id,
            "operation_ids": operations,
            "bom_line_ids": lines,
        }

    def action_create_quotation(self):
        for rec in self:
            if rec.sale_order_id:
                continue
            product = rec._ensure_product()
            rec.sale_order_id = self.env["sale.order"].create({
                "partner_id": rec.partner_id.id,
                "company_id": rec.company_id.id,
                "origin": rec.name,
                "order_line": [(0, 0, {
                    "product_id": product.id,
                    "product_uom_qty": rec.quantity,
                    "price_unit": rec.price_unit,
                    "name": rec._sale_line_description(product),
                })],
            })
            rec.state = "quoted"
        return self._action_open(self.sale_order_id)

    def _sale_line_description(self, product):
        self.ensure_one()
        binding = dict(BINDING_TYPES).get(self.binding_type, "")
        return _(
            "%(product)s\nUkuran %(w)sx%(h)s mm, %(pages)s hlm, isi %(ci)s warna, "
            "sampul %(cc)s warna, %(binding)s",
            product=product.display_name,
            w=int(self.width_mm), h=int(self.height_mm), pages=self.page_count,
            ci=self.interior_colors, cc=self.cover_colors, binding=binding,
        )

    def action_cancel(self):
        self.write({"state": "cancel"})

    def action_draft(self):
        self.write({"state": "draft"})

    def _action_open(self, records):
        if len(records) != 1:
            return True
        return {
            "type": "ir.actions.act_window",
            "res_model": records._name,
            "res_id": records.id,
            "view_mode": "form",
        }
