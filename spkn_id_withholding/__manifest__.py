{
    "name": "SPKN - PPh Potong Pungut dan e-Bupot",
    "summary": "PPh 21, 22, 23, 4(2): bukti potong dari tagihan pemasok, PPh yang dipotong "
    "pelanggan, ekspor XML e-Bupot Unifikasi (BPPU) Coretax, rekap setoran",
    "version": "18.0.1.0.0",
    "category": "Accounting/Localizations",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["account", "l10n_id"],
    "data": [
        "security/ir.model.access.csv",
        "security/ir_rule.xml",
        "data/ir_sequence.xml",
        "views/account_tax_views.xml",
        "views/spkn_withholding_slip_views.xml",
        "views/account_move_views.xml",
        "views/res_config_settings_views.xml",
        "wizard/spkn_withholding_export_views.xml",
    ],
    "installable": True,
}
