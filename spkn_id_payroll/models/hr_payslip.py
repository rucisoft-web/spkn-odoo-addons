from datetime import date

from odoo import models

from . import pph21


class HrPayslip(models.Model):
    _inherit = "hr.payslip"

    # ------------------------------------------------------------------
    # Fungsi yang dipanggil dari aturan gaji (python code)
    # ------------------------------------------------------------------
    def spkn_bpjs_base(self, upah, cap_type=False):
        """Dasar iuran BPJS dengan batas atas (kes/jp)."""
        self.ensure_one()
        company = self.company_id or self.env.company
        if cap_type == "kes" and company.spkn_bpjs_kes_cap:
            return min(upah, company.spkn_bpjs_kes_cap)
        if cap_type == "jp" and company.spkn_bpjs_jp_cap:
            return min(upah, company.spkn_bpjs_jp_cap)
        return upah

    def spkn_jkk_rate(self):
        self.ensure_one()
        return (self.company_id or self.env.company).spkn_bpjs_jkk_rate

    def spkn_is_final_period(self):
        """Masa pajak terakhir: Desember atau bulan kontrak berakhir."""
        self.ensure_one()
        if self.date_to.month == 12:
            return True
        end = self.contract_id.date_end
        return bool(end and self.date_from <= end <= self.date_to)

    def spkn_ter_rate(self, gross):
        self.ensure_one()
        category = self.employee_id.sudo().spkn_ter_category or "A"
        return pph21.ter_rate(category, gross)

    def spkn_pph21(self, gross, pension):
        """PPh 21 bulan ini (positif). Bulan biasa: TER x bruto.

        Masa terakhir: PPh setahun Pasal 17 dikurangi PPh 21 yang sudah dipotong
        Januari sampai bulan sebelumnya (bisa negatif = lebih potong dikembalikan).
        """
        self.ensure_one()
        if not self.spkn_is_final_period():
            return int(gross * self.spkn_ter_rate(gross) / 100.0)
        prev = self._spkn_year_totals()
        months = prev["months"] + 1
        gross_year = prev["BRUTO_PPH"] + gross
        pension_year = prev["IURAN_PENSIUN"] + pension
        status = self.employee_id.sudo().spkn_ptkp_status
        annual = pph21.annual_pph21(gross_year, pension_year, months, status)
        return int(annual - prev["PPH21"])

    def _spkn_year_totals(self):
        """Jumlah dari slip gaji final tahun berjalan sebelum slip ini."""
        self.ensure_one()
        year_start = date(self.date_to.year, 1, 1)
        slips = self.search([
            ("employee_id", "=", self.employee_id.id),
            ("state", "=", "done"),
            ("date_from", ">=", year_start),
            ("date_to", "<", self.date_from),
            ("id", "!=", self.id or 0),
        ])
        totals = {"BRUTO_PPH": 0.0, "IURAN_PENSIUN": 0.0, "PPH21": 0.0}
        for line in slips.line_ids.filtered(lambda l: l.code in totals):
            sign = -1 if line.slip_id.credit_note else 1
            totals[line.code] += sign * line.total
        # baris PPH21 dicatat negatif (potongan)
        totals["PPH21"] = -totals["PPH21"]
        totals["IURAN_PENSIUN"] = abs(totals["IURAN_PENSIUN"])
        totals["months"] = len({(s.date_to.year, s.date_to.month) for s in slips if not s.credit_note})
        return totals

    # ------------------------------------------------------------------
    # Jurnal per departemen
    # ------------------------------------------------------------------
    def _spkn_department_analytic(self):
        self.ensure_one()
        return self.employee_id.department_id.spkn_analytic_account_id

    def _spkn_analytic_for(self, line, account_id, move_line_analytic_ids):
        if move_line_analytic_ids:
            return move_line_analytic_ids
        analytic = line.slip_id._spkn_department_analytic()
        account = self.env["account.account"].browse(account_id)
        if analytic and account.account_type in ("expense", "expense_direct_cost"):
            return {analytic.id: 100}
        return {}

    def _prepare_debit_line(self, line, amount, date, debit_account_id, move_line_analytic_ids):
        analytic = self._spkn_analytic_for(line, debit_account_id, move_line_analytic_ids)
        return super()._prepare_debit_line(line, amount, date, debit_account_id, analytic)

    def _prepare_credit_line(self, line, amount, date, credit_account_id, move_line_analytic_ids):
        analytic = self._spkn_analytic_for(line, credit_account_id, move_line_analytic_ids)
        return super()._prepare_credit_line(line, amount, date, credit_account_id, analytic)
