{
    "name": "SPKN - Gaji Indonesia",
    "summary": "Aturan gaji Indonesia di atas OCA payroll: PPh 21 TER (PP 58/2023), "
    "BPJS Kesehatan dan Ketenagakerjaan, THR, jurnal gaji per departemen",
    "version": "18.0.1.0.0",
    "category": "Payroll Localization",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["payroll", "payroll_account", "hr_contract"],
    "data": [
        "data/hr_salary_rule_category.xml",
        "data/hr_salary_rule.xml",
        "data/hr_payroll_structure.xml",
        "views/hr_employee_views.xml",
        "views/hr_department_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
}
