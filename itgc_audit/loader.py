"""Memuat data ekspor dan mencatat register bukti SHA-256."""

from __future__ import annotations

import csv
import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = {
    "hr_pegawai.csv": {"employee_id", "nama_lengkap", "unit_kerja", "status", "tanggal_keluar"},
    "ad_users.csv": {
        "SamAccountName",
        "DisplayName",
        "EmployeeID",
        "Department",
        "Enabled",
        "WhenCreated",
        "LastLogonDate",
        "PasswordNeverExpires",
        "Description",
    },
    "ad_group_members.csv": {"GroupName", "SamAccountName"},
}


@dataclass
class EvidenceFile:
    """Satu file bukti yang diterima dari entitas."""

    name: str
    sha256: str
    rows: int
    size_bytes: int


@dataclass(frozen=True)
class DataQualityIssue:
    severity: str
    dataset: str
    rule: str
    detail: str
    # Kunci data yang terdampak, mis. "emp:EMP10001" atau "acct:adi.pratama".
    # Dipakai untuk menandai pengecualian yang perlu diverifikasi.
    subjects: tuple[str, ...] = ()


@dataclass
class AuditData:
    hr: list[dict]
    ad_users: list[dict]
    group_members: list[dict]
    evidence: list[EvidenceFile] = field(default_factory=list)
    quality_issues: list[DataQualityIssue] = field(default_factory=list)

    @property
    def hr_by_id(self) -> dict[str, dict]:
        """Pilih record SDM paling konservatif untuk ID duplikat.

        Record berstatus keluar didahulukan agar konflik dengan record aktif
        tidak menghilangkan pengecualian C-01. Isu duplikasi tetap ditandai
        untuk verifikasi melalui validasi kualitas data.
        """
        result: dict[str, dict] = {}
        for row in self.hr:
            employee_id = row.get("employee_id")
            if not employee_id:
                continue
            current = result.get(employee_id)
            if current is None or self._hr_record_priority(row) < self._hr_record_priority(current):
                result[employee_id] = row
        return result

    @staticmethod
    def _hr_record_priority(row: dict) -> tuple[bool, datetime]:
        terminated = str(row.get("status", "")).strip().lower() == "keluar"
        termination_date = row.get("tanggal_keluar")
        if not isinstance(termination_date, datetime):
            termination_date = datetime.max
        return (not terminated, termination_date)

    @property
    def groups_by_user(self) -> dict[str, set[str]]:
        result: dict[str, set[str]] = {}
        for member in self.group_members:
            result.setdefault(member["SamAccountName"], set()).add(member["GroupName"])
        return result


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_bool(value: str) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes", "ya"}


def parse_datetime(value: str) -> datetime | None:
    """Parse tanggal valid. Nilai kosong menghasilkan None, format invalid melempar ValueError."""
    value = (value or "").strip()
    if not value:
        return None
    for fmt in (
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
        "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %I:%M:%S %p",
    ):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    raise ValueError(f"Format tanggal tidak dikenali: {value!r}")


def _read_csv(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"File bukti tidak ditemukan: {path}")
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = REQUIRED_COLUMNS[path.name] - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name} tidak memiliki kolom wajib: {sorted(missing)}")
        return [{k: (v or "").strip() for k, v in row.items()} for row in reader]


def validate_data_quality(
    hr: list[dict], ad_users: list[dict], group_members: list[dict]
) -> list[DataQualityIssue]:
    issues: list[DataQualityIssue] = []

    def duplicates(rows: list[dict], key: str) -> list[str]:
        seen: set[str] = set()
        dup: set[str] = set()
        for row in rows:
            value = str(row.get(key, "")).strip()
            if not value:
                continue
            if value in seen:
                dup.add(value)
            seen.add(value)
        return sorted(dup)

    for key, dataset, rows, prefix in (
        ("employee_id", "hr_pegawai.csv", hr, "emp"),
        ("SamAccountName", "ad_users.csv", ad_users, "acct"),
    ):
        dup = duplicates(rows, key)
        if dup:
            issues.append(
                DataQualityIssue(
                    "Kritis",
                    dataset,
                    "Unique key",
                    f"Nilai duplikat: {', '.join(dup[:10])}",
                    tuple(f"{prefix}:{value}" for value in dup),
                )
            )

    for row in hr:
        hire = row.get("tanggal_masuk")
        term = row.get("tanggal_keluar")
        if isinstance(hire, datetime) and isinstance(term, datetime) and term < hire:
            issues.append(
                DataQualityIssue(
                    "Kritis",
                    "hr_pegawai.csv",
                    "Tanggal konsisten",
                    f"{row.get('employee_id', '-')}: tanggal_keluar sebelum tanggal_masuk",
                    (f"emp:{row.get('employee_id', '')}",),
                )
            )

    for row in ad_users:
        created = row.get("WhenCreated")
        last = row.get("LastLogonDate")
        if isinstance(created, datetime) and isinstance(last, datetime) and last < created:
            issues.append(
                DataQualityIssue(
                    "Sedang",
                    "ad_users.csv",
                    "Tanggal konsisten",
                    f"{row.get('SamAccountName', '-')}: LastLogonDate sebelum WhenCreated",
                    (f"acct:{row.get('SamAccountName', '')}",),
                )
            )

    seen_members: set[tuple[str, str]] = set()
    for row in group_members:
        pair = (
            str(row.get("GroupName", "")).strip(),
            str(row.get("SamAccountName", "")).strip(),
        )
        if pair in seen_members and pair != ("", ""):
            issues.append(
                DataQualityIssue(
                    "Sedang",
                    "ad_group_members.csv",
                    "Unique membership",
                    f"Keanggotaan grup duplikat: {pair[0]} / {pair[1]}",
                )
            )
        seen_members.add(pair)

    return issues


def _parse_date_field(
    row: dict,
    field: str,
    dataset: str,
    row_number: int,
    record_key: str,
    quality_issues: list[DataQualityIssue],
) -> None:
    raw = row.get(field, "")
    if not raw:
        row[field] = None
        return
    try:
        row[field] = parse_datetime(raw)
    except ValueError:
        row[field] = None
        row.setdefault("_invalid_fields", []).append(field)
        quality_issues.append(
            DataQualityIssue(
                "Kritis",
                dataset,
                "Format tanggal",
                f"{record_key} (baris {row_number} pada file): {field} bernilai {raw!r} tidak valid "
                f"dan diperlakukan sebagai kosong",
                (f"{'acct' if dataset == 'ad_users.csv' else 'emp'}:{record_key}",),
            )
        )


def load(data_dir: str | Path) -> AuditData:
    data_dir = Path(data_dir)
    files = {name: data_dir / name for name in REQUIRED_COLUMNS}
    raw = {name: _read_csv(path) for name, path in files.items()}
    quality_issues: list[DataQualityIssue] = []

    ad_users = raw["ad_users.csv"]
    for row_number, row in enumerate(ad_users, 2):
        row["Enabled"] = parse_bool(row["Enabled"])
        row["PasswordNeverExpires"] = parse_bool(row["PasswordNeverExpires"])
        key = row["SamAccountName"]
        _parse_date_field(row, "WhenCreated", "ad_users.csv", row_number, key, quality_issues)
        _parse_date_field(row, "LastLogonDate", "ad_users.csv", row_number, key, quality_issues)

    hr = raw["hr_pegawai.csv"]
    for row_number, row in enumerate(hr, 2):
        key = row["employee_id"]
        _parse_date_field(row, "tanggal_masuk", "hr_pegawai.csv", row_number, key, quality_issues)
        _parse_date_field(row, "tanggal_keluar", "hr_pegawai.csv", row_number, key, quality_issues)

    quality_issues.extend(validate_data_quality(hr, ad_users, raw["ad_group_members.csv"]))

    evidence = [
        EvidenceFile(
            name=name,
            sha256=sha256_of(path),
            rows=len(raw[name]),
            size_bytes=path.stat().st_size,
        )
        for name, path in files.items()
    ]
    return AuditData(
        hr=hr,
        ad_users=ad_users,
        group_members=raw["ad_group_members.csv"],
        evidence=evidence,
        quality_issues=quality_issues,
    )
