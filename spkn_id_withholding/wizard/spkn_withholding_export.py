import base64

from lxml import etree

from odoo import _, fields, models
from odoo.exceptions import UserError

from ..models.spkn_withholding_slip import BPPU_TYPES


def _digits(value):
    return "".join(c for c in (value or "") if c.isdigit())


class SpknWithholdingExport(models.TransientModel):
    _name = "spkn.withholding.export"
    _description = "Ekspor e-Bupot Unifikasi (BPPU) Coretax"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    period_month = fields.Integer("Masa", required=True, default=lambda self: fields.Date.today().month)
    period_year = fields.Integer("Tahun", required=True, default=lambda self: fields.Date.today().year)
    include_exported = fields.Boolean("Sertakan yang Sudah Diekspor")
    mark_exported = fields.Boolean("Tandai Sudah Diekspor", default=True)
    file_data = fields.Binary("File XML", readonly=True)
    file_name = fields.Char(readonly=True)
    slip_count = fields.Integer("Jumlah Bukti Potong", readonly=True)

    def _get_slips(self):
        states = ["posted", "exported"] if self.include_exported else ["posted"]
        return self.env["spkn.withholding.slip"].search([
            ("company_id", "=", self.company_id.id),
            ("direction", "=", "withheld"),
            ("wht_type", "in", BPPU_TYPES),
            ("period_month", "=", self.period_month),
            ("period_year", "=", self.period_year),
            ("state", "in", states),
        ], order="date, id")

    def action_export(self):
        self.ensure_one()
        slips = self._get_slips()
        if not slips:
            raise UserError(_("Tidak ada bukti potong final untuk masa %(m)s/%(y)s.",
                              m=self.period_month, y=self.period_year))
        xml = self._build_bpu_bulk(slips)
        self.write({
            "file_data": base64.b64encode(xml),
            "file_name": f"BPPU_{self.period_year}{self.period_month:02d}.xml",
            "slip_count": len(slips),
        })
        if self.mark_exported:
            slips.write({"state": "exported", "export_date": fields.Datetime.now()})
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def _build_bpu_bulk(self, slips):
        """Susun XML impor BPPU Coretax.

        Struktur mengikuti template XML e-Bupot Unifikasi Coretax DJP (BpuBulk).
        Validasi hasilnya dengan XSD/konverter resmi DJP sebelum dipakai produksi.
        """
        company = self.company_id
        tin = _digits(company.vat)
        if len(tin) != 16:
            raise UserError(_("NPWP perusahaan (16 digit) belum diisi di data perusahaan."))
        nitku = _digits(company.spkn_wht_nitku) or f"{tin}000000"
        errors = []
        root = etree.Element("BpuBulk", nsmap={"xsi": "http://www.w3.org/2001/XMLSchema-instance"})
        etree.SubElement(root, "TIN").text = tin
        list_el = etree.SubElement(root, "ListOfBpu")
        for slip in slips:
            if not slip.tax_object_code:
                errors.append(_("%s: kode objek pajak kosong", slip.name))
            if not slip.partner_tin:
                errors.append(_("%s: NPWP/NIK pihak lawan kosong", slip.name))
            list_el.append(self._bpu_element(slip, nitku))
        if errors:
            raise UserError(_("Data belum lengkap:\n%s", "\n".join(errors)))
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)

    def _bpu_element(self, slip, nitku):
        bpu = etree.Element("Bpu")
        values = [
            ("TaxPeriodMonth", str(slip.period_month)),
            ("TaxPeriodYear", str(slip.period_year)),
            ("CounterpartOpt", "Domestic"),
            ("CounterpartPassport", ""),
            ("CounterpartTin", _digits(slip.partner_tin)),
            ("StatusTaxExemption", "N/A"),
            ("TaxCertificate", "N/A"),
            ("TaxObjectCode", slip.tax_object_code or ""),
            ("TaxBase", f"{slip.base_amount:.0f}"),
            ("Rate", f"{slip.rate:g}"),
            ("Document", slip.document_type or "CommercialInvoice"),
            ("DocumentNumber", slip.document_number or slip.name),
            ("DocumentDate", fields.Date.to_string(slip.document_date or slip.date)),
            ("IDPlaceOfBusinessActivity", nitku),
            ("GovTreasurerOpt", "N/A"),
            ("SP2DNumber", ""),
            ("WithholdingDate", fields.Date.to_string(slip.date)),
        ]
        for tag, text in values:
            etree.SubElement(bpu, tag).text = text
        return bpu
