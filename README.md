# ITGC Access Audit: Pengujian Pengendalian Akses Logis Berbasis Data

Prototype alat bantu pemeriksaan ITGC untuk menguji **pengendalian akses logis** secara data-driven. Alurnya mengikuti pendekatan pemeriksaan berbasis bukti: meminta **data ekspor** dari entitas, merekonsiliasi akun Active Directory dengan data pegawai SDM, lalu menyusun **temuan pemeriksaan** lengkap dengan Kondisi, Kriteria, Sebab, Akibat, dan Rekomendasi.

> Seluruh data di repositori ini **sintetis/fiktif**. Tidak ada data milik organisasi mana pun.

**Lihat langsung hasilnya:** [`contoh_output/laporan_hasil_pengujian.md`](contoh_output/laporan_hasil_pengujian.md) (versi siap cetak: `laporan_hasil_pengujian.html`)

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

Contoh keluaran di terminal:

```
  !! C-01  Akun pegawai yang telah keluar masih aktif                     6 / 146
  !! C-02  Akun tidak aktif digunakan (dormant)                           8 / 140
  ...
Total pengecualian: 35
```

## Validasi akurasi

Generator data menyisipkan anomali yang diketahui dan mencatatnya di `data/_ground_truth.json`. File ini **tidak dibaca oleh tool audit**. Unit test membuat data dengan 5 seed berbeda dan memastikan:

- setiap anomali terdeteksi (tidak ada *false negative*);
- tidak ada akun normal yang ikut ditandai (tidak ada *false positive*);
- perubahan sekecil apa pun pada file bukti mengubah hash SHA-256-nya;
- file dengan kolom yang tidak lengkap ditolak.

## Menggunakan data Active Directory sungguhan

[`scripts/export_ad.ps1`](scripts/export_ad.ps1) adalah skrip PowerShell **read-only** untuk mengekspor `ad_users.csv` dan `ad_group_members.csv` dari domain, termasuk anggota grup bersarang (*nested group*), dan mencetak hash file untuk serah terima bukti. Data pegawai (`hr_pegawai.csv`) diminta terpisah dari bagian SDM.

## Struktur repositori

```
├── config/audit_config.json     # parameter uji (ambang, grup privileged, matriks SoD)
├── data/                        # contoh data sintetis
├── contoh_output/               # contoh laporan dan kertas kerja
├── itgc_audit/
│   ├── loader.py                # memuat & memvalidasi data, register bukti SHA-256
│   ├── checks.py                # 7 prosedur uji
│   ├── catalog.py               # kriteria, sebab, akibat, rekomendasi per pengendalian
│   └── report.py                # laporan Markdown/HTML dan kertas kerja CSV
├── scripts/
│   ├── generate_data.py         # generator data sintetis + ground truth
│   └── export_ad.ps1            # ekspor data dari Active Directory (read-only)
└── tests/test_checks.py
```

## Batasan

- `LastLogonDate` di AD berasal dari atribut `lastLogonTimestamp` yang direplikasi dengan jeda hingga ±14 hari. Nilai ini digunakan sebagai indikator, bukan bukti final aktivitas login. Kasus setelah tanggal keluar perlu ditindaklanjuti dengan Security Event Log atau log autentikasi yang relevan.
- C-07 menggunakan pola nama/deskripsi sebagai indikator awal; status shared/generic perlu dikonfirmasi melalui owner, tujuan akun, dan bukti penggunaan.
- Pengujian tidak mencakup log aktivitas aplikasi.
- Service account dikecualikan dari uji akun pegawai dan perlu diuji tersendiri.

## Data quality checks

Loader memeriksa struktur data, kunci unik, format dan konsistensi tanggal, serta duplikasi membership. Tanggal yang tidak valid dicatat sebagai isu kualitas data dan tidak membuat seluruh proses audit berhenti. Isu kualitas data yang bersifat kritis perlu diselesaikan atau dipertimbangkan dampaknya sebelum hasil analisis digunakan sebagai dasar kesimpulan.

Untuk melihat fitur ini pada demo, gunakan generator dengan flag `--quality-issues`. Fixture tersebut sengaja membuat satu EmployeeID duplikat dan satu tanggal AD invalid. Dataset normal tidak diubah.

## Rencana pengembangan

- Analisis Windows Security Event Log (4624/4625/4720/4728) untuk menelusuri aktivitas akun dalam temuan C-01 dan C-04.
- Uji akses pada tingkat aplikasi keuangan (matriks role aplikasi, bukan hanya grup AD).
- Perbandingan dua periode untuk memantau tindak lanjut rekomendasi.

## Lisensi

MIT
