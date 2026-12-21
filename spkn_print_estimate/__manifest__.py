{
    "name": "SPKN - Kalkulasi Cetak",
    "summary": "Kalkulator cetak buku: imposisi, katern, kertas plano + insheet, plat, "
    "waktu mesin; membuat penawaran dan BoM per order",
    "version": "18.0.1.0.0",
    "category": "Manufacturing",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["spkn_mrp_print", "sale_management"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_sequence.xml",
        "views/spkn_print_estimate_views.xml",
    ],
    "installable": True,
}
