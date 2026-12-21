{
    "name": "SPKN - Data Contoh",
    "summary": "Data contoh SPKN untuk pelatihan dan uji: kertas, mesin, judul, BoM, kalkulasi, "
    "perintah produksi, konsinyasi, royalti, PPh, dan gaji. Jangan dipasang di database produksi.",
    "version": "18.0.1.0.0",
    "category": "Hidden",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": [
        "spkn_print_estimate",
        "spkn_shopfloor",
        "spkn_consignment",
        "spkn_royalty",
        "spkn_id_withholding",
        "spkn_id_payroll",
    ],
    "post_init_hook": "post_init_hook",
    "installable": True,
}
