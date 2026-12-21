{
    "name": "SPKN - Royalti Penulis",
    "summary": "Tarif royalti per judul per penulis, perhitungan royalti per periode "
    "dari faktur penjualan, dan tagihan royalti ke penulis",
    "version": "18.0.1.0.0",
    "category": "Accounting",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["spkn_book_title", "account"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/spkn_book_title_views.xml",
        "views/spkn_royalty_statement_views.xml",
        "wizard/spkn_royalty_generate_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
}
