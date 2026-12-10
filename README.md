# ITGC Access Audit: Pengujian Pengendalian Akses Logis Berbasis Data

[![tests](https://github.com/RahmawanPrimanandaNugraha/itgc-access-audit-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/RahmawanPrimanandaNugraha/itgc-access-audit-automation/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

Prototype alat bantu pemeriksaan ITGC untuk menguji **pengendalian akses logis** secara data-driven. Alurnya mengikuti pendekatan pemeriksaan berbasis bukti: meminta **data ekspor** dari entitas, merekonsiliasi akun Active Directory dengan data pegawai SDM, lalu menyusun **temuan pemeriksaan** lengkap dengan Kondisi, Kriteria, Sebab, Akibat, dan Rekomendasi.

> Seluruh data di repositori ini **sintetis/fiktif**. Tidak ada data milik organisasi mana pun.

**Lihat langsung hasilnya:** [`contoh_output/laporan_hasil_pengujian.md`](contoh_output/laporan_hasil_pengujian.md) (versi siap cetak: `laporan_hasil_pengujian.html`)

![Ringkasan laporan hasil pengujian](docs/img/laporan_ringkasan.png)

---

## Latar belakang

Dalam pemeriksaan atas laporan keuangan maupun kinerja, auditor perlu menilai apakah sistem informasi yang mengolah data keuangan memiliki pengendalian akses yang memadai. Auditor biasanya **tidak diberi akses langsung** ke server entitas. Yang diminta adalah data ekspor, misalnya daftar akun, keanggotaan grup, dan data pegawai, yang kemudian diuji secara mandiri.

Proyek ini mensimulasikan alur tersebut dari awal sampai akhir:

```
Data ekspor entitas ──► Register bukti (SHA-256) ──► 7 prosedur uji ──► Kertas kerja ──► Laporan temuan
(AD + data SDM)
```

## Pengendalian yang diuji

| ID | Pengujian | Risiko | Acuan kriteria |
|---|---|---|---|
| C-01 | Akun pegawai yang telah keluar masih aktif; LastLogonDate setelah tanggal keluar diperlakukan sebagai **indikasi untuk uji lanjut** | Tinggi | SPIP, COBIT 2019 DSS05.04, ISO 27001 A.5.18 |
| C-02 | Akun dormant (tidak login > 90 hari) | Sedang | COBIT 2019 DSS05.04, ISO 27001 A.5.18 |
| C-03 | Password tidak pernah kedaluwarsa pada akun pengguna | Sedang | ISO 27001 A.5.17 |
| C-04 | Hak administrator domain pada pegawai di luar Unit TI | Tinggi | SPIP, ISO 27001 A.8.2, COBIT DSS06.03 |
| C-05 | Konflik **pemisahan tugas** (input + approve pembayaran; master vendor + input pembayaran) | Tinggi | SPIP (pemisahan fungsi), ISO 27001 A.5.3 |
| C-06 | Akun yang tidak dapat ditelusuri ke pemilik yang sah (*orphan*) | Sedang | ISO 27001 A.5.16 |
| C-07 | Akun terindikasi bersama/generik, berdasarkan pola nama/deskripsi sebagai indikator awal | Sedang | ISO 27001 A.5.16 |

Ambang batas, daftar grup privileged, dan matriks pemisahan tugas diatur di [`config/audit_config.json`](config/audit_config.json), sehingga dapat disesuaikan dengan kebijakan entitas tanpa mengubah kode.

## Dokumentasi pemeriksaan

- [`docs/AUDIT_PROCEDURE_TEST_MATRIX.md`](docs/AUDIT_PROCEDURE_TEST_MATRIX.md) berisi prosedur, expected result, bukti, dan traceability.
- [`docs/PORTFOLIO_CASE_STUDY.md`](docs/PORTFOLIO_CASE_STUDY.md) merangkum project dari perspektif portfolio pemeriksaan.
- [`docs/SPKN_MAPPING.md`](docs/SPKN_MAPPING.md) memetakan keluaran prototipe ke SPKN secara ilustratif.

## Keluaran

| File | Isi |
|---|---|
| `laporan_hasil_pengujian.md` / `.html` | Ringkasan hasil, ruang lingkup, register bukti, dan temuan per pengendalian |
| `kertas_kerja_pengecualian.csv` | Kertas kerja seluruh pengecualian, dengan kolom tanggapan entitas dan status tindak lanjut |

Setiap temuan ditulis dengan unsur **Kondisi – Kriteria – Sebab – Akibat – Rekomendasi**. Unsur *Sebab* sengaja diberi label **dugaan**, karena dalam pemeriksaan sebenarnya sebab harus dikonfirmasi kepada entitas, bukan disimpulkan dari data saja.

## Cara menjalankan

Hanya membutuhkan Python 3.10+ dan pustaka standar, tanpa instalasi tambahan.

```bash
# 1. Buat data sintetis (opsional; contoh data sudah tersedia di folder data/)
python scripts/generate_data.py --as-of 2026-11-30 --out data

# 2. Jalankan pengujian
python -m itgc_audit --data data --as-of 2026-11-30 --out output

# 3. Jalankan unit test
python -m unittest -v
```

Contoh keluaran di terminal (dataset demo isu kualitas data):

```
  !! C-01  Akun pegawai yang telah keluar masih aktif                     6 / 145
  !! C-02  Akun tidak aktif digunakan (dormant)                           9 / 139
  ...
Isu kualitas data: 2
  [Kritis] ad_users.csv - Format tanggal: adi.saputra (baris 101 pada file): LastLogonDate bernilai '2026-99-99 25:61:61' tidak valid ...
  [Kritis] hr_pegawai.csv - Unique key: Nilai duplikat: EMP10125
  -> 2 pengecualian perlu verifikasi: C-02/adi.saputra, C-06/citra.hidayat

Total pengecualian: 37
```

## Validasi akurasi

Generator data menyisipkan anomali yang diketahui dan mencatatnya di `data/_ground_truth.json`. File ini **tidak dibaca oleh tool audit**. Sebanyak 22 unit test (dijalankan otomatis oleh GitHub Actions setiap push) membuat data dengan 5 seed berbeda dan memastikan:

- setiap anomali terdeteksi (tidak ada *false negative*);
- tidak ada akun normal yang ikut ditandai (tidak ada *false positive*);
- pada dataset demo isu kualitas data, hanya pengecualian yang benar-benar terdampak yang ditandai *perlu verifikasi*;
- config yang tidak valid ditolak dengan pesan error yang jelas;
- perubahan sekecil apa pun pada file bukti mengubah hash SHA-256-nya;
- file dengan kolom yang tidak lengkap ditolak.

## Menggunakan data Active Directory sungguhan

[`scripts/export_ad.ps1`](scripts/export_ad.ps1) adalah skrip PowerShell **read-only** untuk mengekspor `ad_users.csv` dan `ad_group_members.csv` dari domain, termasuk anggota grup bersarang (*nested group*), dan mencetak hash file untuk serah terima bukti. Data pegawai (`hr_pegawai.csv`) diminta terpisah dari bagian SDM.

> **Catatan pengujian:** `scripts/export_ad.ps1` belum diuji pada lingkungan Active Directory nyata.

## Struktur repositori

```
├── .github/workflows/tests.yml  # lint + unit test otomatis setiap push
├── config/audit_config.json     # parameter uji (ambang, grup privileged, matriks SoD, profil risiko)
├── data/                        # contoh data sintetis (bersih)
├── data_quality_demo/           # contoh data sintetis dengan isu kualitas data
├── contoh_output/               # contoh laporan dan kertas kerja (termasuk data_quality_demo/)
├── docs/                        # matriks prosedur, studi kasus, screenshot
├── itgc_audit/
│   ├── loader.py                # memuat & memvalidasi data, register bukti SHA-256
│   ├── checks.py                # 7 prosedur uji + penandaan pengecualian yang perlu verifikasi
│   ├── catalog.py               # kriteria, sebab, akibat, rekomendasi per pengendalian
│   └── report.py                # laporan Markdown/HTML dan kertas kerja CSV
├── scripts/
│   ├── generate_data.py         # generator data sintetis + ground truth
│   └── export_ad.ps1            # ekspor data dari Active Directory (read-only)
├── tests/test_checks.py
├── pyproject.toml               # metadata proyek dan konfigurasi ruff
└── CHANGELOG.md
```

## Batasan

- `LastLogonDate` di AD berasal dari atribut `lastLogonTimestamp` yang direplikasi dengan jeda hingga ±14 hari. Nilai ini digunakan sebagai indikator, bukan bukti final aktivitas login. Kasus setelah tanggal keluar perlu ditindaklanjuti dengan Security Event Log atau log autentikasi yang relevan.
- C-07 menggunakan pola nama/deskripsi sebagai indikator awal; status shared/generic perlu dikonfirmasi melalui owner, tujuan akun, dan bukti penggunaan.
- Pengujian tidak mencakup log aktivitas aplikasi.
- Service account dikecualikan dari uji akun pegawai dan perlu diuji tersendiri.
- Isu kualitas data juga dapat **menyembunyikan** pengecualian (*false negative*). Contohnya, EmployeeID duplikat dapat membuat akun dinilai berdasarkan data pegawai yang salah. Karena itu, isu kualitas data yang kritis perlu diselesaikan bersama entitas, lalu pengujian dijalankan ulang.
- Jika satu `employee_id` memiliki record SDM yang bertentangan, C-01 mengutamakan record berstatus keluar agar pengecualian tidak hilang. Akun terdampak tetap ditandai **perlu verifikasi**; pemilihan record ini tidak menyelesaikan konflik sumber.

## Kualitas data dan dampaknya terhadap temuan

Loader memeriksa struktur data, kunci unik, format dan konsistensi tanggal, serta duplikasi membership. Tanggal yang tidak valid dicatat sebagai isu kualitas data dan tidak membuat proses audit berhenti.

Isu kualitas data dapat menghasilkan temuan yang keliru. Karena itu, tool **menelusuri dampaknya** ke pengecualian:

- Pengecualian pada akun atau EmployeeID yang memiliki isu data diberi tanda **perlu verifikasi**.
- Akun yang EmployeeID-nya tidak ditemukan di SDM dicocokkan dengan nama pegawai sebagai kunci sekunder, untuk mendeteksi ID yang tidak sinkron.
- Ringkasan laporan menampilkan peringatan, dan kertas kerja memuat kolom `catatan_verifikasi_kualitas_data`.

Untuk melihatnya, jalankan dataset demo:

```bash
python scripts/generate_data.py --as-of 2026-11-30 --out data_quality_demo --quality-issues
python -m itgc_audit --data data_quality_demo --as-of 2026-11-30 --out output/demo
```

Pada demo ini, EmployeeID duplikat membuat satu akun tampak *orphan* (C-06), dan tanggal login yang tidak valid membuat satu akun tampak *dormant* (C-02). Keduanya ditandai untuk diverifikasi, bukan langsung disimpulkan sebagai kelemahan pengendalian.

![Pengecualian yang ditandai perlu verifikasi](docs/img/temuan_perlu_verifikasi.png)

## Rencana pengembangan

- Analisis Windows Security Event Log (4624/4625/4720/4728) untuk menelusuri aktivitas akun dalam temuan C-01 dan C-04.
- Uji akses pada tingkat aplikasi keuangan (matriks role aplikasi, bukan hanya grup AD).
- Perbandingan dua periode untuk memantau tindak lanjut rekomendasi.

## Lisensi

MIT
