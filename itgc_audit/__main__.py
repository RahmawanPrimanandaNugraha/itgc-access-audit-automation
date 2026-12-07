"""
Menjalankan seluruh uji pengendalian akses dan menyusun laporan.

Contoh:
    python -m itgc_audit --data data --as-of 2026-11-30 --out output
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .catalog import CATALOG
from .checks import run_all
from .loader import load
from .report import validate_config, write_reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="itgc_audit", description="Uji pengendalian akses logis (ITGC)")
    parser.add_argument(
        "--data", default="data", help="Folder berisi hr_pegawai.csv, ad_users.csv, ad_group_members.csv"
    )
    parser.add_argument("--config", default="config/audit_config.json", help="File konfigurasi aturan uji")
    parser.add_argument("--as-of", default=date.today().isoformat(), help="Tanggal posisi data (YYYY-MM-DD)")
    parser.add_argument("--out", default="output", help="Folder keluaran laporan")
    args = parser.parse_args(argv)

    try:
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
        validate_config(cfg)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Konfigurasi tidak valid: {exc}", file=sys.stderr)
        return 2
    try:
        as_of = date.fromisoformat(args.as_of)
    except ValueError:
        print(f"Format --as-of tidak valid: {args.as_of!r} (gunakan YYYY-MM-DD)", file=sys.stderr)
        return 2

    try:
        data = load(args.data)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Gagal memuat data: {exc}", file=sys.stderr)
        return 2

    results = run_all(data, cfg, as_of)
    paths = write_reports(Path(args.out), results, data.evidence, cfg, as_of, data.quality_issues)

    print(f"Pengujian pengendalian akses - posisi {as_of}\n")
    for r in results:
        spec = CATALOG[r.check_id]
        mark = "OK " if r.passed else "!! "
        print(f"  {mark}{r.check_id}  {spec.title:<74} {len(r.exceptions):>3} / {r.population}")
    if data.quality_issues:
        print(f"\nIsu kualitas data: {len(data.quality_issues)}")
        for q in data.quality_issues:
            print(f"  [{q.severity}] {q.dataset} - {q.rule}: {q.detail}")
        flagged = [(r.check_id, x.account) for r in results for x in r.exceptions if x.verify_note]
        if flagged:
            print(
                f"  -> {len(flagged)} pengecualian perlu verifikasi: "
                + ", ".join(f"{cid}/{acc}" for cid, acc in flagged)
            )
    total = sum(len(r.exceptions) for r in results)
    print(f"\nTotal pengecualian: {total}")
    for kind, path in paths.items():
        print(f"  {kind:<9}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
