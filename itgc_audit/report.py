"""Penyusunan laporan hasil pengujian ITGC."""

from __future__ import annotations

import csv
import html
import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .catalog import CATALOG, ControlSpec
from .checks import CheckResult
from .loader import EvidenceFile

RISK_ORDER = {"Tinggi": 0, "Sedang": 1, "Rendah": 2}
MONTHS = [
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
]


@dataclass
class Finding:
    spec: ControlSpec
    result: CheckResult
    risk: str
    condition: str
    criteria: list[str]


def risk_for(check_id: str, cfg: dict) -> str:
    """Menghasilkan level risiko dari risk_profiles dan matrix config."""
    profile = cfg["risk_profiles"][check_id]
    score = profile["likelihood"] * profile["impact"]
    matrix = cfg["risk_methodology"]["matrix"]
    try:
        return matrix[str(score)]
    except KeyError as exc:
        raise ValueError(
            f"Skor risiko {score} untuk {check_id} tidak memiliki mapping di risk_methodology.matrix"
        ) from exc


def validate_config(cfg: dict) -> None:
    """Validasi config di awal agar kesalahan konfigurasi menghasilkan pesan yang jelas."""
    required = [
        "entity_name",
        "dormant_days",
        "service_account_prefixes",
        "privileged_groups",
        "privileged_allowed_units",
        "sod_conflicts",
        "generic_account_patterns",
        "generic_description_keywords",
        "risk_methodology",
        "risk_profiles",
    ]
    missing = [key for key in required if key not in cfg]
    if missing:
        raise ValueError(f"Kunci wajib tidak ada di config: {', '.join(missing)}")
    days = cfg["dormant_days"]
    if not isinstance(days, int) or isinstance(days, bool) or days <= 0:
        raise ValueError("dormant_days harus berupa bilangan bulat positif")
    for key in (
        "service_account_prefixes",
        "privileged_groups",
        "privileged_allowed_units",
        "generic_account_patterns",
        "generic_description_keywords",
    ):
        if not isinstance(cfg[key], list) or not all(isinstance(x, str) for x in cfg[key]):
            raise ValueError(f"{key} harus berupa daftar teks")
    for rule in cfg["sod_conflicts"]:
        if not isinstance(rule, dict) or len(rule.get("groups", [])) < 2 or "description" not in rule:
            raise ValueError("setiap sod_conflicts harus memiliki minimal 2 groups dan description")
    for pattern in cfg["generic_account_patterns"]:
        try:
            re.compile(pattern)
        except re.error as exc:
            raise ValueError(f"generic_account_patterns tidak valid ({pattern!r}): {exc}") from exc
    if "matrix" not in cfg["risk_methodology"]:
        raise ValueError("risk_methodology.matrix tidak ada di config")
    for check_id in CATALOG:
        profile = cfg["risk_profiles"].get(check_id)
        if profile is None:
            raise ValueError(f"risk_profiles tidak memuat {check_id}")
        for key in ("likelihood", "impact"):
            if profile.get(key) not in (1, 2, 3):
                raise ValueError(f"risk_profiles.{check_id}.{key} harus bernilai 1, 2, atau 3")
        risk_for(check_id, cfg)  # memastikan skor memiliki mapping di matrix


def verify_count(result: CheckResult) -> int:
    return sum(1 for item in result.exceptions if item.verify_note)


def md_cell(value) -> str:
    """Escape karakter yang merusak sel tabel Markdown."""
    return str(value).replace("|", "\\|").replace("\n", " ")


def tanggal(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def build_findings(results: list[CheckResult], cfg: dict, as_of: date) -> list[Finding]:
    findings: list[Finding] = []
    for result in results:
        if result.passed:
            continue
        spec = CATALOG[result.check_id]
        risk = risk_for(result.check_id, cfg)
        n = len(result.exceptions)
        pct = n / result.population * 100 if result.population else 0
        pct_id = f"{pct:.1f}".replace(".", ",")
        condition = (
            f"Hasil pengujian atas {result.population} {result.population_desc} per {tanggal(as_of)} "
            f"menunjukkan {n} akun ({pct_id}%) tidak sesuai dengan pengendalian yang diharapkan: "
            f"{spec.objective[0].lower() + spec.objective[1:]}"
        )
        escalated = [item for item in result.exceptions if item.escalate]
        if result.check_id == "C-01" and escalated:
            condition += (
                f" Dari jumlah tersebut, {len(escalated)} akun memiliki LastLogonDate yang tercatat setelah "
                f"tanggal pegawai keluar ({', '.join(item.account for item in escalated)}). Kondisi ini merupakan "
                "indikasi yang perlu ditelusuri lebih lanjut dengan log autentikasi."
            )
        to_verify = [item.account for item in result.exceptions if item.verify_note]
        if to_verify:
            condition += (
                f" Sebanyak {len(to_verify)} pengecualian ({', '.join(to_verify)}) kemungkinan dipengaruhi isu "
                "kualitas data, sehingga perlu diverifikasi kepada entitas sebelum disimpulkan sebagai kelemahan "
                "pengendalian."
            )
        criteria = [item.format(**cfg) for item in spec.criteria]
        findings.append(Finding(spec, result, risk, condition, criteria))

    findings.sort(key=lambda finding: (RISK_ORDER[finding.risk], finding.spec.check_id))
    return findings


def render_markdown(
    results,
    findings,
    evidence,
    cfg,
    as_of: date,
    generated_at: datetime,
    quality_issues=None,
) -> str:
    total_exc = sum(len(result.exceptions) for result in results)
    out: list[str] = []
    w = out.append

    w("# Laporan Hasil Pengujian Pengendalian Akses Logis (ITGC)")
    w("")
    w(f"**Entitas:** {cfg['entity_name']}  ")
    w(f"**Posisi data:** {tanggal(as_of)}  ")
    w(f"**Tanggal pengujian:** {generated_at:%d-%m-%Y %H:%M}  ")
    w("")
    w("> Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.")
    w("")

    w("## 1. Ringkasan Hasil")
    w("")
    w(
        f"Dari {len(results)} pengendalian yang diuji, **{len(findings)} pengendalian** memiliki pengecualian "
        f"dengan total **{total_exc} pengecualian**."
    )
    w("")
    w("| ID | Pengendalian yang diuji | Risiko | Populasi | Pengecualian | Hasil |")
    w("|---|---|---|---:|---:|---|")
    for result in results:
        spec = CATALOG[result.check_id]
        risk = risk_for(result.check_id, cfg)
        status = "Memadai" if result.passed else "**Perlu perbaikan**"
        if verify_count(result):
            status += f" ({verify_count(result)} perlu verifikasi)"
        w(
            f"| {result.check_id} | {spec.objective} | {risk} | {result.population} | "
            f"{len(result.exceptions)} | {status} |"
        )
    w("")
    if quality_issues:
        total_verify = sum(verify_count(r) for r in results)
        w(
            f"> **Perhatian:** terdapat {len(quality_issues)} isu kualitas data pada data yang diterima "
            f"(lihat bagian 6). {total_verify} pengecualian ditandai *perlu verifikasi* karena kemungkinan "
            "dipengaruhi isu tersebut."
        )
        w("")

    w("## 2. Ruang Lingkup dan Metodologi")
    w("")
    w(
        "Pengujian dilakukan secara *data-driven* atas data ekspor yang diterima dari entitas, tanpa akses "
        "langsung ke sistem. Prosedur yang dilakukan:"
    )
    w("")
    w("1. Mencatat integritas file bukti menggunakan hash SHA-256 (register bukti di bawah).")
    w("2. Merekonsiliasi akun Active Directory dengan data pegawai dari bagian SDM berdasarkan EmployeeID.")
    w("3. Menguji keanggotaan grup terhadap daftar grup privileged dan matriks pemisahan tugas.")
    w("4. Menyusun pengecualian ke dalam kertas kerja dan merumuskan temuan.")
    w("")
    w("**Register bukti:**")
    w("")
    w("| File | Jumlah baris | Ukuran (byte) | SHA-256 |")
    w("|---|---:|---:|---|")
    for item in evidence:
        w(f"| {item.name} | {item.rows} | {item.size_bytes} | `{item.sha256}` |")
    w("")

    w("## 3. Matriks Prosedur Pengujian")
    w("")
    w("| ID | Tujuan | Populasi | Prosedur | Hasil yang diharapkan | Bukti utama |")
    w("|---|---|---|---|---|---|")
    for spec in CATALOG.values():
        w(
            f"| {spec.check_id} | {spec.objective} | {spec.population} | {spec.procedure.format(**cfg)} | "
            f"{spec.expected} | {spec.evidence} |"
        )
    w("")

    w("## 4. Dasar Penilaian Risiko")
    w("")
    w(
        "Penilaian risiko pada simulasi ini menggunakan Likelihood × Impact dengan skala 1–3. "
        "Mapping skor mengikuti konfigurasi. Skala ini merupakan metodologi simulasi portfolio, bukan "
        "pengganti penetapan risiko dalam pemeriksaan nyata."
    )
    w("")
    w("| ID | Likelihood | Impact | Skor | Risiko | Dasar penilaian |")
    w("|---|---:|---:|---:|---|---|")
    for cid, profile in cfg.get("risk_profiles", {}).items():
        score = profile["likelihood"] * profile["impact"]
        risk = risk_for(cid, cfg)
        w(
            f"| {cid} | {profile['likelihood']} | {profile['impact']} | {score} | {risk} | "
            f"{profile['rationale']} |"
        )
    w("")

    w("## 5. Temuan")
    w("")
    for index, finding in enumerate(findings, 1):
        spec = finding.spec
        w(f"### 5.{index} [{spec.check_id}] {spec.title}")
        w("")
        w(f"**Tingkat risiko:** {finding.risk}")
        w("")
        w("**Kondisi**")
        w("")
        w(finding.condition)
        w("")
        w("**Kriteria**")
        w("")
        for criterion in finding.criteria:
            w(f"- {criterion}")
        w("")
        w("**Sebab** *(dugaan, perlu dikonfirmasi kepada entitas)*")
        w("")
        for cause in spec.cause:
            w(f"- {cause}")
        w("")
        w("**Akibat**")
        w("")
        w(spec.effect)
        w("")
        w("**Rekomendasi**")
        w("")
        w("Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:")
        w("")
        for number, recommendation in enumerate(spec.recommendation, 1):
            w(f"{number}. {recommendation}")
        w("")
        w("**Traceability pengujian**")
        w("")
        w(f"- Bukti utama: {spec.evidence}")
        w(f"- Prosedur: {spec.procedure.format(**cfg)}")
        w(f"- Hasil yang diharapkan: {spec.expected}")
        w(f"- Exception yang dihasilkan: {len(finding.result.exceptions)}")
        w("")
        w("**Rincian pengecualian**")
        w("")
        w("| No | Akun | Nama | Unit | Keterangan |")
        w("|---:|---|---|---|---|")
        for number, exception in enumerate(finding.result.exceptions, 1):
            detail = md_cell(exception.detail)
            if exception.escalate:
                detail = f"**{detail}**"
            if exception.verify_note:
                detail += f"<br>⚠ *Perlu verifikasi: {md_cell(exception.verify_note)}*"
            w(
                f"| {number} | `{md_cell(exception.account)}` | {md_cell(exception.name)} | "
                f"{md_cell(exception.unit)} | {detail} |"
            )
        w("")

    w("## 6. Kualitas Data dan Integritas Bukti")
    w("")
    w(
        "Pemeriksaan integritas file dilakukan dengan SHA-256. Validasi struktur mencakup kolom wajib, "
        "kunci unik, format dan konsistensi tanggal, serta duplikasi membership."
    )
    if quality_issues:
        w("")
        w("**Isu kualitas data yang terdeteksi:**")
        w("")
        w("| Severity | Dataset | Rule | Detail |")
        w("|---|---|---|---|")
        for issue in quality_issues:
            w(f"| {issue.severity} | {issue.dataset} | {issue.rule} | {md_cell(issue.detail)} |")
    else:
        w("")
        w("Tidak ada isu kualitas data struktural yang terdeteksi pada dataset yang dianalisis.")
    w("")
    w(
        "Isu kualitas data yang bersifat kritis perlu diselesaikan atau dipertimbangkan dampaknya sebelum hasil "
        "analisis digunakan sebagai dasar kesimpulan."
    )
    w("")

    passed = [result for result in results if result.passed]
    w("## 7. Pengendalian Tanpa Pengecualian")
    w("")
    if passed:
        for result in passed:
            w(f"- [{result.check_id}] {CATALOG[result.check_id].objective}")
    else:
        w("Seluruh pengendalian yang diuji memiliki pengecualian.")
    w("")

    prefixes = ", ".join(cfg["service_account_prefixes"])
    w("## 8. Batasan Pengujian")
    w("")
    w("- Pengujian bergantung pada kelengkapan dan keakuratan data yang diserahkan entitas.")
    w("- Unsur *sebab* merupakan dugaan dan harus dikonfirmasi melalui permintaan keterangan.")
    w(
        f"- Service account (prefiks {prefixes}) dikecualikan dari uji akun pegawai dan perlu diuji tersendiri."
    )
    w(
        "- Pengujian tidak mencakup log aktivitas aplikasi; akun yang terindikasi digunakan setelah pegawai keluar perlu ditindaklanjuti dengan analisis log autentikasi."
    )
    return "\n".join(out) + "\n"


def render_html(
    results,
    findings,
    evidence,
    cfg,
    as_of: date,
    generated_at: datetime,
    quality_issues=None,
) -> str:
    def e(value) -> str:
        return html.escape(str(value))

    parts = [
        "<!doctype html><html lang='id'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>Laporan Hasil Pengujian ITGC</title>",
        "<style>body{font-family:Arial,sans-serif;margin:0;background:#f4f6f8;color:#1f2933}"
        ".page{max-width:1100px;margin:32px auto;background:#fff;padding:32px;border:1px solid #d8dee4}"
        "h1{font-size:26px;margin-top:0}h2{font-size:19px;margin-top:30px}h3{font-size:16px}"
        ".meta{color:#5b6573;font-size:13px}.note{padding:10px 12px;border-left:4px solid #7a8794;background:#f7f8fa;margin:18px 0}"
        ".kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:16px 0}.kpi{border:1px solid #d8dee4;padding:12px 14px}"
        ".kpi b{display:block;font-size:26px;line-height:1.2}.kpi span{font-size:12px;color:#667085;text-transform:uppercase;letter-spacing:.04em}"
        "table{width:100%;border-collapse:collapse;margin:8px 0 16px;font-size:13px}th,td{border:1px solid #d8dee4;padding:7px 8px;text-align:left;vertical-align:top}"
        "th{background:#f2f4f7;font-weight:600}td.num{text-align:right;font-variant-numeric:tabular-nums}"
        "code{font-family:Consolas,'Courier New',monospace;font-size:12px;word-break:break-all}.tag{display:inline-block;padding:1px 8px;font-size:12px;font-weight:600;border-radius:3px}"
        ".tag.Tinggi{color:#9b1c1c;background:#fde8e8}.tag.Sedang{color:#8a4b00;background:#fff4d6}.tag.Rendah{color:#1f5d3a;background:#e9f7ef}.tag.ok{color:#1f5d3a;background:#e9f7ef}"
        ".finding{border:1px solid #d8dee4;padding:4px 20px 12px;margin:16px 0;break-inside:avoid-page}.label{font-weight:600;margin:14px 0 4px}"
        ".label em{font-weight:400;color:#667085}tr.esc td{background:#fde8e8}tr.verify td{background:#fff4dc}.vnote{display:block;margin-top:4px;font-size:12.5px;color:#8a5a00}@media(max-width:700px){.page{padding:20px 16px;margin:0;border:0}.kpis{grid-template-columns:1fr 1fr}table{display:block;overflow-x:auto}}"
        "@media print{body{background:#fff}.page{border:0;margin:0;padding:0;max-width:none}}</style></head><body><div class='page'>",
        f"<h1>Laporan Hasil Pengujian Pengendalian Akses Logis (ITGC)</h1><p class='meta'>Entitas: <b>{e(cfg['entity_name'])}</b> &middot; Posisi data: <b>{e(tanggal(as_of))}</b> &middot; Diuji: {e(generated_at.strftime('%d-%m-%Y %H:%M'))}</p>",
        "<div class='note'>Dokumen ini adalah simulasi untuk keperluan portofolio. Seluruh data bersifat sintetis/fiktif.</div>",
    ]
    p = parts.append
    total_exc = sum(len(result.exceptions) for result in results)
    high = sum(1 for finding in findings if finding.risk == "Tinggi")

    p("<h2>1. Ringkasan Hasil</h2><div class='kpis'>")
    p(f"<div class='kpi'><span>Pengendalian diuji</span><b>{len(results)}</b></div>")
    p(f"<div class='kpi'><span>Perlu perbaikan</span><b>{len(findings)}</b></div>")
    p(f"<div class='kpi'><span>Risiko tinggi</span><b>{high}</b></div>")
    p(f"<div class='kpi'><span>Total pengecualian</span><b>{total_exc}</b></div></div>")
    p(
        "<table><tr><th>ID</th><th>Pengendalian yang diuji</th><th>Risiko</th><th>Populasi</th><th>Pengecualian</th><th>Hasil</th></tr>"
    )
    for result in results:
        spec = CATALOG[result.check_id]
        risk = risk_for(result.check_id, cfg)
        status = "<span class='tag ok'>Memadai</span>" if result.passed else "Perlu perbaikan"
        if verify_count(result):
            status += f" ({verify_count(result)} perlu verifikasi)"
        p(
            f"<tr><td>{result.check_id}</td><td>{e(spec.objective)}</td><td><span class='tag {e(risk)}'>{e(risk)}</span></td>"
            f"<td class='num'>{result.population}</td><td class='num'>{len(result.exceptions)}</td><td>{status}</td></tr>"
        )
    p("</table>")
    if quality_issues:
        total_verify = sum(verify_count(r) for r in results)
        p(
            f"<div class='note'><b>Perhatian:</b> terdapat {len(quality_issues)} isu kualitas data pada data yang "
            f"diterima (lihat bagian 6). {total_verify} pengecualian ditandai <i>perlu verifikasi</i> karena "
            "kemungkinan dipengaruhi isu tersebut.</div>"
        )

    p("<h2>2. Ruang Lingkup dan Metodologi</h2>")
    p(
        "<p>Pengujian dilakukan secara <i>data-driven</i> atas data ekspor yang diterima dari entitas, tanpa akses langsung ke sistem: "
        "mencatat integritas file bukti (SHA-256), merekonsiliasi akun Active Directory dengan data pegawai SDM, menguji keanggotaan grup terhadap daftar grup privileged dan matriks pemisahan tugas, lalu menyusun pengecualian ke dalam kertas kerja.</p>"
    )
    p(
        "<p class='label'>Register bukti</p><table><tr><th>File</th><th>Baris</th><th>Ukuran (byte)</th><th>SHA-256</th></tr>"
    )
    for item in evidence:
        p(
            f"<tr><td>{e(item.name)}</td><td class='num'>{item.rows}</td><td class='num'>{item.size_bytes}</td><td><code>{e(item.sha256)}</code></td></tr>"
        )
    p("</table>")

    p("<h2>3. Matriks Prosedur Pengujian</h2>")
    p(
        "<table><tr><th>ID</th><th>Tujuan</th><th>Populasi</th><th>Prosedur</th><th>Hasil yang diharapkan</th><th>Bukti utama</th></tr>"
    )
    for spec in CATALOG.values():
        p(
            f"<tr><td>{spec.check_id}</td><td>{e(spec.objective)}</td><td>{e(spec.population)}</td>"
            f"<td>{e(spec.procedure.format(**cfg))}</td><td>{e(spec.expected)}</td><td>{e(spec.evidence)}</td></tr>"
        )
    p("</table>")

    p("<h2>4. Dasar Penilaian Risiko</h2>")
    p(
        "<p>Penilaian risiko pada simulasi ini menggunakan Likelihood × Impact dengan skala 1–3. Mapping skor mengikuti konfigurasi. Skala ini merupakan metodologi simulasi portfolio.</p>"
    )
    p(
        "<table><tr><th>ID</th><th>Likelihood</th><th>Impact</th><th>Skor</th><th>Risiko</th><th>Dasar penilaian</th></tr>"
    )
    for cid, profile in cfg.get("risk_profiles", {}).items():
        score = profile["likelihood"] * profile["impact"]
        risk = risk_for(cid, cfg)
        p(
            f"<tr><td>{e(cid)}</td><td class='num'>{profile['likelihood']}</td><td class='num'>{profile['impact']}</td><td class='num'>{score}</td><td>{e(risk)}</td><td>{e(profile['rationale'])}</td></tr>"
        )
    p("</table>")

    p("<h2>5. Temuan</h2>")
    for index, finding in enumerate(findings, 1):
        spec = finding.spec
        p("<div class='finding'>")
        p(
            f"<h3>5.{index} [{e(spec.check_id)}] {e(spec.title)} <span class='tag {e(finding.risk)}'>Risiko {e(finding.risk)}</span></h3>"
        )
        p(f"<p class='label'>Kondisi</p><p>{e(finding.condition)}</p>")
        p(
            "<p class='label'>Kriteria</p><ul>"
            + "".join(f"<li>{e(c)}</li>" for c in finding.criteria)
            + "</ul>"
        )
        p(
            "<p class='label'>Sebab <em>(dugaan, perlu dikonfirmasi kepada entitas)</em></p><ul>"
            + "".join(f"<li>{e(c)}</li>" for c in spec.cause)
            + "</ul>"
        )
        p(f"<p class='label'>Akibat</p><p>{e(spec.effect)}</p>")
        p(
            "<p class='label'>Rekomendasi</p><p>Direkomendasikan kepada Kepala Entitas agar menginstruksikan unit terkait untuk:</p><ol>"
            + "".join(f"<li>{e(c)}</li>" for c in spec.recommendation)
            + "</ol>"
        )
        p(
            f"<p class='label'>Traceability pengujian</p><ul><li>Bukti utama: {e(spec.evidence)}</li>"
            f"<li>Prosedur: {e(spec.procedure.format(**cfg))}</li><li>Hasil yang diharapkan: {e(spec.expected)}</li>"
            f"<li>Exception yang dihasilkan: {len(finding.result.exceptions)}</li></ul>"
        )
        p(
            "<p class='label'>Rincian pengecualian</p><table><tr><th>No</th><th>Akun</th><th>Nama</th><th>Unit</th><th>Keterangan</th></tr>"
        )
        for number, exception in enumerate(finding.result.exceptions, 1):
            cls = (
                " class='esc'" if exception.escalate else (" class='verify'" if exception.verify_note else "")
            )
            note = (
                f"<span class='vnote'>⚠ Perlu verifikasi: {e(exception.verify_note)}</span>"
                if exception.verify_note
                else ""
            )
            p(
                f"<tr{cls}><td class='num'>{number}</td><td><code>{e(exception.account)}</code></td>"
                f"<td>{e(exception.name)}</td><td>{e(exception.unit)}</td><td>{e(exception.detail)}{note}</td></tr>"
            )
        p("</table></div>")

    p("<h2>6. Kualitas Data dan Integritas Bukti</h2>")
    p(
        "<p>Pemeriksaan integritas file dilakukan dengan SHA-256. Validasi struktur mencakup kolom wajib, kunci unik, format dan konsistensi tanggal, serta duplikasi membership.</p>"
    )
    if quality_issues:
        p("<table><tr><th>Severity</th><th>Dataset</th><th>Rule</th><th>Detail</th></tr>")
        for issue in quality_issues:
            p(
                f"<tr><td>{e(issue.severity)}</td><td>{e(issue.dataset)}</td><td>{e(issue.rule)}</td><td>{e(issue.detail)}</td></tr>"
            )
        p("</table>")
    else:
        p("<p>Tidak ada isu kualitas data struktural yang terdeteksi pada dataset yang dianalisis.</p>")
    p(
        "<p>Isu kualitas data yang bersifat kritis perlu diselesaikan atau dipertimbangkan dampaknya sebelum hasil analisis digunakan sebagai dasar kesimpulan.</p>"
    )

    passed = [result for result in results if result.passed]
    p("<h2>7. Pengendalian Tanpa Pengecualian</h2>")
    if passed:
        p("<ul>")
        for result in passed:
            p(f"<li>[{e(result.check_id)}] {e(CATALOG[result.check_id].objective)}</li>")
        p("</ul>")
    else:
        p("<p>Seluruh pengendalian yang diuji memiliki pengecualian.</p>")

    prefixes = ", ".join(cfg["service_account_prefixes"])
    p("<h2>8. Batasan Pengujian</h2><ul>")
    p("<li>Pengujian bergantung pada kelengkapan dan keakuratan data yang diserahkan entitas.</li>")
    p("<li>Unsur <i>sebab</i> merupakan dugaan dan harus dikonfirmasi melalui permintaan keterangan.</li>")
    p(
        f"<li>Service account (prefiks {e(prefixes)}) dikecualikan dari uji akun pegawai dan perlu diuji tersendiri.</li>"
    )
    p(
        "<li>Pengujian tidak mencakup log aktivitas aplikasi; akun yang terindikasi digunakan setelah pegawai keluar perlu ditindaklanjuti dengan analisis log autentikasi.</li></ul>"
    )
    p("</div></body></html>")
    return "".join(parts)


def write_working_paper(path: Path, results: list[CheckResult], cfg: dict) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "id_uji",
                "pengendalian",
                "risiko",
                "likelihood",
                "impact",
                "skor_risiko",
                "akun",
                "nama",
                "unit",
                "keterangan",
                "bukti_utama",
                "prosedur_pengujian",
                "hasil_diharapkan",
                "perlu_perhatian_khusus",
                "catatan_verifikasi_kualitas_data",
                "tanggapan_entitas",
                "status_tindak_lanjut",
            ]
        )
        for result in results:
            spec = CATALOG[result.check_id]
            profile = cfg["risk_profiles"][result.check_id]
            score = profile["likelihood"] * profile["impact"]
            risk = risk_for(result.check_id, cfg)
            for exception in result.exceptions:
                writer.writerow(
                    [
                        result.check_id,
                        spec.title,
                        risk,
                        profile["likelihood"],
                        profile["impact"],
                        score,
                        exception.account,
                        exception.name,
                        exception.unit,
                        exception.detail,
                        spec.evidence,
                        spec.procedure.format(**cfg),
                        spec.expected,
                        "Ya" if exception.escalate else "",
                        exception.verify_note,
                        "",
                        "Belum ditindaklanjuti",
                    ]
                )


def write_reports(
    out_dir: Path,
    results,
    evidence: list[EvidenceFile],
    cfg: dict,
    as_of: date,
    quality_issues=None,
) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now()
    findings = build_findings(results, cfg, as_of)
    paths = {
        "markdown": out_dir / "laporan_hasil_pengujian.md",
        "html": out_dir / "laporan_hasil_pengujian.html",
        "csv": out_dir / "kertas_kerja_pengecualian.csv",
    }
    paths["markdown"].write_text(
        render_markdown(results, findings, evidence, cfg, as_of, generated_at, quality_issues),
        encoding="utf-8",
    )
    paths["html"].write_text(
        render_html(results, findings, evidence, cfg, as_of, generated_at, quality_issues),
        encoding="utf-8",
    )
    write_working_paper(paths["csv"], results, cfg)
    return paths
