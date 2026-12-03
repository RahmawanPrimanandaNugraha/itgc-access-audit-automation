"""Pengujian akurasi prosedur audit dan kualitas laporan."""

from __future__ import annotations

import csv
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
from itgc_audit.checks import is_generic_account, run_all  # noqa: E402
from itgc_audit.loader import load, validate_data_quality  # noqa: E402
from itgc_audit.report import risk_for, write_reports  # noqa: E402

CONFIG = json.loads((ROOT / "config" / "audit_config.json").read_text(encoding="utf-8"))
AS_OF = date(2026, 11, 30)


def build_dataset(folder: Path, seed: int) -> dict:
    result = generate(AS_OF, seed)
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
            {"employee_id": "EMP1", "tanggal_masuk": datetime(2026, 1, 10), "tanggal_keluar": datetime(2025, 1, 10)},
            {"employee_id": "EMP1", "tanggal_masuk": datetime(2026, 2, 1), "tanggal_keluar": None},
        ]
        ad = [
            {"SamAccountName": "user1", "WhenCreated": datetime(2026, 1, 2), "LastLogonDate": datetime(2025, 1, 2)},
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
            truth = build_dataset(folder, 42)
            with (folder / "ad_users.csv").open(encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            rows[0]["LastLogonDate"] = "2026-99-99 25:61:61"
            write_csv(folder / "ad_users.csv", rows)

            data = load(folder)
            self.assertTrue(any(issue.rule == "Format tanggal" for issue in data.quality_issues))
            results = run_all(data, CONFIG, AS_OF)
            self.assertLessEqual(sum(len(result.exceptions) for result in results), 35)
            self.assertEqual(len(truth["expected_exceptions"]["C-01"]), 6)

    def test_risk_is_derived_from_config(self):
        expected = {"C-01": "Tinggi", "C-02": "Sedang", "C-03": "Sedang", "C-04": "Tinggi", "C-05": "Tinggi", "C-06": "Sedang", "C-07": "Sedang"}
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
            with paths["csv"].open(encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))
            self.assertEqual(len(rows), sum(len(result.exceptions) for result in results))

    def test_quality_issue_demo_fixture_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            result = generate(AS_OF, 42, include_quality_issues=True)
            write_csv(folder / "hr_pegawai.csv", result["hr"])
            write_csv(folder / "ad_users.csv", result["ad"])
            write_csv(folder / "ad_group_members.csv", result["members"])
            data = load(folder)
            rules = {issue.rule for issue in data.quality_issues}
            self.assertIn("Unique key", rules)
            self.assertIn("Format tanggal", rules)


if __name__ == "__main__":
    unittest.main()
