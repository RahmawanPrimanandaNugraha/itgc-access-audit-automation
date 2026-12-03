"""Katalog pengendalian yang diuji."""

from __future__ import annotations

from dataclasses import dataclass

SPIP = "PP Nomor 60 Tahun 2008 tentang Sistem Pengendalian Intern Pemerintah (SPIP)"


@dataclass(frozen=True)
class ControlSpec:
    check_id: str
    title: str
    objective: str
    population: str
    procedure: str
    expected: str
    evidence: str
    criteria: tuple[str, ...]
    cause: tuple[str, ...]
    effect: str
    recommendation: tuple[str, ...]


CATALOG: dict[str, ControlSpec] = {
    "C-01": ControlSpec(
        check_id="C-01",
        title="Akun pegawai yang telah keluar masih aktif",
        objective="Hak akses pegawai yang telah keluar dicabut tepat waktu.",
        population="Akun aktif yang terhubung ke data pegawai SDM",
        procedure="Rekonsiliasi EmployeeID, filter status keluar, lalu bandingkan Enabled dan LastLogonDate terhadap tanggal keluar.",
        expected="Tidak ada akun aktif milik pegawai yang telah keluar.",
        evidence="hr_pegawai.csv; ad_users.csv",
        criteria=(
            f"{SPIP}: kegiatan pengendalian berupa pembatasan akses atas sumber daya dan pencatatannya.",
            "COBIT 2019 DSS05.04 - Manage identity and logical access.",
            "ISO/IEC 27001:2022 Annex A 5.18 - Access rights (peninjauan, perubahan, dan pencabutan hak akses).",
        ),
        cause=(
            "Belum ada prosedur atau alur otomatis yang menghubungkan proses keluar pegawai di bagian SDM dengan penonaktifan akun oleh Unit TI.",
            "Unit TI tidak menerima pemberitahuan tepat waktu atas pegawai yang keluar.",
        ),
        effect=(
            "Akun berpotensi disalahgunakan oleh mantan pegawai atau pihak lain untuk mengakses data dan aplikasi entitas, "
            "termasuk aplikasi pengelolaan keuangan, tanpa dapat dimintai pertanggungjawaban."
        ),
        recommendation=(
            "Menonaktifkan seluruh akun dalam daftar pengecualian dan menelusuri aktivitas akun setelah tanggal keluar pegawai.",
            "Menyusun prosedur offboarding yang mewajibkan SDM memberitahu Unit TI paling lambat pada hari terakhir pegawai.",
            "Melakukan rekonsiliasi berkala (minimal bulanan) antara data pegawai SDM dan akun Active Directory.",
        ),
    ),
    "C-02": ControlSpec(
        check_id="C-02",
        title="Akun tidak aktif digunakan (dormant)",
        objective="Akun yang tidak digunakan dalam jangka waktu tertentu ditinjau dan dinonaktifkan.",
        population="Akun aktif milik pegawai berstatus aktif",
        procedure="Hitung umur sejak LastLogonDate atau WhenCreated bila belum pernah login, lalu bandingkan dengan ambang {dormant_days} hari.",
        expected="Akun aktif digunakan dalam batas waktu yang ditetapkan.",
        evidence="ad_users.csv; hr_pegawai.csv",
        criteria=(
            "COBIT 2019 DSS05.04 - Manage identity and logical access.",
            "ISO/IEC 27001:2022 Annex A 5.18 - Access rights.",
            "Praktik umum kebijakan akun: akun yang tidak digunakan lebih dari {dormant_days} hari dinonaktifkan.",
        ),
        cause=(
            "Belum ada peninjauan berkala atas akun yang tidak digunakan.",
            "Belum ada kebijakan tertulis mengenai batas waktu akun tidak aktif.",
        ),
        effect=(
            "Akun dormant jarang dipantau pemiliknya sehingga penyalahgunaan atau pengambilalihan akun lebih lama terdeteksi."
        ),
        recommendation=(
            "Mengonfirmasi kebutuhan akun dalam daftar pengecualian kepada atasan pegawai, lalu menonaktifkan akun yang tidak diperlukan.",
            "Menetapkan kebijakan batas waktu akun tidak aktif dan menjalankan peninjauan otomatis setiap bulan.",
        ),
    ),
    "C-03": ControlSpec(
        check_id="C-03",
        title="Password akun pengguna tidak pernah kedaluwarsa",
        objective="Seluruh akun pengguna mengikuti kebijakan masa berlaku password.",
        population="Akun pengguna aktif (di luar service account)",
        procedure="Identifikasi PasswordNeverExpires=True pada akun pengguna.",
        expected="Akun mengikuti kebijakan masa berlaku password atau memiliki pengecualian terdokumentasi.",
        evidence="ad_users.csv",
        criteria=(
            "ISO/IEC 27001:2022 Annex A 5.17 - Authentication information.",
            "COBIT 2019 DSS05.04 - Manage identity and logical access.",
        ),
        cause=(
            "Opsi PasswordNeverExpires diaktifkan secara manual atas permintaan pengguna tanpa persetujuan dan dokumentasi.",
        ),
        effect="Password yang bocor dapat terus digunakan tanpa batas waktu sehingga meningkatkan risiko akses tidak sah.",
        recommendation=(
            "Menonaktifkan opsi PasswordNeverExpires pada akun dalam daftar pengecualian.",
            "Mewajibkan persetujuan tertulis dan pencatatan untuk setiap pengecualian kebijakan password.",
        ),
    ),
    "C-04": ControlSpec(
        check_id="C-04",
        title="Hak akses administrator diberikan kepada pegawai di luar Unit TI",
        objective="Hak akses istimewa (privileged) dibatasi sesuai kebutuhan tugas.",
        population="Akun aktif anggota grup privileged",
        procedure="Rekonsiliasi anggota grup privileged dengan unit kerja dan daftar unit yang diizinkan.",
        expected="Privileged access sesuai kebutuhan tugas dan otorisasi.",
        evidence="ad_group_members.csv; ad_users.csv; hr_pegawai.csv",
        criteria=(
            f"{SPIP}: pembatasan akses atas sumber daya.",
            "ISO/IEC 27001:2022 Annex A 8.2 - Privileged access rights.",
            "COBIT 2019 DSS05.04 dan DSS06.03 - Manage roles, responsibilities, access privileges and levels of authority.",
        ),
        cause=(
            "Pemberian hak administrator bersifat sementara (misalnya untuk instalasi aplikasi) namun tidak dicabut kembali.",
            "Belum ada peninjauan berkala atas anggota grup privileged.",
        ),
        effect=(
            "Pegawai di luar fungsi TI dapat mengubah konfigurasi domain, membuat akun, dan menghapus jejak audit, "
            "sehingga integritas sistem dan data tidak dapat dijamin."
        ),
        recommendation=(
            "Mencabut keanggotaan grup privileged dari akun dalam daftar pengecualian.",
            "Menerapkan prinsip least privilege dan peninjauan anggota grup privileged setiap triwulan dengan persetujuan Kepala Unit TI.",
        ),
    ),
    "C-05": ControlSpec(
        check_id="C-05",
        title="Konflik pemisahan tugas (segregation of duties) pada aplikasi keuangan",
        objective="Fungsi yang saling bertentangan tidak dipegang oleh satu orang.",
        population="Akun aktif yang memiliki akses aplikasi keuangan/pengadaan",
        procedure="Bandingkan membership pengguna terhadap conflict matrix SoD.",
        expected="Tidak ada kombinasi fungsi yang saling bertentangan tanpa kontrol kompensasi.",
        evidence="ad_group_members.csv; config/audit_config.json",
        criteria=(
            f"{SPIP}: kegiatan pengendalian berupa pemisahan fungsi.",
            "ISO/IEC 27001:2022 Annex A 5.3 - Segregation of duties.",
            "COBIT 2019 DSS06.03 - Manage roles, responsibilities, access privileges and levels of authority.",
        ),
        cause=(
            "Penambahan hak akses dilakukan berdasarkan permintaan tanpa pengecekan terhadap matriks pemisahan tugas.",
            "Keterbatasan jumlah pegawai sehingga satu orang merangkap fungsi tanpa kontrol kompensasi.",
        ),
        effect=(
            "Satu orang dapat membuat dan menyetujui transaksi sendiri, sehingga kesalahan maupun kecurangan dalam pembayaran tidak terdeteksi oleh pengendalian intern."
        ),
        recommendation=(
            "Mencabut salah satu hak akses yang bertentangan dari akun dalam daftar pengecualian.",
            "Menyusun matriks pemisahan tugas dan mewajibkan pengecekannya pada setiap permintaan hak akses.",
            "Apabila rangkap fungsi tidak dapat dihindari, menetapkan kontrol kompensasi berupa reviu atasan atas seluruh transaksi yang bersangkutan.",
        ),
    ),
    "C-06": ControlSpec(
        check_id="C-06",
        title="Akun tidak dapat ditelusuri ke pemilik yang sah (orphan account)",
        objective="Setiap akun dapat ditelusuri ke pemilik yang sah.",
        population="Akun pengguna aktif (di luar service account)",
        procedure="Rekonsiliasi EmployeeID AD dengan master pegawai SDM dan identifikasi akun tanpa owner yang dapat ditelusuri.",
        expected="Setiap akun memiliki pemilik yang sah dan dapat ditelusuri.",
        evidence="ad_users.csv; hr_pegawai.csv",
        criteria=(
            "ISO/IEC 27001:2022 Annex A 5.16 - Identity management.",
            "COBIT 2019 DSS05.04 - Manage identity and logical access.",
        ),
        cause=(
            "Akun untuk pihak ketiga, pegawai magang, atau pengujian dibuat tanpa pencatatan pemilik dan tanggal berakhir.",
        ),
        effect=(
            "Aktivitas akun tidak dapat dimintai pertanggungjawaban kepada individu tertentu, dan akun berisiko tetap aktif setelah kebutuhannya berakhir."
        ),
        recommendation=(
            "Mengidentifikasi pemilik akun dalam daftar pengecualian; menonaktifkan akun yang tidak memiliki pemilik sah.",
            "Mewajibkan pengisian pemilik, tujuan, dan tanggal berakhir untuk akun non-pegawai.",
        ),
    ),
    "C-07": ControlSpec(
        check_id="C-07",
        title="Akun terindikasi bersama/generik (shared/generic account)",
        objective="Setiap pengguna menggunakan akun individual.",
        population="Akun pengguna aktif (di luar service account)",
        procedure="Gunakan pola nama/deskripsi sebagai indikator awal akun bersama/generik untuk ditindaklanjuti.",
        expected="Setiap pengguna memakai akun individual atau ada justifikasi dan accountability untuk pengecualian.",
        evidence="ad_users.csv; ad_group_members.csv",
        criteria=(
            "ISO/IEC 27001:2022 Annex A 5.16 - Identity management.",
            "COBIT 2019 DSS05.04 - Manage identity and logical access.",
        ),
        cause=(
            "Kebiasaan operasional berbagi satu akun per bagian untuk kemudahan.",
        ),
        effect=(
            "Transaksi dan perubahan data yang dilakukan melalui akun bersama tidak dapat ditelusuri ke pelaku sebenarnya, sehingga melemahkan jejak audit."
        ),
        recommendation=(
            "Mengganti akun bersama dengan akun individual bagi setiap pegawai yang membutuhkan akses.",
            "Apabila akun bersama tetap dibutuhkan, menetapkan penanggung jawab dan mencatat setiap penggunaannya.",
        ),
    ),
}
