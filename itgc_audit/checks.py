"""
Prosedur pengujian pengendalian akses logis (ITGC - Logical Access).

Setiap fungsi uji menerima data dan konfigurasi, lalu mengembalikan CheckResult
berisi jumlah populasi yang diuji dan daftar pengecualian (exceptions).
Seluruh uji hanya membaca data; tidak ada perubahan pada sistem entitas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .loader import AuditData


@dataclass
class ExceptionItem:
    account: str
    name: str
    unit: str
    detail: str
    escalate: bool = False  # tanda pengecualian yang perlu perhatian khusus
    verify_note: str = ""  # diisi bila pengecualian mungkin dipengaruhi isu kualitas data


@dataclass
class CheckResult:
    check_id: str
    population: int
    population_desc: str
    exceptions: list[ExceptionItem] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.exceptions


# ----------------------------------------------------------------------
# Klasifikasi akun
# ----------------------------------------------------------------------


def is_service_account(user: dict, cfg: dict) -> bool:
    return any(user["SamAccountName"].lower().startswith(p) for p in cfg["service_account_prefixes"])


def is_generic_account(user: dict, cfg: dict) -> bool:
    sam = user["SamAccountName"].lower()
    if any(re.search(p, sam) for p in cfg["generic_account_patterns"]):
        return True
    desc = user.get("Description", "").lower()
    return any(k in desc for k in cfg["generic_description_keywords"])


def _enabled_users(data: AuditData, cfg: dict, include_service: bool = False) -> list[dict]:
    return [u for u in data.ad_users if u["Enabled"] and (include_service or not is_service_account(u, cfg))]


def _unit_of(user: dict, hr_by_id: dict) -> str:
    emp = hr_by_id.get(user["EmployeeID"])
    return emp["unit_kerja"] if emp else (user.get("Department") or "-")


def _fmt(d: datetime | None) -> str:
    return d.strftime("%d-%m-%Y") if d else "tidak pernah"


# ----------------------------------------------------------------------
# Prosedur uji
# ----------------------------------------------------------------------


def check_terminated_enabled(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-01: akun aktif milik pegawai yang menurut SDM sudah keluar."""
    hr = data.hr_by_id
    population = [u for u in _enabled_users(data, cfg) if u["EmployeeID"] in hr]
    result = CheckResult("C-01", len(population), "akun aktif yang terhubung ke data pegawai SDM")
    for u in population:
        emp = hr[u["EmployeeID"]]
        if emp["status"].lower() != "keluar":
            continue
        left = emp["tanggal_keluar"]
        last = u["LastLogonDate"]
        used_after = bool(left and last and last > left)
        detail = f"Keluar {_fmt(left)}; LastLogonDate tercatat {_fmt(last)}"
        if used_after:
            days = (last - left).days
            detail += f" - INDIKASI LastLogonDate {days} HARI SETELAH TANGGAL KELUAR"
        result.exceptions.append(
            ExceptionItem(
                u["SamAccountName"], u["DisplayName"], emp["unit_kerja"], detail, escalate=used_after
            )
        )
    return result


def check_dormant(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-02: akun pegawai aktif yang tidak login melebihi batas hari."""
    hr = data.hr_by_id
    limit = cfg["dormant_days"]
    cutoff = datetime.combine(as_of, datetime.min.time()) - timedelta(days=limit)
    population = [
        u
        for u in _enabled_users(data, cfg)
        if u["EmployeeID"] in hr and hr[u["EmployeeID"]]["status"].lower() == "aktif"
    ]
    result = CheckResult("C-02", len(population), "akun aktif milik pegawai berstatus aktif")
    for u in population:
        last = u["LastLogonDate"]
        if last is None:
            created = u["WhenCreated"]
            if created and created < cutoff:
                age = (as_of - created.date()).days
                if "LastLogonDate" in u.get("_invalid_fields", []):
                    detail = (
                        f"LastLogonDate tidak valid di data sumber; penggunaan akun sejak dibuat "
                        f"{_fmt(created)} ({age} hari) tidak dapat dipastikan"
                    )
                else:
                    detail = f"Tidak pernah login sejak dibuat {_fmt(created)} ({age} hari)"
                result.exceptions.append(
                    ExceptionItem(u["SamAccountName"], u["DisplayName"], _unit_of(u, hr), detail)
                )
        elif last < cutoff:
            idle = (as_of - last.date()).days
            result.exceptions.append(
                ExceptionItem(
                    u["SamAccountName"],
                    u["DisplayName"],
                    _unit_of(u, hr),
                    f"Login terakhir {_fmt(last)} ({idle} hari, batas {limit} hari)",
                )
            )
    return result


def check_password_never_expires(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-03: akun pengguna (bukan service account) dengan PasswordNeverExpires."""
    hr = data.hr_by_id
    population = _enabled_users(data, cfg)
    result = CheckResult("C-03", len(population), "akun pengguna aktif (di luar service account)")
    for u in population:
        if u["PasswordNeverExpires"]:
            result.exceptions.append(
                ExceptionItem(
                    u["SamAccountName"],
                    u["DisplayName"],
                    _unit_of(u, hr),
                    "PasswordNeverExpires = True",
                )
            )
    return result


def check_privileged_outside_it(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-04: anggota grup privileged yang berasal dari luar unit yang diizinkan."""
    hr = data.hr_by_id
    privileged = set(cfg["privileged_groups"])
    allowed = set(cfg["privileged_allowed_units"])
    groups = data.groups_by_user
    population = [
        u
        for u in _enabled_users(data, cfg, include_service=True)
        if groups.get(u["SamAccountName"], set()) & privileged
    ]
    result = CheckResult("C-04", len(population), "akun aktif anggota grup privileged")
    for u in population:
        unit = _unit_of(u, hr)
        if unit not in allowed:
            member_of = ", ".join(sorted(groups[u["SamAccountName"]] & privileged))
            result.exceptions.append(
                ExceptionItem(
                    u["SamAccountName"],
                    u["DisplayName"],
                    unit,
                    f"Anggota {member_of}",
                )
            )
    return result


def check_segregation_of_duties(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-05: satu akun memegang dua grup yang saling bertentangan."""
    hr = data.hr_by_id
    groups = data.groups_by_user
    sod_groups = {g for rule in cfg["sod_conflicts"] for g in rule["groups"]}
    population = [
        u
        for u in _enabled_users(data, cfg, include_service=True)
        if groups.get(u["SamAccountName"], set()) & sod_groups
    ]
    result = CheckResult(
        "C-05", len(population), "akun aktif yang memiliki akses aplikasi keuangan/pengadaan"
    )
    for u in population:
        held = groups[u["SamAccountName"]]
        conflicts = [
            f"{' + '.join(rule['groups'])} ({rule['description']})"
            for rule in cfg["sod_conflicts"]
            if set(rule["groups"]) <= held
        ]
        if conflicts:
            result.exceptions.append(
                ExceptionItem(
                    u["SamAccountName"],
                    u["DisplayName"],
                    _unit_of(u, hr),
                    "; ".join(conflicts),
                )
            )
    return result


def check_orphan_accounts(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-06: akun individual yang tidak dapat ditelusuri ke data pegawai."""
    hr = data.hr_by_id
    population = _enabled_users(data, cfg)
    result = CheckResult("C-06", len(population), "akun pengguna aktif (di luar service account)")
    for u in population:
        if is_generic_account(u, cfg):
            continue  # diuji pada C-07
        emp_id = u["EmployeeID"]
        if not emp_id:
            detail = "EmployeeID kosong"
        elif emp_id not in hr:
            detail = f"EmployeeID {emp_id} tidak ditemukan di data SDM"
        else:
            continue
        result.exceptions.append(
            ExceptionItem(
                u["SamAccountName"],
                u["DisplayName"],
                u.get("Department") or "-",
                detail,
            )
        )
    return result


def check_generic_accounts(data: AuditData, cfg: dict, as_of: date) -> CheckResult:
    """C-07: akun bersama/generik yang tidak melekat pada individu."""
    groups = data.groups_by_user
    population = _enabled_users(data, cfg)
    result = CheckResult("C-07", len(population), "akun pengguna aktif (di luar service account)")
    for u in population:
        if is_generic_account(u, cfg):
            held = sorted(groups.get(u["SamAccountName"], set()) - {"All-Staff"})
            detail = "Terindikasi akun bersama/generik berdasarkan pola nama/deskripsi"
            if held:
                detail += f"; akses: {', '.join(held)}"
            result.exceptions.append(
                ExceptionItem(
                    u["SamAccountName"],
                    u["DisplayName"],
                    u.get("Department") or "-",
                    detail,
                )
            )
    return result


ALL_CHECKS = [
    check_terminated_enabled,
    check_dormant,
    check_password_never_expires,
    check_privileged_outside_it,
    check_segregation_of_duties,
    check_orphan_accounts,
    check_generic_accounts,
]


def annotate_data_quality(results: list[CheckResult], data: AuditData) -> None:
    """
    Tandai pengecualian yang mungkin dipengaruhi isu kualitas data.

    Pengecualian tetap dilaporkan, tetapi diberi catatan "perlu verifikasi" agar
    tidak langsung disimpulkan sebagai kelemahan pengendalian. Selain kunci yang
    terdampak langsung, akun tanpa EmployeeID yang valid dicocokkan ke data SDM
    memakai nama sebagai kunci sekunder.
    """
    affected: dict[str, list[str]] = {}
    for issue in data.quality_issues:
        for subject in issue.subjects:
            affected.setdefault(subject, []).append(issue.rule)
    users = {u["SamAccountName"]: u for u in data.ad_users}
    hr = data.hr_by_id
    hr_by_name: dict[str, list[dict]] = {}
    for row in data.hr:
        hr_by_name.setdefault(row.get("nama_lengkap", "").strip().lower(), []).append(row)

    for result in results:
        for item in result.exceptions:
            user = users.get(item.account, {})
            emp_id = user.get("EmployeeID", "")
            notes = []
            if f"acct:{item.account}" in affected:
                rules = ", ".join(sorted(set(affected[f"acct:{item.account}"])))
                notes.append(
                    f"data akun ini memiliki isu kualitas data ({rules}); hasil uji dapat terpengaruh"
                )
            if emp_id and f"emp:{emp_id}" in affected:
                notes.append(f"EmployeeID {emp_id} memiliki isu kualitas data di data SDM")
            if emp_id and emp_id not in hr:
                matches = hr_by_name.get(user.get("DisplayName", "").strip().lower(), [])
                if len(matches) == 1:
                    other = matches[0]["employee_id"]
                    note = (
                        f"nama cocok dengan pegawai {other} di data SDM; kemungkinan EmployeeID tidak "
                        f"sinkron antara AD dan SDM"
                    )
                    if f"emp:{other}" in affected:
                        note += f" (EmployeeID {other} terduplikasi di data SDM)"
                    notes.append(note)
            item.verify_note = "; ".join(notes)


def run_all(data: AuditData, cfg: dict, as_of: date) -> list[CheckResult]:
    results = [check(data, cfg, as_of) for check in ALL_CHECKS]
    annotate_data_quality(results, data)
    return results
