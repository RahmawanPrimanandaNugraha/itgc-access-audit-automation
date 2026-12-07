# Laporan Hasil Pengujian Pengendalian Akses Logis (ITGC)

**Entitas:** Dinas Contoh Kabupaten Fiktif (data sintetis)  
**Posisi data:** 30 November 2026  
**Tanggal pengujian:** 07-12-2026 16:35

> Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.

## 1. Ringkasan Hasil

Dari 7 pengendalian yang diuji, **7 pengendalian** memiliki pengecualian dengan total **37 pengecualian**.

| ID | Pengendalian yang diuji | Risiko | Populasi | Pengecualian | Hasil |
|---|---|---|---:|---:|---|
| C-01 | Hak akses pegawai yang telah keluar dicabut tepat waktu. | Tinggi | 145 | 6 | **Perlu perbaikan** |
| C-02 | Akun yang tidak digunakan dalam jangka waktu tertentu ditinjau dan dinonaktifkan. | Sedang | 139 | 9 | **Perlu perbaikan** (1 perlu verifikasi) |
| C-03 | Seluruh akun pengguna mengikuti kebijakan masa berlaku password. | Sedang | 153 | 5 | **Perlu perbaikan** |
| C-04 | Hak akses istimewa (privileged) dibatasi sesuai kebutuhan tugas. | Tinggi | 6 | 3 | **Perlu perbaikan** |
| C-05 | Fungsi yang saling bertentangan tidak dipegang oleh satu orang. | Tinggi | 68 | 6 | **Perlu perbaikan** |
| C-06 | Setiap akun dapat ditelusuri ke pemilik yang sah. | Sedang | 153 | 5 | **Perlu perbaikan** (1 perlu verifikasi) |
| C-07 | Setiap pengguna menggunakan akun individual. | Sedang | 153 | 3 | **Perlu perbaikan** |

> **Perhatian:** terdapat 2 isu kualitas data pada data yang diterima (lihat bagian 6). 2 pengecualian ditandai *perlu verifikasi* karena kemungkinan dipengaruhi isu tersebut.

## 2. Ruang Lingkup dan Metodologi

Pengujian dilakukan secara *data-driven* atas data ekspor yang diterima dari entitas, tanpa akses langsung ke sistem. Prosedur yang dilakukan:

1. Mencatat integritas file bukti menggunakan hash SHA-256 (register bukti di bawah).
2. Merekonsiliasi akun Active Directory dengan data pegawai dari bagian SDM berdasarkan EmployeeID.
3. Menguji keanggotaan grup terhadap daftar grup privileged dan matriks pemisahan tugas.
4. Menyusun pengecualian ke dalam kertas kerja dan merumuskan temuan.

**Register bukti:**

| File | Jumlah baris | Ukuran (byte) | SHA-256 |
|---|---:|---:|---|
| hr_pegawai.csv | 160 | 11201 | `d0ea70e897a337da5f680d96fa4d4f6dc1c6125ff1d1a3b8b0961e783a7cf8b6` |
| ad_users.csv | 170 | 23264 | `be74339fda47827e38862710caf07021141a76044794c6ba56e3687dc6f1f0ae` |
| ad_group_members.csv | 410 | 11415 | `55e41019db209ea17101c3863e720981dfa07ee39c4a5dbc682080ba89ce3179` |

## 3. Matriks Prosedur Pengujian

| ID | Tujuan | Populasi | Prosedur | Hasil yang diharapkan | Bukti utama |
|---|---|---|---|---|---|
| C-01 | Hak akses pegawai yang telah keluar dicabut tepat waktu. | Akun aktif yang terhubung ke data pegawai SDM | Rekonsiliasi EmployeeID, filter status keluar, lalu bandingkan Enabled dan LastLogonDate terhadap tanggal keluar. | Tidak ada akun aktif milik pegawai yang telah keluar. | hr_pegawai.csv; ad_users.csv |
| C-02 | Akun yang tidak digunakan dalam jangka waktu tertentu ditinjau dan dinonaktifkan. | Akun aktif milik pegawai berstatus aktif | Hitung umur sejak LastLogonDate atau WhenCreated bila belum pernah login, lalu bandingkan dengan ambang 90 hari. | Akun aktif digunakan dalam batas waktu yang ditetapkan. | ad_users.csv; hr_pegawai.csv |
| C-03 | Seluruh akun pengguna mengikuti kebijakan masa berlaku password. | Akun pengguna aktif (di luar service account) | Identifikasi PasswordNeverExpires=True pada akun pengguna. | Akun mengikuti kebijakan masa berlaku password atau memiliki pengecualian terdokumentasi. | ad_users.csv |
| C-04 | Hak akses istimewa (privileged) dibatasi sesuai kebutuhan tugas. | Akun aktif anggota grup privileged | Rekonsiliasi anggota grup privileged dengan unit kerja dan daftar unit yang diizinkan. | Privileged access sesuai kebutuhan tugas dan otorisasi. | ad_group_members.csv; ad_users.csv; hr_pegawai.csv |
| C-05 | Fungsi yang saling bertentangan tidak dipegang oleh satu orang. | Akun aktif yang memiliki akses aplikasi keuangan/pengadaan | Bandingkan membership pengguna terhadap conflict matrix SoD. | Tidak ada kombinasi fungsi yang saling bertentangan tanpa kontrol kompensasi. | ad_group_members.csv; config/audit_config.json |
| C-06 | Setiap akun dapat ditelusuri ke pemilik yang sah. | Akun pengguna aktif (di luar service account) | Rekonsiliasi EmployeeID AD dengan master pegawai SDM dan identifikasi akun tanpa owner yang dapat ditelusuri. | Setiap akun memiliki pemilik yang sah dan dapat ditelusuri. | ad_users.csv; hr_pegawai.csv |
| C-07 | Setiap pengguna menggunakan akun individual. | Akun pengguna aktif (di luar service account) | Gunakan pola nama/deskripsi sebagai indikator awal akun bersama/generik untuk ditindaklanjuti. | Setiap pengguna memakai akun individual atau ada justifikasi dan accountability untuk pengecualian. | ad_users.csv; ad_group_members.csv |

## 4. Dasar Penilaian Risiko

Penilaian risiko pada simulasi ini menggunakan Likelihood × Impact dengan skala 1–3. Mapping skor mengikuti konfigurasi. Skala ini merupakan metodologi simulasi portfolio, bukan pengganti penetapan risiko dalam pemeriksaan nyata.

| ID | Likelihood | Impact | Skor | Risiko | Dasar penilaian |
|---|---:|---:|---:|---|---|
| C-01 | 3 | 3 | 9 | Tinggi | Akun pegawai yang sudah keluar tetap aktif dapat membuka akses yang tidak lagi memiliki dasar kebutuhan tugas. |
| C-02 | 2 | 2 | 4 | Sedang | Akun yang lama tidak digunakan dapat luput dari pemantauan dan tetap tersedia untuk disalahgunakan. |
| C-03 | 2 | 2 | 4 | Sedang | Password yang tidak kedaluwarsa memperpanjang masa berlaku kredensial jika kredensial diketahui pihak lain. |
| C-04 | 3 | 3 | 9 | Tinggi | Privileged access memiliki kemampuan perubahan konfigurasi dan administrasi domain yang luas. |
| C-05 | 2 | 3 | 6 | Tinggi | Konflik akses dapat memungkinkan satu pengguna menjalankan fungsi yang seharusnya saling mengawasi. |
| C-06 | 2 | 2 | 4 | Sedang | Akun tanpa pemilik yang dapat ditelusuri meningkatkan risiko akses tanpa akuntabilitas. |
| C-07 | 2 | 2 | 4 | Sedang | Akun bersama melemahkan individual accountability dan jejak audit. |

## 5. Temuan

### 5.1 [C-01] Akun pegawai yang telah keluar masih aktif

**Tingkat risiko:** Tinggi

**Kondisi**

Hasil pengujian atas 145 akun aktif yang terhubung ke data pegawai SDM per 30 November 2026 menunjukkan 6 akun (4,1%) tidak sesuai dengan pengendalian yang diharapkan: hak akses pegawai yang telah keluar dicabut tepat waktu. Dari jumlah tersebut, 2 akun memiliki LastLogonDate yang tercatat setelah tanggal pegawai keluar (ayu.permata, sari.nugroho2). Kondisi ini merupakan indikasi yang perlu ditelusuri lebih lanjut dengan log autentikasi.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pembatasan akses atas sumber daya dan pencatatannya.
- COBIT 2019 DSS05.04 - Manage identity and logical access.
- ISO/IEC 27001:2022 Annex A 5.18 - Access rights (peninjauan, perubahan, dan pencabutan hak akses).

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Belum ada prosedur atau alur otomatis yang menghubungkan proses keluar pegawai di bagian SDM dengan penonaktifan akun oleh Unit TI.
- Unit TI tidak menerima pemberitahuan tepat waktu atas pegawai yang keluar.

**Akibat**

Akun berpotensi disalahgunakan oleh mantan pegawai atau pihak lain untuk mengakses data dan aplikasi entitas, termasuk aplikasi pengelolaan keuangan, tanpa dapat dimintai pertanggungjawaban.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Menonaktifkan seluruh akun dalam daftar pengecualian dan menelusuri aktivitas akun setelah tanggal keluar pegawai.
2. Menyusun prosedur offboarding yang mewajibkan SDM memberitahu Unit TI paling lambat pada hari terakhir pegawai.
3. Melakukan rekonsiliasi berkala (minimal bulanan) antara data pegawai SDM dan akun Active Directory.

**Traceability pengujian**

- Bukti utama: hr_pegawai.csv; ad_users.csv
- Prosedur: Rekonsiliasi EmployeeID, filter status keluar, lalu bandingkan Enabled dan LastLogonDate terhadap tanggal keluar.
- Hasil yang diharapkan: Tidak ada akun aktif milik pegawai yang telah keluar.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `nanda.setiawan2` | Nanda Setiawan | Perencanaan | Keluar 04-07-2026; LastLogonDate tercatat 02-07-2026 |
| 2 | `eka.lestari` | Eka Lestari | Pengadaan | Keluar 01-10-2026; LastLogonDate tercatat 29-09-2026 |
| 3 | `putri.kurniawan2` | Putri Kurniawan | Umum | Keluar 18-08-2026; LastLogonDate tercatat 16-08-2026 |
| 4 | `ayu.permata` | Ayu Permata | Umum | **Keluar 03-07-2026; LastLogonDate tercatat 23-11-2026 - INDIKASI LastLogonDate 143 HARI SETELAH TANGGAL KELUAR** |
| 5 | `sari.nugroho2` | Sari Nugroho | Teknologi Informasi | **Keluar 11-09-2026; LastLogonDate tercatat 28-11-2026 - INDIKASI LastLogonDate 78 HARI SETELAH TANGGAL KELUAR** |
| 6 | `joko.lestari2` | Joko Lestari | Keuangan | Keluar 26-08-2026; LastLogonDate tercatat 24-08-2026 |

### 5.2 [C-04] Hak akses administrator diberikan kepada pegawai di luar Unit TI

**Tingkat risiko:** Tinggi

**Kondisi**

Hasil pengujian atas 6 akun aktif anggota grup privileged per 30 November 2026 menunjukkan 3 akun (50,0%) tidak sesuai dengan pengendalian yang diharapkan: hak akses istimewa (privileged) dibatasi sesuai kebutuhan tugas.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): pembatasan akses atas sumber daya.
- ISO/IEC 27001:2022 Annex A 8.2 - Privileged access rights.
- COBIT 2019 DSS05.04 dan DSS06.03 - Manage roles, responsibilities, access privileges and levels of authority.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Pemberian hak administrator bersifat sementara (misalnya untuk instalasi aplikasi) namun tidak dicabut kembali.
- Belum ada peninjauan berkala atas anggota grup privileged.

**Akibat**

Pegawai di luar fungsi TI dapat mengubah konfigurasi domain, membuat akun, dan menghapus jejak audit, sehingga integritas sistem dan data tidak dapat dijamin.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mencabut keanggotaan grup privileged dari akun dalam daftar pengecualian.
2. Menerapkan prinsip least privilege dan peninjauan anggota grup privileged setiap triwulan dengan persetujuan Kepala Unit TI.

**Traceability pengujian**

- Bukti utama: ad_group_members.csv; ad_users.csv; hr_pegawai.csv
- Prosedur: Rekonsiliasi anggota grup privileged dengan unit kerja dan daftar unit yang diizinkan.
- Hasil yang diharapkan: Privileged access sesuai kebutuhan tugas dan otorisasi.
- Exception yang dihasilkan: 3

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `rina.setiawan` | Rina Setiawan | Keuangan | Anggota Domain Admins |
| 2 | `teguh.puspita` | Teguh Puspita | Perencanaan | Anggota Enterprise Admins |
| 3 | `gilang.saputra` | Gilang Saputra | Keuangan | Anggota Domain Admins |

### 5.3 [C-05] Konflik pemisahan tugas (segregation of duties) pada aplikasi keuangan

**Tingkat risiko:** Tinggi

**Kondisi**

Hasil pengujian atas 68 akun aktif yang memiliki akses aplikasi keuangan/pengadaan per 30 November 2026 menunjukkan 6 akun (8,8%) tidak sesuai dengan pengendalian yang diharapkan: fungsi yang saling bertentangan tidak dipegang oleh satu orang.

**Kriteria**

- PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP): kegiatan pengendalian berupa pemisahan fungsi.
- ISO/IEC 27001:2022 Annex A 5.3 - Segregation of duties.
- COBIT 2019 DSS06.03 - Manage roles, responsibilities, access privileges and levels of authority.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Penambahan hak akses dilakukan berdasarkan permintaan tanpa pengecekan terhadap matriks pemisahan tugas.
- Keterbatasan jumlah pegawai sehingga satu orang merangkap fungsi tanpa kontrol kompensasi.

**Akibat**

Satu orang dapat membuat dan menyetujui transaksi sendiri, sehingga kesalahan maupun kecurangan dalam pembayaran tidak terdeteksi oleh pengendalian intern.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mencabut salah satu hak akses yang bertentangan dari akun dalam daftar pengecualian.
2. Menyusun matriks pemisahan tugas dan mewajibkan pengecekannya pada setiap permintaan hak akses.
3. Apabila rangkap fungsi tidak dapat dihindari, menetapkan kontrol kompensasi berupa reviu atasan atas seluruh transaksi yang bersangkutan.

**Traceability pengujian**

- Bukti utama: ad_group_members.csv; config/audit_config.json
- Prosedur: Bandingkan membership pengguna terhadap conflict matrix SoD.
- Hasil yang diharapkan: Tidak ada kombinasi fungsi yang saling bertentangan tanpa kontrol kompensasi.
- Exception yang dihasilkan: 6

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `nur.lestari` | Nur Lestari | Pengadaan | PROC-Vendor-Master + FIN-Pembayaran-Input (Mengelola data master vendor sekaligus menginput pembayaran ke vendor) |
| 2 | `gilang.lestari` | Gilang Lestari | Keuangan | FIN-Pembayaran-Input + FIN-Pembayaran-Approve (Menginput sekaligus menyetujui pembayaran) |
| 3 | `intan.setiawan` | Intan Setiawan | Keuangan | FIN-Pembayaran-Input + FIN-Pembayaran-Approve (Menginput sekaligus menyetujui pembayaran) |
| 4 | `gilang.firmansyah` | Gilang Firmansyah | Keuangan | FIN-Pembayaran-Input + FIN-Pembayaran-Approve (Menginput sekaligus menyetujui pembayaran) |
| 5 | `fitri.santoso` | Fitri Santoso | Pengadaan | PROC-Vendor-Master + FIN-Pembayaran-Input (Mengelola data master vendor sekaligus menginput pembayaran ke vendor) |
| 6 | `wahyu.utami` | Wahyu Utami | Keuangan | FIN-Pembayaran-Input + FIN-Pembayaran-Approve (Menginput sekaligus menyetujui pembayaran) |

### 5.4 [C-02] Akun tidak aktif digunakan (dormant)

**Tingkat risiko:** Sedang

**Kondisi**

Hasil pengujian atas 139 akun aktif milik pegawai berstatus aktif per 30 November 2026 menunjukkan 9 akun (6,5%) tidak sesuai dengan pengendalian yang diharapkan: akun yang tidak digunakan dalam jangka waktu tertentu ditinjau dan dinonaktifkan. Sebanyak 1 pengecualian (adi.saputra) kemungkinan dipengaruhi isu kualitas data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan sebagai kelemahan pengendalian.

**Kriteria**

- COBIT 2019 DSS05.04 - Manage identity and logical access.
- ISO/IEC 27001:2022 Annex A 5.18 - Access rights.
- Praktik umum kebijakan akun: akun yang tidak digunakan lebih dari 90 hari dinonaktifkan.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Belum ada peninjauan berkala atas akun yang tidak digunakan.
- Belum ada kebijakan tertulis mengenai batas waktu akun tidak aktif.

**Akibat**

Akun dormant jarang dipantau pemiliknya sehingga penyalahgunaan atau pengambilalihan akun lebih lama terdeteksi.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mengonfirmasi kebutuhan akun dalam daftar pengecualian kepada atasan pegawai, lalu menonaktifkan akun yang tidak diperlukan.
2. Menetapkan kebijakan batas waktu akun tidak aktif dan menjalankan peninjauan otomatis setiap bulan.

**Traceability pengujian**

- Bukti utama: ad_users.csv; hr_pegawai.csv
- Prosedur: Hitung umur sejak LastLogonDate atau WhenCreated bila belum pernah login, lalu bandingkan dengan ambang 90 hari.
- Hasil yang diharapkan: Akun aktif digunakan dalam batas waktu yang ditetapkan.
- Exception yang dihasilkan: 9

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `joko.lestari` | Joko Lestari | Perencanaan | Tidak pernah login sejak dibuat 03-07-2026 (150 hari) |
| 2 | `joko.hidayat` | Joko Hidayat | Pengadaan | Login terakhir 10-11-2025 (385 hari, batas 90 hari) |
| 3 | `eka.wijaya` | Eka Wijaya | Pengadaan | Login terakhir 22-11-2025 (373 hari, batas 90 hari) |
| 4 | `yoga.kurniawan` | Yoga Kurniawan | Umum | Login terakhir 20-06-2026 (163 hari, batas 90 hari) |
| 5 | `adi.saputra` | Adi Saputra | Perencanaan | LastLogonDate tidak valid di data sumber; penggunaan akun sejak dibuat 08-11-2023 (1118 hari) tidak dapat dipastikan<br>⚠ *Perlu verifikasi: data akun ini memiliki isu kualitas data (Format tanggal); hasil uji dapat terpengaruh* |
| 6 | `intan.anggraini` | Intan Anggraini | Pengadaan | Login terakhir 05-01-2026 (329 hari, batas 90 hari) |
| 7 | `rina.hidayat` | Rina Hidayat | SDM | Login terakhir 09-03-2026 (266 hari, batas 90 hari) |
| 8 | `adi.santoso` | Adi Santoso | Pengadaan | Login terakhir 20-08-2026 (102 hari, batas 90 hari) |
| 9 | `bayu.saputra` | Bayu Saputra | Pengadaan | Login terakhir 21-05-2026 (193 hari, batas 90 hari) |

### 5.5 [C-03] Password akun pengguna tidak pernah kedaluwarsa

**Tingkat risiko:** Sedang

**Kondisi**

Hasil pengujian atas 153 akun pengguna aktif (di luar service account) per 30 November 2026 menunjukkan 5 akun (3,3%) tidak sesuai dengan pengendalian yang diharapkan: seluruh akun pengguna mengikuti kebijakan masa berlaku password.

**Kriteria**

- ISO/IEC 27001:2022 Annex A 5.17 - Authentication information.
- COBIT 2019 DSS05.04 - Manage identity and logical access.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Opsi PasswordNeverExpires diaktifkan secara manual atas permintaan pengguna tanpa persetujuan dan dokumentasi.

**Akibat**

Password yang bocor dapat terus digunakan tanpa batas waktu sehingga meningkatkan risiko akses tidak sah.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Menonaktifkan opsi PasswordNeverExpires pada akun dalam daftar pengecualian.
2. Mewajibkan persetujuan tertulis dan pencatatan untuk setiap pengecualian kebijakan password.

**Traceability pengujian**

- Bukti utama: ad_users.csv
- Prosedur: Identifikasi PasswordNeverExpires=True pada akun pengguna.
- Hasil yang diharapkan: Akun mengikuti kebijakan masa berlaku password atau memiliki pengecualian terdokumentasi.
- Exception yang dihasilkan: 5

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `nanda.saputra` | Nanda Saputra | Teknologi Informasi | PasswordNeverExpires = True |
| 2 | `gilang.setiawan` | Gilang Setiawan | Umum | PasswordNeverExpires = True |
| 3 | `ayu.kurniawan` | Ayu Kurniawan | Pengadaan | PasswordNeverExpires = True |
| 4 | `sari.permata` | Sari Permata | Pengadaan | PasswordNeverExpires = True |
| 5 | `gilang.utami` | Gilang Utami | SDM | PasswordNeverExpires = True |

### 5.6 [C-06] Akun tidak dapat ditelusuri ke pemilik yang sah (orphan account)

**Tingkat risiko:** Sedang

**Kondisi**

Hasil pengujian atas 153 akun pengguna aktif (di luar service account) per 30 November 2026 menunjukkan 5 akun (3,3%) tidak sesuai dengan pengendalian yang diharapkan: setiap akun dapat ditelusuri ke pemilik yang sah. Sebanyak 1 pengecualian (citra.hidayat) kemungkinan dipengaruhi isu kualitas data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan sebagai kelemahan pengendalian.

**Kriteria**

- ISO/IEC 27001:2022 Annex A 5.16 - Identity management.
- COBIT 2019 DSS05.04 - Manage identity and logical access.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Akun untuk pihak ketiga, pegawai magang, atau pengujian dibuat tanpa pencatatan pemilik dan tanggal berakhir.

**Akibat**

Aktivitas akun tidak dapat dimintai pertanggungjawaban kepada individu tertentu, dan akun berisiko tetap aktif setelah kebutuhannya berakhir.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mengidentifikasi pemilik akun dalam daftar pengecualian; menonaktifkan akun yang tidak memiliki pemilik sah.
2. Mewajibkan pengisian pemilik, tujuan, dan tanggal berakhir untuk akun non-pegawai.

**Traceability pengujian**

- Bukti utama: ad_users.csv; hr_pegawai.csv
- Prosedur: Rekonsiliasi EmployeeID AD dengan master pegawai SDM dan identifikasi akun tanpa owner yang dapat ditelusuri.
- Hasil yang diharapkan: Setiap akun memiliki pemilik yang sah dan dapat ditelusuri.
- Exception yang dihasilkan: 5

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `vendor.konsultan` | Konsultan Aplikasi | Teknologi Informasi | EmployeeID kosong |
| 2 | `citra.hidayat` | Citra Hidayat | SDM | EmployeeID EMP10038 tidak ditemukan di data SDM<br>⚠ *Perlu verifikasi: nama cocok dengan pegawai EMP10125 di data SDM; kemungkinan EmployeeID tidak sinkron antara AD dan SDM (EmployeeID EMP10125 terduplikasi di data SDM)* |
| 3 | `rudi.hartono` | Rudi Hartono | Keuangan | EmployeeID EMP19931 tidak ditemukan di data SDM |
| 4 | `test.user` | Test User | Teknologi Informasi | EmployeeID kosong |
| 5 | `magang.dewi` | Dewi (Magang 2025) | Umum | EmployeeID kosong |

### 5.7 [C-07] Akun terindikasi bersama/generik (shared/generic account)

**Tingkat risiko:** Sedang

**Kondisi**

Hasil pengujian atas 153 akun pengguna aktif (di luar service account) per 30 November 2026 menunjukkan 3 akun (2,0%) tidak sesuai dengan pengendalian yang diharapkan: setiap pengguna menggunakan akun individual.

**Kriteria**

- ISO/IEC 27001:2022 Annex A 5.16 - Identity management.
- COBIT 2019 DSS05.04 - Manage identity and logical access.

**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*

- Kebiasaan operasional berbagi satu akun per bagian untuk kemudahan.

**Akibat**

Transaksi dan perubahan data yang dilakukan melalui akun bersama tidak dapat ditelusuri ke pelaku sebenarnya, sehingga melemahkan jejak audit.

**Rekomendasi**

Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:

1. Mengganti akun bersama dengan akun individual bagi setiap pegawai yang membutuhkan akses.
2. Apabila akun bersama tetap dibutuhkan, menetapkan penanggung jawab dan mencatat setiap penggunaannya.

**Traceability pengujian**

- Bukti utama: ad_users.csv; ad_group_members.csv
- Prosedur: Gunakan pola nama/deskripsi sebagai indikator awal akun bersama/generik untuk ditindaklanjuti.
- Hasil yang diharapkan: Setiap pengguna memakai akun individual atau ada justifikasi dan accountability untuk pengecualian.
- Exception yang dihasilkan: 3

**Rincian pengecualian**

| No | Akun | Nama | Unit | Keterangan |
|---:|---|---|---|---|
| 1 | `keuangan01` | keuangan01 | Keuangan | Terindikasi akun bersama/generik berdasarkan pola nama/deskripsi; akses: DEPT-Keuangan, FIN-Pembayaran-Input |
| 2 | `admin.pengadaan` | admin.pengadaan | Pengadaan | Terindikasi akun bersama/generik berdasarkan pola nama/deskripsi; akses: DEPT-Pengadaan |
| 3 | `staf.umum` | staf.umum | Umum | Terindikasi akun bersama/generik berdasarkan pola nama/deskripsi; akses: DEPT-Umum |

## 6. Kualitas Data dan Integritas Bukti

Pemeriksaan integritas file dilakukan dengan SHA-256. Validasi struktur mencakup kolom wajib, kunci unik, format dan konsistensi tanggal, serta duplikasi membership.

**Isu kualitas data yang terdeteksi:**

| Severity | Dataset | Rule | Detail |
|---|---|---|---|
| Kritis | ad_users.csv | Format tanggal | adi.saputra (baris 101 pada file): LastLogonDate bernilai '2026-99-99 25:61:61' tidak valid dan diperlakukan sebagai kosong |
| Kritis | hr_pegawai.csv | Unique key | Nilai duplikat: EMP10125 |

Isu kualitas data yang bersifat kritis perlu diselesaikan atau dipertimbangkan dampaknya sebelum hasil analisis digunakan sebagai dasar kesimpulan.

## 7. Pengendalian Tanpa Pengecualian

Seluruh pengendalian yang diuji memiliki pengecualian.

## 8. Batasan Pengujian

- Pengujian bergantung pada kelengkapan dan keakuratan data yang diserahkan entitas.
- Unsur *sebab* merupakan dugaan dan harus dikonfirmasi melalui permintaan keterangan.
- Service account (prefiks svc_) dikecualikan dari uji akun pegawai dan perlu diuji tersendiri.
- Pengujian tidak mencakup log aktivitas aplikasi; akun yang terindikasi digunakan setelah pegawai keluar perlu ditindaklanjuti dengan analisis log autentikasi.
