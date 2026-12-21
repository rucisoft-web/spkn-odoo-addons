{
    "name": "SPKN - Data Judul Buku",
    "summary": "Judul buku (ISBN, penulis, edisi, cetakan ke-n, spesifikasi fisik) "
    "dan atribut kertas plano",
    "version": "18.0.1.0.0",
    "category": "Manufacturing",
    "author": "PT Sarana Panca Karya Nusa",
    "license": "LGPL-3",
    "depends": ["product", "stock", "mrp"],
    "data": [
        "security/spkn_security.xml",
        "security/ir.model.access.csv",
        "views/spkn_menus.xml",
        "views/spkn_book_title_views.xml",
        "views/product_template_views.xml",
    ],
    "installable": True,
    "application": True,
}
