"""Data contoh SPKN, dibuat sekali saat modul dipasang."""

import logging
from datetime import date

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    company = env.company
    if company.chart_template and company.chart_template != "id" and env["account.move"].search_count(
        [("company_id", "=", company.id)], limit=1
    ):
        _logger.warning("spkn_demo: perusahaan sudah punya transaksi dengan bagan akun lain; data contoh dilewati.")
        return
    _create_demo_data(env)


def _account(env, company, code=None, account_type=None):
    domain = [("company_ids", "in", company.id)]
    if code:
        domain.append(("code", "=", code))
    if account_type:
        domain.append(("account_type", "=", account_type))
    return env["account.account"].search(domain, limit=1)


def _create_demo_data(env):
    env = env(context=dict(env.context, tz="Asia/Jakarta"))
    company = env.company
    idr = env.ref("base.IDR")
    idr.active = True
    company.partner_id.with_context(no_vat_validation=True).write({
        "name": "PT Sarana Panca Karya Nusa" if company.name in ("My Company", "YourCompany") else company.name,
        "country_id": env.ref("base.id").id,
        "city": "Bandung",
        "street": "Jl. Soekarno-Hatta No. 1",
        "vat": "0123456789012345",
    })
    if company.chart_template != "id":
        env["account.chart.template"].try_loading("id", company=company, install_demo=False)
    if company.currency_id != idr and not env["account.move.line"].search_count([("company_id", "=", company.id)], limit=1):
        company.currency_id = idr
    admin = env.ref("base.user_admin")
    admin.tz = "Asia/Jakarta"
    if env["res.lang"]._lang_get("id_ID"):
        admin.lang = "id_ID"
    admin.groups_id += env.ref("mrp.group_mrp_routings") + env.ref("stock.group_production_lot") \
        + env.ref("analytic.group_analytic_accounting") + env.ref("payroll.group_payroll_manager")
    env = env(user=admin.id, su=True, context=dict(env.context, allowed_company_ids=[company.id]))

    Product = env["product.product"]
    wh = env["stock.warehouse"].search([("company_id", "=", company.id)], limit=1)
    stock = wh.lot_stock_id

    def paper(name, gsm, price, code):
        return Product.create({
            "name": name, "default_code": code, "is_storable": True, "spkn_is_paper": True,
            "spkn_paper_gsm": gsm, "spkn_plano_width_cm": 65, "spkn_plano_height_cm": 100,
            "standard_price": price, "purchase_ok": True, "sale_ok": False,
        })

    hvs = paper("HVS 70 gsm 65x100", 70, 620, "KRT-HVS70")
    art = paper("Art Carton 260 gsm 65x100", 260, 2600, "KRT-AC260")
    plate = Product.create({"name": "Plat CTP 72x102", "default_code": "PLT-72", "is_storable": True, "standard_price": 65000})
    glue = Product.create({"name": "Lem Hotmelt", "default_code": "LEM-HM", "is_storable": True, "standard_price": 45000})
    for p, q in ((hvs, 60000), (art, 5000), (plate, 200), (glue, 100)):
        env["stock.quant"]._update_available_quantity(p, stock, q)

    wc_ctp = env["mrp.workcenter"].create({"name": "CTP", "code": "CTP", "costs_hour": 150000, "spkn_requires_proof": True})
    wc_sm = env["mrp.workcenter"].create({"name": "Heidelberg SM 74", "code": "SM74", "costs_hour": 450000, "spkn_requires_proof": True})
    wc_lam = env["mrp.workcenter"].create({"name": "Laminasi", "code": "LAM", "costs_hour": 120000})
    wc_bind = env["mrp.workcenter"].create({"name": "Jilid Lem Panas", "code": "JLD", "costs_hour": 180000})

    author1 = env["res.partner"].create({"name": "Dr. Asep Suryana", "city": "Bandung"})
    author2 = env["res.partner"].create({"name": "Rina Kartika, M.Pd.", "city": "Cimahi"})
    dinas = env["res.partner"].create({"name": "Dinas Pendidikan Kabupaten Bandung", "is_company": True, "city": "Soreang"})
    gramedia = env["res.partner"].create({"name": "Toko Buku Merdeka", "is_company": True, "city": "Bandung",
                                          "spkn_consignment_fee_pct": 30})
    toko2 = env["res.partner"].create({"name": "Toko Buku Pelajar Cimahi", "is_company": True, "city": "Cimahi",
                                       "spkn_consignment_fee_pct": 25})
    vendor = env["res.partner"].with_context(no_vat_validation=True).create(
        {"name": "CV Jilid Benang Sejahtera", "is_company": True, "vat": "0987654321098765", "city": "Bandung"})

    Title = env["spkn.book.title"]
    t1 = Title.create({
        "name": "Atlas Jawa Barat", "code": "JDL001", "isbn": "978-602-8519-93-9",
        "author_ids": [(6, 0, [author1.id])], "edition": 2, "publish_year": 2026,
        "width_mm": 210, "height_mm": 297, "page_count": 64, "interior_colors": "4", "cover_colors": "4",
        "paper_interior_id": hvs.id, "paper_cover_id": art.id, "binding_type": "perfect",
        "cover_finish": "laminate_doff", "reorder_min_qty": 500,
        "royalty_ids": [(0, 0, {"partner_id": author1.id, "rate_pct": 10, "basis": "net"})],
    })
    t2 = Title.create({
        "name": "Matematika Asyik Kelas 7", "code": "JDL002", "author_ids": [(6, 0, [author2.id])],
        "width_mm": 176, "height_mm": 250, "page_count": 160, "interior_colors": "1", "cover_colors": "4",
        "paper_interior_id": hvs.id, "paper_cover_id": art.id, "binding_type": "perfect",
        "royalty_ids": [(0, 0, {"partner_id": author2.id, "rate_pct": 8, "basis": "list"})],
    })
    t3 = Title.create({
        "name": "Buku Modul IPA Kabupaten Bandung", "code": "MOD007", "own_title": False,
        "customer_id": dinas.id, "width_mm": 148, "height_mm": 210, "page_count": 96,
        "interior_colors": "1", "cover_colors": "4", "paper_interior_id": hvs.id, "paper_cover_id": art.id,
    })
    (t1 | t2 | t3).action_create_product()
    t1.product_tmpl_id.list_price = 95000
    t2.product_tmpl_id.list_price = 68000

    # BoM standar Atlas Jawa Barat
    bom = env["mrp.bom"].create({
        "product_tmpl_id": t1.product_tmpl_id.id, "product_qty": 1, "code": "STD",
        "operation_ids": [
            (0, 0, {"name": "Pembuatan plat CTP", "workcenter_id": wc_ctp.id, "sequence": 5, "time_cycle_manual": 0.05}),
            (0, 0, {"name": "Cetak isi", "workcenter_id": wc_sm.id, "sequence": 10, "spkn_scrap_pct": 3, "time_cycle_manual": 0.3}),
            (0, 0, {"name": "Cetak sampul + laminasi", "workcenter_id": wc_lam.id, "sequence": 20, "spkn_scrap_pct": 1, "time_cycle_manual": 0.1}),
            (0, 0, {"name": "Lipat, komplit, jilid, potong", "workcenter_id": wc_bind.id, "sequence": 30, "spkn_scrap_pct": 1.5, "time_cycle_manual": 0.2}),
        ],
    })
    ops = {o.name: o for o in bom.operation_ids}
    bom.bom_line_ids = [
        (0, 0, {"product_id": hvs.id, "product_qty": 4, "operation_id": ops["Cetak isi"].id}),
        (0, 0, {"product_id": art.id, "product_qty": 0.25, "operation_id": ops["Cetak sampul + laminasi"].id}),
        (0, 0, {"product_id": plate.id, "product_qty": 12, "spkn_fixed_qty": True, "operation_id": ops["Pembuatan plat CTP"].id}),
        (0, 0, {"product_id": glue.id, "product_qty": 0.01, "operation_id": ops["Lipat, komplit, jilid, potong"].id}),
    ]

    # Kalkulasi cetak untuk Dinas
    est = env["spkn.print.estimate"].create({
        "partner_id": dinas.id, "title_id": t3.id, "product_id": t3.product_id.id, "quantity": 2000,
        "width_mm": 148, "height_mm": 210, "page_count": 96, "interior_colors": 1, "cover_colors": 4,
        "paper_interior_id": hvs.id, "paper_cover_id": art.id,
        "workcenter_print_id": wc_sm.id, "workcenter_bind_id": wc_bind.id, "plate_product_id": plate.id,
    })
    est2 = est.copy({"quantity": 5000})
    est.action_create_quotation()
    est.action_create_bom()

    # Perintah produksi cetak ulang (proof disetujui, sebagian berjalan)
    def make_mo(qty):
        mo = env["mrp.production"].create({"product_id": t1.product_id.id, "bom_id": bom.id, "product_qty": qty})
        mo.action_confirm()
        return mo

    mo1 = make_mo(1000)
    mo1.action_spkn_proof_approve()
    wos = mo1.workorder_ids.sorted("id")
    wos[0].button_start(); wos[0].button_finish()
    wos[0].spkn_qty_good = 12
    wos[1].button_start()
    wos[1].write({"spkn_qty_good": 960, "spkn_qty_rejected": 55, "spkn_reject_reason": "Register warna meleset"})
    mo2 = make_mo(1500)  # proof menunggu

    # Selesaikan satu order agar stok buku ada (cetakan ke-3)
    mo3 = make_mo(800)
    mo3.action_spkn_proof_approve()
    mo3.qty_producing = 800
    mo3.action_generate_serial()
    for wo in mo3.workorder_ids:
        wo.button_start()
        wo.button_finish()
    mo3.button_mark_done()

    # Konsinyasi
    gramedia.action_spkn_create_consignment_location()
    toko2.action_spkn_create_consignment_location()
    loc = gramedia.spkn_consignment_location_id
    lot = mo3.lot_producing_id
    pick = env["stock.picking"].create({
        "picking_type_id": wh.int_type_id.id, "location_id": stock.id, "location_dest_id": loc.id,
        "partner_id": gramedia.id, "origin": "Titipan Toko Buku Merdeka",
        "move_ids": [(0, 0, {"name": t1.product_id.name, "product_id": t1.product_id.id, "product_uom_qty": 200,
                             "product_uom": t1.product_id.uom_id.id, "location_id": stock.id, "location_dest_id": loc.id})],
    })
    pick.action_confirm(); pick.action_assign()
    pick.move_ids.move_line_ids.lot_id = lot
    pick.move_ids.picked = True
    pick.button_validate()
    cs = env["spkn.consignment.sale"].create({"partner_id": gramedia.id, "period_start": date(2026, 11, 1), "period_end": date(2026, 11, 30)})
    cs.action_load_stock()
    cs.line_ids.quantity = 45
    cs.action_confirm()
    cs.action_create_invoice()
    cs.invoice_id.action_post()
    cs2 = env["spkn.consignment.sale"].create({"partner_id": gramedia.id, "period_start": date(2026, 12, 1), "period_end": date(2026, 12, 31)})
    cs2.action_load_stock()
    cs2.line_ids.quantity = 30

    # Penjualan untuk royalti
    def inv(partner, product, qty, price, d):
        m = env["account.move"].create({"move_type": "out_invoice", "partner_id": partner.id, "invoice_date": d,
            "invoice_line_ids": [(0, 0, {"product_id": product.id, "quantity": qty, "price_unit": price, "tax_ids": [(5, 0, 0)]})]})
        m.action_post()
        return m

    inv(dinas, t1.product_id, 300, 85000, date(2026, 10, 15))
    inv(dinas, t2.product_id, 500, 60000, date(2026, 11, 3))
    company.spkn_royalty_expense_account_id = _account(env, company, account_type="expense")
    stmts = env["spkn.royalty.statement"]._generate_for_period(date(2026, 7, 1), date(2026, 12, 31))
    stmts[:1].action_confirm()

    # PPh
    company.spkn_wht_nitku = "0123456789012345000000"
    company.spkn_wht_payable42_account_id = _account(env, company, "21210040") or env["account.account"].create(
        {"code": "21210040", "name": "Hutang Pajak PPh 4(2)", "account_type": "liability_current"})
    company.spkn_wht_payable23_account_id = _account(env, company, "21210020") or _account(env, company, account_type="liability_current")
    company.spkn_wht_payable21_account_id = _account(env, company, "21210010") or company.spkn_wht_payable23_account_id
    company.spkn_wht_prepaid23_account_id = _account(env, company, "11510030") or _account(env, company, account_type="asset_prepayments")
    company.action_spkn_create_wht_taxes()
    pph23 = env["account.tax"].search([("name", "=", "PPh 23 Jasa 2%"), ("company_id", "=", company.id)])
    pph23.spkn_tax_object_code = "24-104-14"
    bill = env["account.move"].create({"move_type": "in_invoice", "partner_id": vendor.id, "invoice_date": date(2026, 12, 10),
        "ref": "INV/JB/2612/018",
        "invoice_line_ids": [(0, 0, {"name": "Jasa jilid jahit benang 2.000 eks", "quantity": 1, "price_unit": 12_500_000,
                                     "tax_ids": [(6, 0, pph23.ids)],
                                     "account_id": _account(env, company, account_type="expense").id})]})
    bill.action_post()
    bill.spkn_wht_slip_ids.action_post()
    cinv = inv(dinas, t3.product_id, 2000, 6500, date(2026, 12, 12))
    ctx = cinv.action_spkn_customer_withholding()["context"]
    rslip = env["spkn.withholding.slip"].with_context(**ctx).create({})
    rslip.action_post()

    # Gaji
    dep = env["hr.department"].create({"name": "Produksi", "spkn_analytic_account_id": env["account.analytic.account"].create({
        "name": "Departemen Produksi", "plan_id": env["account.analytic.plan"].search([], limit=1).id or env["account.analytic.plan"].create({"name": "Departemen"}).id}).id})
    emp = env["hr.employee"].create({"name": "Budi Santoso", "job_title": "Operator Mesin Cetak", "department_id": dep.id,
        "spkn_ptkp_status": "K/1", "spkn_npwp": "3273012345670001", "spkn_bpjs_kes_number": "0001234567890",
        "spkn_bpjs_tk_number": "21012345678"})
    struct = env.ref("spkn_id_payroll.structure_spkn_id")
    contract = env["hr.contract"].create({"name": "Kontrak Budi Santoso", "employee_id": emp.id, "wage": 6_500_000,
        "struct_id": struct.id, "date_start": date(2026, 1, 1), "state": "open", "department_id": dep.id})
    slip = env["hr.payslip"].create({"employee_id": emp.id, "contract_id": contract.id, "struct_id": struct.id,
        "date_from": date(2026, 11, 1), "date_to": date(2026, 11, 30), "name": "Slip Gaji Budi Santoso November 2026"})
    slip.input_line_ids = [(0, 0, {"name": "Tunjangan tetap", "code": "TUNJ", "amount": 750000, "contract_id": contract.id}),
                           (0, 0, {"name": "Uang lembur", "code": "LEMBUR", "amount": 420000, "contract_id": contract.id})]
    slip.compute_sheet()
    _logger.info("spkn_demo: data contoh SPKN dibuat.")
