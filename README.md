# SPKN Odoo Addons

Modul kustom Odoo 18 Community untuk PT Sarana Panca Karya Nusa (percetakan dan penerbitan buku),
sesuai rancangan "Rancangan sistem manufaktur SPKN di Odoo 18 Community". Odoo menggantikan Accurate
Online sepenuhnya; tidak ada konektor Accurate. Modul bawaan Odoo dan modul OCA dipakai sebagai
dependensi, tidak ditulis ulang.

## Modul

| Modul | Isi | Dependensi utama |
|---|---|---|
| `spkn_book_title` | Data judul: ISBN (tervalidasi), penulis, edisi, cetakan ke-n, spesifikasi fisik; atribut kertas (gsm, ukuran plano, konversi kg ke lembar); menu **Penerbitan & Cetak** | `mrp`, `stock` |
| `spkn_mrp_print` | Komponen berjumlah tetap per order (plat, set-up); persen rusak normal per operasi yang otomatis menambah bahan; nomor cetakan dan lot otomatis `KODE-Cnn-YYMM`; persetujuan proof sebelum cetak; order tidak bisa ditutup tanpa jam kerja; blokir stok negatif; rusak di atas normal; selisih bahan rencana vs realisasi; kartu order cetak (PDF) | `spkn_book_title`, `mrp_account`, `sale_mrp` |
| `spkn_print_estimate` | Kalkulator cetak: imposisi, katern, plat set, kertas plano + insheet, plat, impresi, jam mesin, biaya, harga; tombol **Buat Penawaran** dan **Buat BoM Order** | `spkn_mrp_print`, `sale_management` |
| `spkn_shopfloor` | Layar lantai produksi (kanban per work center): Mulai, Jeda, Selesai dengan input jumlah jadi dan rusak | `spkn_mrp_print` |
| `spkn_consignment` | Titip jual: lokasi stok per toko, kirim titipan, laporan laku (mengurangi stok titipan), tagihan bulanan dengan komisi toko | `spkn_book_title`, `stock_account` |
| `spkn_royalty` | Tarif royalti per judul per penulis, laporan royalti per periode dari faktur dan nota kredit terposting, tagihan royalti ke penulis | `spkn_book_title`, `account` |
| `spkn_id_withholding` | Pajak PPh 21/23/4(2) standar, bukti potong otomatis dari tagihan pemasok, PPh 23 yang dipotong pelanggan (jurnal + rekonsiliasi), ekspor XML e-Bupot Unifikasi (BPPU) Coretax, rekap setoran | `account`, `l10n_id` |
| `spkn_demo` | Data contoh SPKN untuk pelatihan dan uji (kertas, mesin, tiga judul, BoM, kalkulasi, perintah produksi, konsinyasi, royalti, PPh, gaji). Memasang bagan akun Indonesia bila perusahaan belum punya transaksi. **Jangan dipasang di database produksi.** | semua modul di atas |
| `spkn_id_payroll` | Struktur gaji Indonesia: BPJS Kesehatan dan Ketenagakerjaan (dengan batas upah), PPh 21 TER PP 58/2023 dan perhitungan setahun di masa terakhir, THR/lembur/tunjangan lewat input, jurnal gaji dengan analitik per departemen | OCA `payroll`, `payroll_account` |

Modul OCA lain di rancangan (`account_financial_report`, `mis_builder`, `account_reconcile_oca`,
`account_asset_management`, `base_tier_validation`, `mrp_multi_level`, `stock_barcodes`, dan lainnya)
dipasang langsung dari repo OCA cabang `18.0`; repo ini tidak bergantung pada modul tersebut.

## Pemasangan

1. Odoo 18 Community dengan PostgreSQL 16.
2. Clone [OCA/payroll](https://github.com/OCA/payroll) cabang `18.0` (dibutuhkan `spkn_id_payroll`).
3. Tambahkan folder repo ini dan OCA/payroll ke `addons_path`.
4. Perbarui daftar aplikasi, lalu pasang modul. Urutan yang disarankan: `spkn_book_title`,
   `spkn_mrp_print`, `spkn_print_estimate`, `spkn_shopfloor`, `spkn_consignment`, `spkn_royalty`,
   `spkn_id_withholding`, `spkn_id_payroll`.

## Pengaturan setelah pasang

- **Manufaktur > Pengaturan > Pengaman Biaya Produksi (SPKN)**: blokir stok negatif dan wajib jam kerja (aktif secara bawaan).
- **Work center**: isi tarif per jam dan centang *Butuh Proof Disetujui* untuk CTP dan mesin cetak.
- **Operasi BoM**: isi *Rusak Normal (%)* per operasi.
- **Akuntansi > Pengaturan > PPh Potong Pungut (SPKN)**: NITKU, akun utang dan dibayar dimuka PPh, jurnal, lalu klik *Buat Pajak PPh Standar*. Isi **Kode Objek Pajak** di tiap pajak PPh 23 sebelum ekspor e-Bupot.
- **Payroll > Pengaturan > BPJS (SPKN)**: batas upah BPJS Kesehatan, batas upah JP (diperbarui BPJS setiap Maret), tarif JKK sesuai tingkat risiko.
- **Pengaturan > Penerbitan & Cetak**: akun beban dan jurnal tagihan royalti.
- **Karyawan > Pajak & BPJS**: status PTKP (menentukan kategori TER), NPWP/NIK, kepesertaan BPJS.
- **Departemen**: akun analitik untuk jurnal gaji per departemen; isi akun debit/kredit di aturan gaji sesuai bagan akun SPKN.

## Yang perlu dicek sebelum produksi

- Format XML e-Bupot Unifikasi mengikuti template BPPU Coretax (`BpuBulk`). Validasi file hasil ekspor
  dengan XSD/konverter resmi DJP sebelum dipakai; susunan elemen ada di satu fungsi
  (`spkn.withholding.export._bpu_element`) agar mudah disesuaikan. Bukti potong PPh 21 bukan pegawai dan
  PPh 26 tidak termasuk ekspor BPPU.
- Tabel TER dan tarif BPJS mengikuti ketentuan per Desember 2026; perbarui bila ada perubahan regulasi.
- Jurnal konsinyasi ke akun "Persediaan Konsinyasi" belum dibuat otomatis: stok titipan tetap di lokasi
  internal milik SPKN. Bila akun terpisah diperlukan, atur penilaian per lokasi atau tambahkan jurnal di modul ini.
- Rusak di atas normal ditampilkan per order dan per perintah kerja; pembebanan ke "Beban Selisih
  Produksi" memakai fitur *Scrap* Odoo dengan lokasi scrap yang akunnya diarahkan ke beban tersebut.

## Pengujian

```sh
odoo-bin -c odoo.conf -d spkn_test -i spkn_book_title,spkn_mrp_print,spkn_print_estimate,spkn_shopfloor,spkn_consignment,spkn_royalty,spkn_id_withholding,spkn_id_payroll \
  --test-tags /spkn_book_title,/spkn_mrp_print,/spkn_print_estimate,/spkn_shopfloor,/spkn_consignment,/spkn_royalty,/spkn_id_withholding,/spkn_id_payroll \
  --stop-after-init
```

## Lisensi

LGPL-3
