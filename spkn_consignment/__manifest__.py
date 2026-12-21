{
    "name": "SPKN - Konsinyasi Toko Buku",
    "summary": "Titip jual ke toko buku: lokasi stok per toko, laporan laku, "
    "pengurangan stok titipan, dan tagihan bulanan",
    "version": "18.0.1.0.0",
    "category": "Inventory",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["spkn_book_title", "stock_account", "account"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/res_partner_views.xml",
        "views/spkn_consignment_sale_views.xml",
    ],
    "installable": True,
}
