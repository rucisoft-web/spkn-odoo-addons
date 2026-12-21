from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestBookTitle(TransactionCase):
    def test_isbn_validation(self):
        Title = self.env["spkn.book.title"]
        title = Title.create({"name": "Modul Matematika", "isbn": "978-602-8519-93-9"})
        self.assertTrue(title)
        with self.assertRaises(ValidationError):
            Title.create({"name": "Salah", "isbn": "978-602-8519-93-1"})
        self.assertTrue(Title._isbn_is_valid("0-306-40615-2"))

    def test_create_product(self):
        title = self.env["spkn.book.title"].create({
            "name": "Buku Modul Kab. Bandung", "code": "JDL001", "edition": 2,
        })
        title.action_create_product()
        product = title.product_tmpl_id
        self.assertTrue(product)
        self.assertEqual(product.default_code, "JDL001")
        self.assertEqual(product.tracking, "lot")
        self.assertTrue(product.is_storable)
        self.assertEqual(product.spkn_title_id, title)
        self.assertIn("Ed. 2", product.name)
        self.assertEqual(title.display_name, "[JDL001] Buku Modul Kab. Bandung (Ed. 2)")

    def test_paper_conversion(self):
        paper = self.env["product.template"].create({
            "name": "HVS 70 gsm 65x100",
            "spkn_is_paper": True,
            "spkn_paper_gsm": 70,
            "spkn_plano_width_cm": 65,
            "spkn_plano_height_cm": 100,
        })
        # 0,65 m2 x 70 g = 45,5 g per lembar
        self.assertAlmostEqual(paper.spkn_sheet_weight_kg, 0.0455, places=6)
        self.assertAlmostEqual(paper.spkn_kg_to_sheets(45.5), 1000, places=3)
        self.assertAlmostEqual(paper.spkn_sheets_to_kg(500), 22.75, places=3)
