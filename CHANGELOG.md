# Changelog

## Unreleased
- C-01 tetap mendeteksi akun pegawai keluar ketika `employee_id` duplikat memiliki record SDM yang bertentangan; pengecualian terkait ditandai **perlu verifikasi**.
- Menambahkan pemetaan ilustratif keluaran prototipe ke SPKN.

## v1.0.1 - 2026-12-07
- Validasi config diperketat: dormant_days harus bilangan bulat positif, daftar harus berisi teks, regex pola akun diuji, struktur sod_conflicts diperiksa.
- Karakter `|` dan baris baru pada isi tabel Markdown di-escape agar tabel tidak rusak.
- Skrip export_ad.ps1 memakai InvariantCulture untuk format tanggal.
- Dokumen matriks prosedur: placeholder `{dormant_days}` yang tidak terisi diperbaiki dan kolom expected result diselaraskan dengan katalog.

## v1.0.0 - 2026-12-04

### Pengujian
- Tujuh prosedur uji pengendalian akses logis (C-01 s.d. C-07): akun pegawai keluar, dormant, password tidak kedaluwarsa, akses privileged, pemisahan tugas, orphan, dan akun bersama.
- Indikasi LastLogonDate setelah tanggal keluar ditandai untuk uji lanjut dengan log autentikasi.

### Kualitas data dan bukti
- Register bukti SHA-256 untuk setiap file yang diterima dari entitas.
- Validasi kualitas data: kolom wajib, kunci unik, format dan konsistensi tanggal, duplikasi membership.
- Pengecualian yang kemungkinan dipengaruhi isu kualitas data ditandai **perlu verifikasi**, termasuk pencocokan nama sebagai kunci sekunder untuk akun yang EmployeeID-nya tidak ditemukan.

### Pelaporan
- Laporan Markdown/HTML berformat Kondisi–Kriteria–Sebab–Akibat–Rekomendasi, matriks prosedur, dan dasar penilaian risiko Likelihood × Impact dari config.
- Kertas kerja CSV dengan kolom tanggapan entitas, catatan verifikasi, dan status tindak lanjut.

### Kualitas kode
- Validasi config di awal dengan pesan error yang jelas.
- 21 unit test, termasuk validasi terhadap ground truth pada 5 seed data dan dataset demo isu kualitas data.
- Lint dan format dengan ruff; tes otomatis melalui GitHub Actions.
