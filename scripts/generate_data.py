"""
Generator data sintetis untuk simulasi audit pengendalian akses logis.

Menghasilkan tiga file yang meniru data yang biasa diminta auditor dari entitas:
  - hr_pegawai.csv          : daftar pegawai dari bagian SDM (sumber kebenaran status pegawai)
  - ad_users.csv            : ekspor akun Active Directory (meniru output Get-ADUser)
  - ad_group_members.csv    : ekspor keanggotaan grup AD (meniru output Get-ADGroupMember)

Selain itu dibuat file `_ground_truth.json` berisi daftar anomali yang sengaja
disisipkan. File ini TIDAK dipakai oleh tool audit; hanya dipakai oleh unit test
untuk membuktikan bahwa setiap anomali terdeteksi dan tidak ada false positive.

Semua nama, ID, dan kejadian bersifat fiktif.

Contoh:
    python scripts/generate_data.py --as-of 2026-11-30 --out data
"""

from __future__ import annotations

import argparse
import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

FIRST_NAMES = [
    "Adi",
    "Ayu",
    "Bagus",
    "Bayu",
    "Citra",
    "Dewi",
    "Dimas",
    "Eka",
    "Fajar",
    "Fitri",
    "Gilang",
    "Hana",
    "Indra",
    "Intan",
    "Joko",
    "Kartika",
    "Lestari",
    "Maya",
    "Nanda",
    "Nur",
    "Putri",
    "Rizki",
    "Rina",
    "Sari",
    "Teguh",
    "Tika",
    "Wahyu",
    "Wulan",
    "Yoga",
    "Yuni",
]
LAST_NAMES = [
    "Pratama",
    "Saputra",
    "Wijaya",
    "Lestari",
    "Hidayat",
    "Kurniawan",
    "Santoso",
    "Permata",
    "Nugroho",
    "Rahayu",
    "Setiawan",
    "Utami",
    "Firmansyah",
    "Puspita",
    "Hakim",
    "Anggraini",
]
DEPARTMENTS = {
    "Keuangan": [
        "Staf Keuangan",
        "Bendahara Pengeluaran",
        "Verifikator Keuangan",
        "Kepala Subbagian Keuangan",
    ],
    "Pengadaan": ["Staf Pengadaan", "Pejabat Pengadaan", "Pokja Pemilihan"],
    "Teknologi Informasi": ["Administrator Sistem", "Pranata Komputer", "Analis Jaringan"],
    "SDM": ["Analis SDM", "Staf Kepegawaian"],
    "Umum": ["Staf Umum", "Pengelola Barang Milik Negara", "Arsiparis"],
    "Perencanaan": ["Perencana", "Analis Anggaran"],
}
DEPT_GROUP = {
    "Keuangan": "DEPT-Keuangan",
    "Pengadaan": "DEPT-Pengadaan",
    "Teknologi Informasi": "DEPT-TI",
    "SDM": "DEPT-SDM",
    "Umum": "DEPT-Umum",
    "Perencanaan": "DEPT-Perencanaan",
}

N_EMPLOYEES = 160


def fmt_dt(d: datetime | None) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S") if d else ""


def fmt_d(d: date | None) -> str:
    return d.isoformat() if d else ""


def at_office_hours(rng: random.Random, d: date) -> datetime:
    return datetime(d.year, d.month, d.day, rng.randint(7, 16), rng.randint(0, 59), rng.randint(0, 59))


def make_username(first: str, last: str, used: set[str]) -> str:
    base = f"{first}.{last}".lower()
    name, i = base, 2
    while name in used:
        name = f"{base}{i}"
        i += 1
    used.add(name)
    return name


def generate(as_of: date, seed: int = 42, include_quality_issues: bool = False) -> dict:
    rng = random.Random(seed)
    used_names: set[str] = set()

    hr_rows: list[dict] = []
    ad_rows: list[dict] = []
    members: list[tuple[str, str]] = []
    truth: dict[str, list[str]] = {
        k: []
        for k in [
            "C-01",
            "C-02",
            "C-03",
            "C-04",
            "C-05",
            "C-06",
            "C-07",
        ]
    }
    truth_post_termination_logon: list[str] = []

    # ------------------------------------------------------------------
    # 1. Populasi normal: pegawai + akun AD yang sesuai kebijakan
    # ------------------------------------------------------------------
    employees = []
    for i in range(N_EMPLOYEES):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        dept = rng.choices(list(DEPARTMENTS), weights=[30, 20, 12, 10, 18, 10])[0]
        title = rng.choice(DEPARTMENTS[dept])
        emp_id = f"EMP{10001 + i}"
        hire = as_of - timedelta(days=rng.randint(200, 4000))
        employees.append(
            {
                "employee_id": emp_id,
                "full_name": f"{first} {last}",
                "first": first,
                "last": last,
                "department": dept,
                "job_title": title,
                "hire_date": hire,
                "status": "Aktif",
                "termination_date": None,
            }
        )

    # Sebagian pegawai sudah keluar (resign/pensiun/mutasi) dan akunnya sudah dinonaktifkan dengan benar
    for emp in rng.sample(employees, 14):
        emp["status"] = "Keluar"
        emp["termination_date"] = as_of - timedelta(days=rng.randint(20, 300))

    for emp in employees:
        sam = make_username(emp["first"], emp["last"], used_names)
        emp["sam"] = sam
        terminated = emp["status"] == "Keluar"
        if terminated:
            last_logon = at_office_hours(rng, emp["termination_date"] - timedelta(days=rng.randint(1, 5)))
            enabled = False
        else:
            last_logon = at_office_hours(rng, as_of - timedelta(days=rng.randint(0, 25)))
            enabled = True
        ad_rows.append(
            {
                "SamAccountName": sam,
                "DisplayName": emp["full_name"],
                "EmployeeID": emp["employee_id"],
                "Department": emp["department"],
                "Title": emp["job_title"],
                "Enabled": enabled,
                "WhenCreated": fmt_dt(at_office_hours(rng, emp["hire_date"])),
                "LastLogonDate": fmt_dt(last_logon),
                "PasswordLastSet": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(1, 80)))),
                "PasswordNeverExpires": False,
                "Description": "",
            }
        )
        members.append(("All-Staff", sam))
        members.append((DEPT_GROUP[emp["department"]], sam))

    ad_by_sam = {r["SamAccountName"]: r for r in ad_rows}
    active = [e for e in employees if e["status"] == "Aktif"]
    terminated = [e for e in employees if e["status"] == "Keluar"]

    # Grup aplikasi keuangan: pemisahan tugas dijaga pada populasi normal
    fin = [e for e in active if e["department"] == "Keuangan"]
    proc = [e for e in active if e["department"] == "Pengadaan"]
    it = [e for e in active if e["department"] == "Teknologi Informasi"]
    for e in fin[: len(fin) // 2]:
        members.append(("FIN-Pembayaran-Input", e["sam"]))
    for e in fin[len(fin) // 2 :]:
        members.append(("FIN-Pembayaran-Approve", e["sam"]))
    for e in proc:
        members.append(("PROC-Vendor-Master", e["sam"]))
    for e in it[:3]:  # admin TI yang sah
        members.append(("Domain Admins", e["sam"]))

    # Akun layanan (service account) yang terdaftar: dikecualikan dari uji pegawai
    for svc, desc in [
        ("svc_backup", "Service account - Veeam backup | Pemilik: Unit TI"),
        ("svc_sql_keuangan", "Service account - SQL Server aplikasi keuangan | Pemilik: Unit TI"),
        ("svc_scanner", "Service account - Scan to folder | Pemilik: Unit Umum"),
    ]:
        ad_rows.append(
            {
                "SamAccountName": svc,
                "DisplayName": svc,
                "EmployeeID": "",
                "Department": "Teknologi Informasi",
                "Title": "",
                "Enabled": True,
                "WhenCreated": fmt_dt(at_office_hours(rng, as_of - timedelta(days=900))),
                "LastLogonDate": fmt_dt(at_office_hours(rng, as_of - timedelta(days=1))),
                "PasswordLastSet": fmt_dt(at_office_hours(rng, as_of - timedelta(days=200))),
                "PasswordNeverExpires": True,
                "Description": desc,
            }
        )

    # Penanda agar satu akun hanya menerima satu jenis anomali (ground truth bersih)
    tainted: set[str] = set()

    def pick(pool: list[dict], k: int) -> list[dict]:
        candidates = [e for e in pool if e["sam"] not in tainted]
        chosen = rng.sample(candidates, k)
        tainted.update(e["sam"] for e in chosen)
        return chosen

    # ------------------------------------------------------------------
    # 2. Sisipkan anomali
    # ------------------------------------------------------------------

    # C-01: pegawai sudah keluar tetapi akun masih aktif (6 akun; 2 di antaranya masih dipakai login)
    extra_leavers = pick(active, 6)
    for idx, emp in enumerate(extra_leavers):
        emp["status"] = "Keluar"
        emp["termination_date"] = as_of - timedelta(days=rng.randint(45, 200))
        row = ad_by_sam[emp["sam"]]
        row["Enabled"] = True
        if idx < 2:
            # login SETELAH tanggal keluar -> indikasi akun dipakai pihak lain
            row["LastLogonDate"] = fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(2, 15))))
            truth_post_termination_logon.append(emp["sam"])
        else:
            row["LastLogonDate"] = fmt_dt(at_office_hours(rng, emp["termination_date"] - timedelta(days=2)))
        truth["C-01"].append(emp["sam"])

    # C-02: akun pegawai aktif tidak dipakai > 90 hari (dormant)
    for idx, emp in enumerate(pick(active, 8)):
        row = ad_by_sam[emp["sam"]]
        if idx == 0:
            row["LastLogonDate"] = ""  # tidak pernah login
            row["WhenCreated"] = fmt_dt(at_office_hours(rng, as_of - timedelta(days=150)))
        else:
            row["LastLogonDate"] = fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(95, 400))))
        truth["C-02"].append(emp["sam"])

    # C-03: akun pengguna biasa dengan password tidak pernah kedaluwarsa
    for emp in pick(active, 5):
        ad_by_sam[emp["sam"]]["PasswordNeverExpires"] = True
        truth["C-03"].append(emp["sam"])

    # C-04: pegawai non-TI menjadi anggota grup privileged
    non_it = [e for e in active if e["department"] != "Teknologi Informasi"]
    for emp, grp in zip(
        pick(non_it, 3), ["Domain Admins", "Domain Admins", "Enterprise Admins"], strict=True
    ):
        members.append((grp, emp["sam"]))
        truth["C-04"].append(emp["sam"])

    # C-05: konflik pemisahan tugas (segregation of duties)
    fin_free = [e for e in fin if e["sam"] not in tainted]
    in_input = {s for g, s in members if g == "FIN-Pembayaran-Input"}
    for emp in pick([e for e in fin_free if e["sam"] in in_input], 4):
        members.append(("FIN-Pembayaran-Approve", emp["sam"]))
        truth["C-05"].append(emp["sam"])
    for emp in pick([e for e in proc if e["sam"] not in tainted], 2):
        members.append(("FIN-Pembayaran-Input", emp["sam"]))
        truth["C-05"].append(emp["sam"])

    # C-06: akun yang tidak dapat ditelusuri ke data pegawai (orphan)
    orphan_specs = [
        ("rudi.hartono", "Rudi Hartono", "EMP19931", "Keuangan"),  # EmployeeID tidak ada di HR
        ("vendor.konsultan", "Konsultan Aplikasi", "", "Teknologi Informasi"),
        ("magang.dewi", "Dewi (Magang 2025)", "", "Umum"),
        ("test.user", "Test User", "", "Teknologi Informasi"),
    ]
    for sam, display, emp_id, dept in orphan_specs:
        ad_rows.append(
            {
                "SamAccountName": sam,
                "DisplayName": display,
                "EmployeeID": emp_id,
                "Department": dept,
                "Title": "",
                "Enabled": True,
                "WhenCreated": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(100, 700)))),
                "LastLogonDate": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(1, 30)))),
                "PasswordLastSet": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(5, 60)))),
                "PasswordNeverExpires": False,
                "Description": "",
            }
        )
        members.append(("All-Staff", sam))
        truth["C-06"].append(sam)

    # C-07: akun bersama / generik yang tidak melekat pada individu
    for sam, dept in [("keuangan01", "Keuangan"), ("admin.pengadaan", "Pengadaan"), ("staf.umum", "Umum")]:
        ad_rows.append(
            {
                "SamAccountName": sam,
                "DisplayName": sam,
                "EmployeeID": "",
                "Department": dept,
                "Title": "",
                "Enabled": True,
                "WhenCreated": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(300, 1500)))),
                "LastLogonDate": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(0, 10)))),
                "PasswordLastSet": fmt_dt(at_office_hours(rng, as_of - timedelta(days=rng.randint(5, 60)))),
                "PasswordNeverExpires": False,
                "Description": "Akun bersama bagian",
            }
        )
        members.append(("All-Staff", sam))
        members.append((DEPT_GROUP[dept], sam))
        truth["C-07"].append(sam)
    members.append(("FIN-Pembayaran-Input", "keuangan01"))

    # ------------------------------------------------------------------
    # 3. (Opsional) fixture isu kualitas data untuk demo.
    #    Dipilih dari akun normal agar dampaknya terhadap hasil dapat diprediksi:
    #    - EmployeeID duplikat di SDM  -> satu akun tampak orphan (C-06) padahal pegawainya ada
    #    - LastLogonDate tidak valid  -> akun tampak tidak pernah login (C-02) padahal aktif
    #    Kedua pengecualian palsu ini harus ditandai "perlu verifikasi" oleh tool.
    # ------------------------------------------------------------------
    needs_verification: dict[str, list[str]] = {}
    dq_truth: list[dict] = []
    dup_source = dup_target = None
    if include_quality_issues:
        name_count: dict[str, int] = {}
        for e in employees:
            name_count[e["full_name"]] = name_count.get(e["full_name"], 0) + 1
        safe = [
            e
            for e in active
            if e["department"] in ("SDM", "Umum", "Perencanaan") and name_count[e["full_name"]] == 1
        ]
        dup_source, dup_target, bad_date = pick(safe, 3)
        ad_by_sam[bad_date["sam"]]["LastLogonDate"] = "2026-99-99 25:61:61"
        truth["C-02"].append(bad_date["sam"])
        truth["C-06"].append(dup_target["sam"])
        needs_verification = {"C-02": [bad_date["sam"]], "C-06": [dup_target["sam"]]}
        dq_truth = [
            {"rule": "Unique key", "dataset": "hr_pegawai.csv", "subject": dup_source["employee_id"]},
            {"rule": "Format tanggal", "dataset": "ad_users.csv", "subject": bad_date["sam"]},
        ]

    for emp in employees:
        hr_rows.append(
            {
                "employee_id": emp["employee_id"],
                "nama_lengkap": emp["full_name"],
                "unit_kerja": emp["department"],
                "jabatan": emp["job_title"],
                "status": emp["status"],
                "tanggal_masuk": fmt_d(emp["hire_date"]),
                "tanggal_keluar": fmt_d(emp["termination_date"]),
            }
        )
        if emp is dup_target:
            hr_rows[-1]["employee_id"] = dup_source["employee_id"]  # salah input ID di SDM

    rng.shuffle(ad_rows)
    member_rows = [{"GroupName": g, "SamAccountName": s} for g, s in sorted(set(members))]

    return {
        "hr": hr_rows,
        "ad": ad_rows,
        "members": member_rows,
        "truth": {
            "as_of": as_of.isoformat(),
            "seed": seed,
            "expected_exceptions": {k: sorted(v) for k, v in truth.items()},
            "post_termination_logon": sorted(truth_post_termination_logon),
            "needs_verification": {k: sorted(v) for k, v in needs_verification.items()},
            "data_quality_issues": dq_truth,
        },
    }


def write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate data sintetis HR + Active Directory")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Tanggal posisi data (YYYY-MM-DD)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default="data", help="Folder output")
    parser.add_argument(
        "--quality-issues", action="store_true", help="Sisipkan fixture masalah kualitas data untuk demo"
    )
    args = parser.parse_args()

    as_of = date.fromisoformat(args.as_of)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    result = generate(as_of, args.seed, include_quality_issues=args.quality_issues)
    write_csv(out / "hr_pegawai.csv", result["hr"])
    write_csv(out / "ad_users.csv", result["ad"])
    write_csv(out / "ad_group_members.csv", result["members"])
    (out / "_ground_truth.json").write_text(json.dumps(result["truth"], indent=2), encoding="utf-8")

    print(f"Data sintetis dibuat di {out}/ (posisi {as_of}):")
    print(f"  hr_pegawai.csv        : {len(result['hr'])} pegawai")
    print(f"  ad_users.csv          : {len(result['ad'])} akun")
    print(f"  ad_group_members.csv  : {len(result['members'])} keanggotaan grup")


if __name__ == "__main__":
    main()
