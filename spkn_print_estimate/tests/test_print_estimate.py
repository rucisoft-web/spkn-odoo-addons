from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestPrintEstimate(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Dinas Pendidikan Kab. Bandung"})
        cls.paper_int = cls.env["product.product"].create({
            "name": "HVS 70 65x100", "is_storable": True, "spkn_is_paper": True,
            "spkn_paper_gsm": 70, "spkn_plano_width_cm": 65, "spkn_plano_height_cm": 100,
            "standard_price": 600,
        })
        cls.paper_cov = cls.env["product.product"].create({
            "name": "Art Carton 260 65x100", "is_storable": True, "spkn_is_paper": True,
            "spkn_paper_gsm": 260, "spkn_plano_width_cm": 65, "spkn_plano_height_cm": 100,
            "standard_price": 2500,
        })
        cls.plate = cls.env["product.product"].create({
            "name": "Plat CTP", "is_storable": True, "standard_price": 60000,
        })
        cls.wc = cls.env["mrp.workcenter"].create({"name": "SM 74", "costs_hour": 400000})
        cls.title = cls.env["spkn.book.title"].create({
            "name": "Modul IPA Kelas 7", "code": "MOD07", "own_title": False,
            "customer_id": cls.partner.id, "width_mm": 148, "height_mm": 210, "page_count": 96,
            "interior_colors": "1", "cover_colors": "4",
            "paper_interior_id": cls.paper_int.id, "paper_cover_id": cls.paper_cov.id,
        })

    def _estimate(self, **kw):
        vals = {
            "partner_id": self.partner.id,
            "title_id": self.title.id,
            "quantity": 2000,
            "width_mm": 148, "height_mm": 210, "page_count": 96,
            "interior_colors": 1, "cover_colors": 4,
            "paper_interior_id": self.paper_int.id, "paper_cover_id": self.paper_cov.id,
            "workcenter_print_id": self.wc.id, "plate_product_id": self.plate.id,
        }
        vals.update(kw)
        return self.env["spkn.print.estimate"].create(vals)

    def test_imposition(self):
        est = self._estimate()
        # A5 + bleed (154 x 216) pada plano 640 x 990: 4 x 4 = 16 halaman per sisi
        self.assertEqual(est.up_interior, 16)
        self.assertEqual(est.form_count, 6)  # 96 / 16
        self.assertEqual(est.signature_count, 6)
        self.assertEqual(est.sheets_interior_net, 6000)  # 2000 x 6 / 2
        self.assertEqual(est.sheets_interior_spoil, 180 + 150)  # 3% + 6 x 50 / 2
        self.assertEqual(est.plates_interior, 6)
        self.assertEqual(est.plates_cover, 4)
        self.assertGreater(est.up_cover, 0)
        self.assertAlmostEqual(est.machine_rate, 400000)
        self.assertAlmostEqual(est.plate_price, 60000)
        self.assertAlmostEqual(est.cost_plate, 10 * 60000)
        self.assertAlmostEqual(est.cost_paper, 6330 * 600 + est.sheets_cover_total * 2500)
        self.assertAlmostEqual(est.price_total, est.cost_total * 1.2, places=2)
        self.assertAlmostEqual(est.price_unit * 2000, est.price_total, delta=2000)

    def test_quotation_and_bom(self):
        est = self._estimate()
        est.action_create_quotation()
        self.assertEqual(est.state, "quoted")
        order = est.sale_order_id
        self.assertEqual(order.partner_id, self.partner)
        self.assertEqual(order.order_line.product_uom_qty, 2000)
        self.assertEqual(order.order_line.product_id, self.title.product_id)
        self.assertAlmostEqual(order.order_line.price_unit, est.price_unit, places=2)

        est.action_create_bom()
        bom = est.bom_id
        self.assertEqual(bom.product_qty, 2000)
        plate_line = bom.bom_line_ids.filtered(lambda l: l.product_id == self.plate)
        self.assertTrue(plate_line.spkn_fixed_qty)
        self.assertEqual(plate_line.product_qty, 10)
        paper_line = bom.bom_line_ids.filtered(lambda l: l.product_id == self.paper_int)
        self.assertEqual(paper_line.product_qty, est.sheets_interior_total)
        self.assertEqual(paper_line.spkn_allowance_pct, 0.0)
        self.assertEqual(bom.operation_ids.workcenter_id, self.wc)
