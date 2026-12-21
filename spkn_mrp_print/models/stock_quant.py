from odoo import _, api, models
from odoo.exceptions import ValidationError
from odoo.tools import float_compare


class StockQuant(models.Model):
    _inherit = "stock.quant"

    @api.constrains("quantity", "location_id", "product_id")
    def _check_spkn_negative_stock(self):
        for quant in self:
            company = quant.location_id.company_id or quant.company_id or self.env.company
            if not company.spkn_block_negative_stock:
                continue
            if quant.location_id.usage != "internal" or not quant.product_id.is_storable:
                continue
            rounding = quant.product_id.uom_id.rounding
            if float_compare(quant.quantity, 0.0, precision_rounding=rounding) < 0:
                raise ValidationError(
                    _(
                        "Stok %(product)s di %(location)s akan menjadi %(qty)s. Stok negatif "
                        "tidak diizinkan: catat Penerimaan Barang lebih dulu.",
                        product=quant.product_id.display_name,
                        location=quant.location_id.complete_name,
                        qty=quant.quantity,
                    )
                )
