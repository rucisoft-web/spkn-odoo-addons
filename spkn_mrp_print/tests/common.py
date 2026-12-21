from odoo.tests import Form, TransactionCase


class SpknMrpCommon(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id += cls.env.ref("mrp.group_mrp_routings")
        cls.stock_loc = cls.env.ref("stock.warehouse0").lot_stock_id
        cls.title = cls.env["spkn.book.title"].create({"name": "Atlas Jawa Barat", "code": "JDL007"})
        cls.title.action_create_product()
        cls.book = cls.title.product_id
        cls.paper = cls.env["product.product"].create({
            "name": "HVS 70", "is_storable": True, "spkn_is_paper": True, "standard_price": 500,
        })
        cls.plate = cls.env["product.product"].create({
            "name": "Plat CTP", "is_storable": True, "standard_price": 60000,
        })
        cls.wc_print = cls.env["mrp.workcenter"].create({
            "name": "Mesin Cetak", "spkn_requires_proof": True, "costs_hour": 300000,
        })
        cls.wc_bind = cls.env["mrp.workcenter"].create({"name": "Jilid", "costs_hour": 100000})
        cls.bom = cls.env["mrp.bom"].create({
            "product_tmpl_id": cls.book.product_tmpl_id.id,
            "product_qty": 1,
            "operation_ids": [
                (0, 0, {"name": "Cetak", "workcenter_id": cls.wc_print.id, "sequence": 10,
                        "spkn_scrap_pct": 3.0, "time_cycle_manual": 1}),
                (0, 0, {"name": "Jilid", "workcenter_id": cls.wc_bind.id, "sequence": 20,
                        "spkn_scrap_pct": 2.0, "time_cycle_manual": 1}),
            ],
        })
        op_print = cls.bom.operation_ids.filtered(lambda o: o.name == "Cetak")
        cls.bom.bom_line_ids = [
            (0, 0, {"product_id": cls.paper.id, "product_qty": 4, "operation_id": op_print.id}),
            (0, 0, {"product_id": cls.plate.id, "product_qty": 8, "spkn_fixed_qty": True,
                    "operation_id": op_print.id}),
        ]
        cls.env["stock.quant"]._update_available_quantity(cls.paper, cls.stock_loc, 100000)
        cls.env["stock.quant"]._update_available_quantity(cls.plate, cls.stock_loc, 100)

    def _create_mo(self, qty=1000):
        form = Form(self.env["mrp.production"])
        form.product_id = self.book
        form.bom_id = self.bom
        form.product_qty = qty
        return form.save()
