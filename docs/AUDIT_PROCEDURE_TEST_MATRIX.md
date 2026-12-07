# Audit Procedure & Test Matrix

## Tujuan

Dokumen ini menjelaskan hubungan antara tujuan pengujian, populasi, prosedur, expected result, bukti, dan output exception. Dokumen ini digunakan sebagai jembatan antara source code dan cara kerja pemeriksaan.

| ID | Tujuan | Populasi | Prosedur | Expected Result | Bukti |
|---|---|---|---|---|---|
| C-01 | Memastikan akun pegawai yang telah keluar dicabut tepat waktu | Akun aktif yang terhubung ke SDM | Rekonsiliasi EmployeeID, filter status keluar, bandingkan Enabled dan LastLogonDate dengan tanggal keluar | Tidak ada akun aktif milik pegawai yang telah keluar | hr_pegawai.csv, ad_users.csv |
| C-02 | Mengidentifikasi akun dormant | Akun aktif pegawai berstatus aktif | Hitung umur LastLogonDate atau WhenCreated bila belum pernah login | Tidak ada akun melewati ambang `dormant_days` (default 90 hari, diatur di config) tanpa review | ad_users.csv, hr_pegawai.csv |
| C-03 | Menguji kepatuhan kebijakan password | Akun pengguna aktif di luar service account | Identifikasi PasswordNeverExpires=True | Akun mengikuti kebijakan masa berlaku password atau memiliki pengecualian terdokumentasi | ad_users.csv |
| C-04 | Menguji privileged access | Anggota grup privileged | Rekonsiliasi group membership dengan unit kerja dan daftar unit yang diizinkan | Privileged access sesuai kebutuhan tugas dan otorisasi | ad_group_members.csv, ad_users.csv, hr_pegawai.csv |
| C-05 | Menguji segregation of duties | Akun yang memiliki akses aplikasi terkait | Bandingkan membership terhadap conflict matrix | Tidak ada kombinasi fungsi yang saling bertentangan tanpa kontrol kompensasi | ad_group_members.csv, config/audit_config.json |
| C-06 | Menguji keterlacakan identitas | Akun pengguna aktif | Rekonsiliasi EmployeeID dengan master SDM | Setiap akun memiliki pemilik sah | ad_users.csv, hr_pegawai.csv |
| C-07 | Mengidentifikasi akun bersama/generik | Akun pengguna aktif | Gunakan pola nama/deskripsi sebagai indikator awal | Setiap pengguna memakai akun individual atau ada justifikasi dan accountability untuk pengecualian | ad_users.csv, ad_group_members.csv |

## Traceability

Setiap exception harus dapat ditelusuri dengan urutan:

Evidence → Procedure → Test Result → Exception → Finding → Recommendation

Untuk C-07, pola nama/deskripsi hanya merupakan indikator awal. Status shared/generic perlu dikonfirmasi melalui owner, tujuan akun, dan bukti penggunaan.

Untuk C-01, LastLogonDate diperlakukan sebagai indikator dari atribut AD, bukan bukti final aktivitas login. Kasus yang menunjukkan tanggal setelah termination perlu ditindaklanjuti dengan Security Event Log atau log autentikasi yang relevan.
