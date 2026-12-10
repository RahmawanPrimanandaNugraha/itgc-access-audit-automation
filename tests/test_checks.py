"""Pengujian akurasi prosedur audit dan kualitas laporan."""

from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from generate_data import generate, write_csv  # noqa: E402

from itgc_audit.__main__ import main as cli_main  # noqa: E402
from itgc_audit.checks import is_generic_account, run_all  # noqa: E402
from itgc_audit.loader import load, validate_data_quality  # noqa: E402
from itgc_audit.report import md_cell, risk_for, validate_config, write_reports  # noqa: E402

CONFIG = json.loads((ROOT / "config" / "audit_config.json").read_text(encoding="utf-8"))
AS_OF = date(2026, 11, 30)


def build_dataset(folder: Path, seed: int, quality_issues: bool = False) -> dict:
    result = generate(AS_OF, seed, include_quality_issues=quality_issues)
    write_csv(folder / "hr_pegawai.csv", result["hr"])
    write_csv(folder / "ad_users.csv", result["ad"])
    write_csv(folder / "ad_group_members.csv", result["members"])
    return result["truth"]


class TestDetectionAccuracy(unittest.TestCase):
    SEEDS = [1, 7, 42, 2024, 99999]

    def test_matches_ground_truth_for_multiple_seeds(self):
        for seed in self.SEEDS:
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                truth = build_dataset(folder, seed)
                results = run_all(load(folder), CONFIG, AS_OF)
                for result in results:
                    got = sorted(exception.account for exception in result.exceptions)
                    expected = truth["expected_exceptions"][result.check_id]
                    self.assertEqual(got, expected, f"{result.check_id} seed={seed}")

    def test_post_termination_logon_is_escalated(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            truth = build_dataset(folder, 42)
            c01 = run_all(load(folder), CONFIG, AS_OF)[0]
            escalated = sorted(exception.account for exception in c01.exceptions if exception.escalate)
            self.assertEqual(escalated, truth["post_termination_logon"])


class TestRules(unittest.TestCase):
    def test_generic_account_patterns(self):
        def account(sam: str, description: str = "") -> dict:
            return {"SamAccountName": sam, "Description": description}

        self.assertTrue(is_generic_account(account("keuangan01"), CONFIG))
        self.assertTrue(is_generic_account(account("admin.pengadaan"), CONFIG))
        self.assertTrue(is_generic_account(account("loket", "Akun bersama loket"), CONFIG))
        self.assertFalse(is_generic_account(account("adi.pratama"), CONFIG))
        self.assertFalse(is_generic_account(account("adi.pratama2"), CONFIG))

    def test_disabled_accounts_are_out_of_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            data = load(folder)
            for user in data.ad_users:
                user["Enabled"] = False
            results = run_all(data, CONFIG, AS_OF)
            self.assertTrue(all(result.population == 0 and result.passed for result in results))

    def test_data_quality_checks_detect_duplicates_and_date_inconsistency(self):
        hr = [
            {
                "employee_id": "EMP1",
                "tanggal_masuk": datetime(2026, 1, 10),
                "tanggal_keluar": datetime(2025, 1, 10),
            },
            {"employee_id": "EMP1", "tanggal_masuk": datetime(2026, 2, 1), "tanggal_keluar": None},
        ]
        ad = [
            {
                "SamAccountName": "user1",
                "WhenCreated": datetime(2026, 1, 2),
                "LastLogonDate": datetime(2025, 1, 2),
            },
            {"SamAccountName": "user1", "WhenCreated": datetime(2026, 1, 2), "LastLogonDate": None},
        ]
        members = [
            {"GroupName": "G", "SamAccountName": "user1"},
            {"GroupName": "G", "SamAccountName": "user1"},
        ]
        issues = validate_data_quality(hr, ad, members)
        rules = {issue.rule for issue in issues}
        self.assertIn("Unique key", rules)
        self.assertIn("Tanggal konsisten", rules)
        self.assertIn("Unique membership", rules)

    def test_invalid_date_becomes_quality_issue_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            with (folder / "ad_users.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            target = next(r for r in rows if r["EmployeeID"] and not r["SamAccountName"].startswith("svc_"))
            target["LastLogonDate"] = "2026-99-99 25:61:61"
            write_csv(folder / "ad_users.csv", rows)

            data = load(folder)
            issue = next(i for i in data.quality_issues if i.rule == "Format tanggal")
            self.assertIn(target["SamAccountName"], issue.detail)
            for result in run_all(data, CONFIG, AS_OF):
                for item in result.exceptions:
                    if item.account == target["SamAccountName"]:
                        self.assertTrue(item.verify_note, f"{result.check_id} tanpa catatan verifikasi")

    def test_risk_is_derived_from_config(self):
        expected = {
            "C-01": "Tinggi",
            "C-02": "Sedang",
            "C-03": "Sedang",
            "C-04": "Tinggi",
            "C-05": "Tinggi",
            "C-06": "Sedang",
            "C-07": "Sedang",
        }
        for check_id, risk in expected.items():
            self.assertEqual(risk_for(check_id, CONFIG), risk)

    def test_risk_matrix_contains_only_reachable_scores(self):
        self.assertEqual(set(CONFIG["risk_methodology"]["matrix"]), {"1", "2", "3", "4", "6", "9"})


class TestEvidenceAndReport(unittest.TestCase):
    def test_hash_changes_when_evidence_is_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            before = {item.name: item.sha256 for item in load(folder).evidence}
            with (folder / "ad_users.csv").open("a", encoding="utf-8") as file:
                file.write("\n")
            after = {item.name: item.sha256 for item in load(folder).evidence}
            self.assertNotEqual(before["ad_users.csv"], after["ad_users.csv"])
            self.assertEqual(before["hr_pegawai.csv"], after["hr_pegawai.csv"])

    def test_missing_column_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            path = folder / "ad_group_members.csv"
            path.write_text("Group,User\nDomain Admins,x\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                load(folder)

    def test_reports_are_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            data = load(folder)
            results = run_all(data, CONFIG, AS_OF)
            paths = write_reports(folder / "out", results, data.evidence, CONFIG, AS_OF, data.quality_issues)
            md = paths["markdown"].read_text(encoding="utf-8")
            html = paths["html"].read_text(encoding="utf-8")
            for section in ("Kondisi", "Kriteria", "Sebab", "Akibat", "Rekomendasi"):
                self.assertIn(section, md)
            self.assertEqual(html.count("<h2>6. Kualitas Data dan Integritas Bukti</h2>"), 1)
            self.assertIn("<th>Populasi</th>", html)
            self.assertNotIn("keluar/mutasi", html)
            self.assertIn("ambang 90 hari", md)
            self.assertNotIn("{dormant_days}", md)
            with paths["csv"].open(encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), sum(len(result.exceptions) for result in results))

    def test_conflicting_duplicate_employee_does_not_hide_c01_exception(self):
        for position in ("before", "after"):
            with self.subTest(position=position), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                truth = build_dataset(folder, 42)
                account = truth["expected_exceptions"]["C-01"][0]
                baseline_data = load(folder)
                baseline_c01 = run_all(baseline_data, CONFIG, AS_OF)[0]
                employee_id = next(
                    user["EmployeeID"]
                    for user in baseline_data.ad_users
                    if user["SamAccountName"] == account
                )
                with (folder / "hr_pegawai.csv").open(encoding="utf-8") as file:
                    hr_rows = list(csv.DictReader(file))
                departed = next(row for row in hr_rows if row["employee_id"] == employee_id)
                conflicting = dict(departed, status="Aktif", tanggal_keluar="")
                index = 0 if position == "before" else len(hr_rows)
                hr_rows.insert(index, conflicting)
                write_csv(folder / "hr_pegawai.csv", hr_rows)

                data = load(folder)
                c01 = run_all(data, CONFIG, AS_OF)[0]
                exceptions = {item.account: item for item in c01.exceptions}
                self.assertEqual(
                    sorted(exceptions), truth["expected_exceptions"]["C-01"]
                )
                self.assertEqual(len(exceptions), 6)
                self.assertIn(employee_id, exceptions[account].verify_note)
                self.assertEqual(c01.population, baseline_c01.population)

                paths = write_reports(
                    folder / "out",
                    [c01],
                    data.evidence,
                    CONFIG,
                    AS_OF,
                    data.quality_issues,
                )
                self.assertIn("Perlu verifikasi", paths["markdown"].read_text(encoding="utf-8"))
                self.assertIn("Perlu verifikasi", paths["html"].read_text(encoding="utf-8"))
                with paths["csv"].open(encoding="utf-8-sig") as file:
                    rows = list(csv.DictReader(file))
                flagged = next(row for row in rows if row["akun"] == account)
                self.assertIn(employee_id, flagged["catatan_verifikasi_kualitas_data"])

    def test_sections_are_numbered_consistently(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42)
            data = load(folder)
            results = run_all(data, CONFIG, AS_OF)
            paths = write_reports(folder / "out", results, data.evidence, CONFIG, AS_OF, data.quality_issues)
            md = paths["markdown"].read_text(encoding="utf-8")
            numbers = [line.split(".")[0][3:] for line in md.splitlines() if line.startswith("## ")]
            self.assertEqual(numbers, [str(i) for i in range(1, 9)])


class TestDataQualityImpact(unittest.TestCase):
    """Isu kualitas data harus terdeteksi DAN pengecualian yang terdampak harus ditandai."""

    def test_demo_fixture_matches_ground_truth_and_flags_affected_exceptions(self):
        for seed in TestDetectionAccuracy.SEEDS:
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                truth = build_dataset(folder, seed, quality_issues=True)
                data = load(folder)
                found = {(i.rule, i.dataset) for i in data.quality_issues}
                expected = {(i["rule"], i["dataset"]) for i in truth["data_quality_issues"]}
                self.assertEqual(found, expected)
                for result in run_all(data, CONFIG, AS_OF):
                    got = sorted(item.account for item in result.exceptions)
                    self.assertEqual(got, truth["expected_exceptions"][result.check_id], result.check_id)
                    flagged = sorted(item.account for item in result.exceptions if item.verify_note)
                    self.assertEqual(
                        flagged, truth["needs_verification"].get(result.check_id, []), result.check_id
                    )

    def test_clean_data_has_no_verification_flags(self):
        for seed in TestDetectionAccuracy.SEEDS:
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                build_dataset(folder, seed)
                data = load(folder)
                self.assertEqual(data.quality_issues, [])
                results = run_all(data, CONFIG, AS_OF)
                self.assertFalse(any(item.verify_note for r in results for item in r.exceptions))

    def test_report_warns_about_affected_exceptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            build_dataset(folder, 42, quality_issues=True)
            data = load(folder)
            results = run_all(data, CONFIG, AS_OF)
            paths = write_reports(folder / "out", results, data.evidence, CONFIG, AS_OF, data.quality_issues)
            md = paths["markdown"].read_text(encoding="utf-8")
            self.assertIn("2 pengecualian ditandai *perlu verifikasi*", md)
            with paths["csv"].open(encoding="utf-8-sig") as file:
                notes = [row["catatan_verifikasi_kualitas_data"] for row in csv.DictReader(file)]
            self.assertEqual(sum(1 for n in notes if n), 2)


class TestConfigValidation(unittest.TestCase):
    def test_shipped_config_is_valid(self):
        validate_config(CONFIG)

    def test_missing_risk_profile_is_rejected(self):
        cfg = copy.deepcopy(CONFIG)
        del cfg["risk_profiles"]["C-05"]
        with self.assertRaisesRegex(ValueError, "C-05"):
            validate_config(cfg)

    def test_invalid_likelihood_is_rejected(self):
        cfg = copy.deepcopy(CONFIG)
        cfg["risk_profiles"]["C-01"]["likelihood"] = 5
        with self.assertRaises(ValueError):
            validate_config(cfg)

    def test_invalid_dormant_days_and_regex_are_rejected(self):
        for key, value in (("dormant_days", 0), ("dormant_days", "90"), ("generic_account_patterns", ["("])):
            cfg = copy.deepcopy(CONFIG)
            cfg[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                validate_config(cfg)

    def test_markdown_cell_escapes_pipe(self):
        self.assertEqual(md_cell("a|b\nc"), "a\\|b c")

    def test_cli_returns_error_code_instead_of_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "config.json"
            cfg = copy.deepcopy(CONFIG)
            del cfg["risk_profiles"]
            bad.write_text(json.dumps(cfg), encoding="utf-8")
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                code = cli_main(["--config", str(bad), "--data", str(ROOT / "data")])
            self.assertEqual(code, 2)
            self.assertIn("Konfigurasi tidak valid", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
