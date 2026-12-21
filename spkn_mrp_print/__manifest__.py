{
    "name": "SPKN - Perintah Produksi Cetak",
    "summary": "Komponen jumlah tetap per order, persen rusak per operasi, lot cetakan "
    "otomatis, persetujuan proof, pengaman BDP, kartu order cetak",
    "version": "18.0.1.0.0",
    "category": "Manufacturing",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["spkn_book_title", "mrp_account", "sale_mrp"],
    "data": [
        "security/ir.model.access.csv",
        "views/mrp_bom_views.xml",
        "views/mrp_workcenter_views.xml",
        "views/mrp_production_views.xml",
        "views/res_config_settings_views.xml",
        "report/mrp_production_card.xml",
    ],
    "installable": True,
}
