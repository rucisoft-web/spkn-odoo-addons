from datetime import date

from odoo.tests import TransactionCase, tagged

from ..models import pph21


@tagged("post_install", "-at_install")
class TestPph21Tables(TransactionCase):
    def test_ter_rates(self):
        self.assertEqual(pph21.ter_rate("A", 5_400_000), 0)
        self.assertEqual(pph21.ter_rate("A", 5_400_001), 0.25)
        self.assertEqual(pph21.ter_rate("A", 10_000_000), 2)
        self.assertEqual(pph21.ter_rate("B", 10_000_000), 1.5)
        self.assertEqual(pph21.ter_rate("C", 10_000_000), 1.5)
        self.assertEqual(pph21.ter_rate("A", 2_000_000_000), 34)
        for table in pph21.TER_TABLES.values():
            uppers = [u for u, _r in table if u]
            rates = [r for _u, r in table]
            self.assertEqual(uppers, sorted(uppers))
            self.assertEqual(rates, sorted(rates))
        self.assertEqual(len(pph21.TER_A), 44)
        self.assertEqual(len(pph21.TER_B), 40)
        self.assertEqual(len(pph21.TER_C), 41)

    def test_ptkp_and_pasal17(self):
        self.assertEqual(pph21.ptkp("TK/0"), 54_000_000)
        self.assertEqual(pph21.ptkp("K/0"), 58_500_000)
        self.assertEqual(pph21.ptkp("K/3"), 72_000_000)
        self.assertEqual(pph21.pasal17(60_000_000), 3_000_000)
        self.assertEqual(pph21.pasal17(100_000_000), 3_000_000 + 6_000_000)

    def test_annual(self):
        # bruto 120 jt, iuran pensiun 3,6 jt, TK/0: neto 110,4 jt, PKP 56,4 jt -> 2.820.000
        self.assertEqual(pph21.annual_pph21(120_000_000, 3_600_000, 12, "TK/0"), 2_820_000)


@tagged("post_install", "-at_install")
class TestPayslip(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.structure = cls.env.ref("spkn_id_payroll.structure_spkn_id")
        cls.employee = cls.env["hr.employee"].create({
            "name": "Operator Cetak", "spkn_ptkp_status": "TK/0",
        })
        cls.contract = cls.env["hr.contract"].create({
            "name": "Kontrak Operator",
            "employee_id": cls.employee.id,
            "wage": 9_500_000,
            "struct_id": cls.structure.id,
            "date_start": date(2027, 1, 1),
            "state": "open",
        })

    def _payslip(self, month, inputs=None):
        slip = self.env["hr.payslip"].create({
            "employee_id": self.employee.id,
            "contract_id": self.contract.id,
            "struct_id": self.structure.id,
            "date_from": date(2027, month, 1),
            "date_to": date(2027, month, 28),
        })
        if inputs:
            slip.input_line_ids = [
                (0, 0, {"name": code, "code": code, "amount": amount, "contract_id": self.contract.id})
                for code, amount in inputs.items()
            ]
        slip.compute_sheet()
        return slip

    def _line(self, slip, code):
        return sum(slip.line_ids.filtered(lambda l: l.code == code).mapped("total"))

    def test_monthly_ter(self):
        slip = self._payslip(1, {"TUNJ": 500_000})
        upah = 10_000_000
        self.assertEqual(self._line(slip, "GROSS"), upah)
        self.assertEqual(self._line(slip, "BPJSKES_C"), 400_000)
        self.assertEqual(self._line(slip, "BPJSKES_E"), -100_000)
        self.assertEqual(self._line(slip, "JHT_E"), -200_000)
        self.assertEqual(self._line(slip, "JP_E"), -100_000)
        self.assertEqual(self._line(slip, "JKK_C"), 24_000)
        self.assertEqual(self._line(slip, "JKM_C"), 30_000)
        bruto = upah + 400_000 + 24_000 + 30_000
        self.assertEqual(self._line(slip, "BRUTO_PPH"), bruto)
        # 10.454.000 -> kategori A 2,5%
        self.assertEqual(self._line(slip, "PPH21"), -int(bruto * 0.025))
        self.assertEqual(
            self._line(slip, "NET"), upah - 100_000 - 200_000 - 100_000 - int(bruto * 0.025)
        )

    def test_bpjs_caps(self):
        self.contract.wage = 20_000_000
        slip = self._payslip(2)
        self.assertEqual(self._line(slip, "BPJSKES_E"), -120_000)  # batas 12 jt
        self.assertEqual(self._line(slip, "JP_E"), -105_474)  # batas 10.547.400

    def test_december_true_up(self):
        for month in range(1, 12):
            slip = self._payslip(month)
            slip.action_payslip_done()
        withheld = -sum(
            self.env["hr.payslip"].search([("employee_id", "=", self.employee.id)])
            .line_ids.filtered(lambda l: l.code == "PPH21").mapped("total")
        )
        december = self._payslip(12)
        self.assertTrue(december.spkn_is_final_period())
        bruto_month = self._line(december, "BRUTO_PPH")
        pension_month = -(self._line(december, "JHT_E") + self._line(december, "JP_E"))
        annual = pph21.annual_pph21(bruto_month * 12, pension_month * 12, 12, "TK/0")
        self.assertEqual(-self._line(december, "PPH21"), int(annual - withheld))

    def test_ter_category(self):
        self.employee.spkn_ptkp_status = "K/1"
        self.assertEqual(self.employee.spkn_ter_category, "B")
        self.employee.spkn_ptkp_status = "K/3"
        self.assertEqual(self.employee.spkn_ter_category, "C")
