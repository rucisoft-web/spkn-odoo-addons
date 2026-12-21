{
    "name": "SPKN - Layar Lantai Produksi",
    "summary": "Layar sederhana untuk operator: mulai/jeda/selesai operasi, "
    "jumlah jadi dan jumlah rusak (pengganti Shop Floor Enterprise)",
    "version": "18.0.1.0.0",
    "category": "Manufacturing",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["spkn_mrp_print"],
    "data": [
        "security/ir.model.access.csv",
        "wizard/spkn_shopfloor_finish_views.xml",
        "views/mrp_workorder_views.xml",
    ],
    "installable": True,
}
