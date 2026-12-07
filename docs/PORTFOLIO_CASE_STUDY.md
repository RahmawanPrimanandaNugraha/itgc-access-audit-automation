# ITGC Access Audit Automation

## Ringkasan

Prototype alat bantu pemeriksaan ITGC untuk menguji pengendalian akses logis secara data-driven. Tool menerima data ekspor Active Directory dan data pegawai SDM, melakukan rekonsiliasi, menjalankan tujuh prosedur pengujian, lalu menghasilkan exception, working paper, dan laporan temuan.

## Tujuan Pemeriksaan

Menilai apakah pengelolaan identitas dan hak akses logis telah mendukung prinsip least privilege, individual accountability, timely access revocation, dan segregation of duties.

## Ruang Lingkup

C-01 account lifecycle, C-02 dormant account, C-03 password policy exception, C-04 privileged access, C-05 segregation of duties, C-06 orphan account, dan C-07 shared/generic account.

## Alur Pemeriksaan

```text
Data SDM + Active Directory
          ↓
   Validasi struktur data
          ↓
 Register bukti SHA-256
          ↓
 Rekonsiliasi EmployeeID
          ↓
 7 prosedur pengujian ITGC
          ↓
      Exception
          ↓
  Penilaian risiko
          ↓
 Kondisi-Kriteria-Sebab-Akibat
          ↓
      Rekomendasi
          ↓
 Working Paper + Report
```

## Bukti dan Integritas

Tool membuat register SHA-256 untuk file bukti. Hash digunakan untuk memantau integritas file yang dianalisis. Hash tidak membuktikan kebenaran isi data.

## Pendekatan Analisis

Pengujian menggunakan rule yang dapat dikonfigurasi. Data sintetis memiliki ground truth yang tidak dibaca oleh tool audit. Unit test membandingkan hasil tool dengan ground truth pada beberapa seed untuk memeriksa false negative dan false positive.

## Penilaian Risiko

Simulasi menggunakan Likelihood × Impact skala 1–3. Mapping skor mengikuti konfigurasi risk matrix. Dengan skala 1–3, skor yang dapat muncul adalah 1, 2, 3, 4, 6, dan 9. Profil risiko per kontrol tersedia di config/audit_config.json. Dalam pemeriksaan nyata, parameter risiko harus ditetapkan sesuai tujuan pemeriksaan dan ketentuan yang berlaku.

## Dampak Kualitas Data terhadap Temuan

Data yang diterima dari entitas belum tentu andal. Dataset demo `data_quality_demo/` sengaja memuat dua isu:

- **EmployeeID duplikat di data SDM.** Akibatnya, satu akun terlihat tidak memiliki pemilik (C-06), padahal pegawainya ada. Tool mencocokkan nama akun dengan data SDM sebagai kunci sekunder dan menandai pengecualian tersebut sebagai *perlu verifikasi*.
- **LastLogonDate tidak valid.** Akibatnya, satu akun terbaca tidak pernah login (C-02), padahal aktif. Pengecualian ini juga ditandai *perlu verifikasi*.

Kedua pengecualian tetap dilaporkan, tetapi tidak langsung disimpulkan sebagai kelemahan pengendalian. Pengecualian itu harus dikonfirmasi lebih dulu kepada entitas. Unit test memastikan hanya pengecualian yang benar-benar terdampak yang diberi tanda.

## Batasan

LastLogonDate digunakan sebagai indikator. Atribut tersebut tidak diperlakukan sebagai bukti presisi aktivitas login. Temuan yang mengindikasikan login setelah termination perlu diuji lanjut menggunakan Security Event Log atau log autentikasi. C-07 menggunakan pola nama/deskripsi sebagai indikator awal, sehingga status shared/generic tetap membutuhkan konfirmasi. Service account dikecualikan dari uji akun pegawai dan perlu diuji tersendiri.

## Output

- laporan_hasil_pengujian.md
- laporan_hasil_pengujian.html
- kertas_kerja_pengecualian.csv (termasuk catatan verifikasi kualitas data)
- docs/AUDIT_PROCEDURE_TEST_MATRIX.md
- docs/PORTFOLIO_CASE_STUDY.md
