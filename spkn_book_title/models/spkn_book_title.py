from odoo import api, fields, models
from odoo.exceptions import ValidationError

BINDING_TYPES = [
    ("perfect", "Lem panas (perfect binding)"),
    ("saddle", "Jahit kawat (saddle stitch)"),
    ("sewn", "Jahit benang"),
    ("hardcover", "Hard cover"),
]


class SpknBookTitle(models.Model):
    _name = "spkn.book.title"
    _description = "Judul Buku"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "name, edition"

    name = fields.Char("Judul", required=True, tracking=True)
    code = fields.Char(
        "Kode Judul",
        help="Kode pendek dipakai untuk nomor lot cetakan, misalnya JDL001.",
        tracking=True,
    )
    isbn = fields.Char("ISBN", tracking=True)
    author_ids = fields.Many2many("res.partner", string="Penulis")
    publisher_id = fields.Many2one(
        "res.partner",
        "Penerbit",
        default=lambda self: self.env.company.partner_id,
    )
    edition = fields.Integer("Edisi", default=1)
    publish_year = fields.Integer("Tahun Terbit")
    own_title = fields.Boolean(
        "Judul Sendiri",
        default=True,
        help="Centang untuk judul milik penerbit (cetak ulang untuk stok). "
        "Kosongkan untuk judul pesanan pelanggan.",
    )
    customer_id = fields.Many2one("res.partner", "Pelanggan Pemesan")
    product_tmpl_id = fields.Many2one(
        "product.template",
        "Produk Barang Jadi",
        ondelete="restrict",
        help="Satu produk per judul per edisi. Cetakan baru menjadi lot baru.",
    )
    product_id = fields.Many2one(
        "product.product",
        related="product_tmpl_id.product_variant_id",
        string="Varian Produk",
    )
    last_print_number = fields.Integer(
        "Cetakan Terakhir",
        default=0,
        help="Nomor cetakan ke-n terakhir yang sudah dibuat perintah produksinya.",
        tracking=True,
    )
    # Spesifikasi fisik
    width_mm = fields.Float("Lebar (mm)", default=148.0)
    height_mm = fields.Float("Tinggi (mm)", default=210.0)
    page_count = fields.Integer("Jumlah Halaman Isi", default=0)
    interior_colors = fields.Selection(
        [("1", "1 warna"), ("2", "2 warna"), ("4", "4 warna (CMYK)")],
        "Warna Isi",
        default="1",
    )
    cover_colors = fields.Selection(
        [("1", "1 warna"), ("2", "2 warna"), ("4", "4 warna (CMYK)")],
        "Warna Sampul",
        default="4",
    )
    paper_interior_id = fields.Many2one(
        "product.product", "Kertas Isi", domain=[("spkn_is_paper", "=", True)]
    )
    paper_cover_id = fields.Many2one(
        "product.product", "Kertas Sampul", domain=[("spkn_is_paper", "=", True)]
    )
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
    binding_type = fields.Selection(BINDING_TYPES, "Jilid", default="perfect")
    reorder_min_qty = fields.Float(
        "Stok Minimum",
        help="Usulan cetak ulang dibuat bila stok di bawah angka ini "
        "(diterapkan lewat aturan stok minimum produk).",
    )
    note = fields.Html("Catatan")
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        "res.company", default=lambda self: self.env.company, required=True
    )
    qty_available = fields.Float(
        "Stok", related="product_tmpl_id.qty_available", digits="Product Unit of Measure"
    )

    _sql_constraints = [
        (
            "product_tmpl_uniq",
            "unique(product_tmpl_id)",
            "Satu produk hanya boleh terhubung ke satu judul.",
        ),
        ("code_uniq", "unique(code, company_id)", "Kode judul harus unik."),
    ]

    @api.constrains("isbn")
    def _check_isbn(self):
        for rec in self.filtered("isbn"):
            if not self._isbn_is_valid(rec.isbn):
                raise ValidationError(f"ISBN {rec.isbn} tidak valid.")

    @api.model
    def _isbn_is_valid(self, isbn):
        digits = [c for c in isbn if c.isdigit() or c in "Xx"]
        if len(digits) == 13 and all(c.isdigit() for c in digits):
            total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(digits))
            return total % 10 == 0
        if len(digits) == 10:
            total = 0
            for i, c in enumerate(digits):
                value = 10 if c in "Xx" else int(c)
                total += value * (10 - i)
            return total % 11 == 0
        return False

    @api.depends("name", "edition", "code")
    def _compute_display_name(self):
        for rec in self:
            name = rec.name or ""
            if rec.edition and rec.edition > 1:
                name = f"{name} (Ed. {rec.edition})"
            if rec.code:
                name = f"[{rec.code}] {name}"
            rec.display_name = name

    def action_create_product(self):
        """Buat produk barang jadi (FIFO, lacak lot) untuk judul tanpa produk."""
        for rec in self.filtered(lambda r: not r.product_tmpl_id):
            vals = rec._prepare_product_vals()
            rec.product_tmpl_id = self.env["product.template"].create(vals)
        return True

    def _prepare_product_vals(self):
        self.ensure_one()
        return {
            "name": self.name if self.edition <= 1 else f"{self.name} Ed. {self.edition}",
            "default_code": self.code,
            "barcode": "".join(c for c in (self.isbn or "") if c.isdigit()) or False,
            "type": "consu",
            "is_storable": True,
            "tracking": "lot",
            "sale_ok": True,
            "purchase_ok": False,
            "spkn_title_id": self.id,
        }

    def _next_print_number(self):
        self.ensure_one()
        return (self.last_print_number or 0) + 1
