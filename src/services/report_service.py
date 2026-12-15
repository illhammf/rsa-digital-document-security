"""Ekspor hasil analisis batch: laporan PDF, data CSV, rekap kategori, dan ZIP.

Struktur laporan PDF:
  Ringkasan + cara membaca laporan
  1. Rekap per kategori (tabel, grafik, catatan per kategori)
  2. Rekap per format
  3. Detail per file (dikelompokkan per kategori, dengan subtotal)
  4. Rincian waktu per tahap (penjelasan tahap, grafik, tabel, porsi)
  5. Verifikasi integritas (khusus dekripsi)
  6. File yang ditolak atau gagal, beserta alasan dan arahannya
  7. Kesimpulan
  8. Penjelasan istilah
"""

import csv
import io
import unicodedata
import zipfile

from collections import defaultdict
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import HorizontalBarChart
from reportlab.graphics.charts.legends import Legend
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    CondPageBreak,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.services.analysis_service import (
    SHARED_STAGES,
    STAGE_DESCRIPTIONS,
    STAGE_EXPLANATIONS,
    build_conclusion,
    category_order,
    category_points,
    category_recap,
    failed_records,
    failure_guidance,
    format_recap,
    rejected_records,
    rejection_groups,
    status_label,
    successful_records,
    summarize,
    verdict,
)
from src.services.document_limits import (
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_MB,
    MAX_FILES_PER_CATEGORY,
    MAX_PACKAGE_SIZE_MB,
    format_duration,
    format_file_size,
    format_local_timestamp,
    format_throughput,
)


# Palet kategori (mode terang, tervalidasi CVD) untuk tahap proses
STAGE_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]

INK = colors.HexColor("#17233A")
MUTED = colors.HexColor("#4A5872")
BORDER = colors.HexColor("#D8DFEA")
BORDER_STRONG = colors.HexColor("#B9C4D6")
HEAD_FILL = colors.HexColor("#EEF2F8")
ZEBRA = colors.HexColor("#F8FAFD")
ACCENT = colors.HexColor("#1F56CC")
NOTE_FILL = colors.HexColor("#F3F6FC")
TONE_HEX = {
    "good": "#12753A",
    "warn": "#8A5800",
    "bad": "#B8232A",
    "info": "#1F56CC",
}
TONE_COLORS = {tone: colors.HexColor(value) for tone, value in TONE_HEX.items()}
STATUS_TONES = {"Berhasil": "good", "Gagal": "bad", "Ditolak": "warn"}
TONE_MARKS = {"good": "[OK]", "warn": "[!]", "bad": "[X]", "info": "-"}  # untuk teks polos

PAGE_WIDTH, PAGE_HEIGHT = landscape(A4)
MARGIN = 14 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN

GLOSSARY = [
    ("Enkripsi hibrida",
     "Gabungan AES dan RSA. AES cepat untuk mengenkripsi isi file berukuran besar, "
     "RSA aman untuk mengunci kunci AES. Aplikasi ini memakai keduanya."),
    ("AES-256-GCM",
     "Algoritma enkripsi simetris dengan kunci 256 bit. Mode GCM sekaligus membuat tag "
     "untuk mendeteksi perubahan data sekecil apa pun."),
    ("RSA-2048 OAEP-SHA256",
     "Algoritma kunci publik 2048 bit. Public Key mengunci kunci AES dan hanya Private Key "
     "pasangannya yang bisa membukanya. OAEP adalah padding acak yang membuat RSA aman."),
    ("SHA-256",
     "Fungsi hash yang menghasilkan sidik jari 64 karakter heksadesimal. Perubahan satu "
     "bit saja pada file menghasilkan hash yang sama sekali berbeda."),
    ("Tag GCM dan AAD",
     "Tag 16 byte hasil AES-GCM untuk memeriksa keaslian. AAD adalah header paket (nama "
     "file, ukuran, key ID, waktu) yang ikut diperiksa walaupun tidak dienkripsi."),
    ("Base64",
     "Cara menulis data biner sebagai teks agar bisa disimpan di JSON. Ukurannya naik "
     "sekitar 33%."),
    ("Paket .rsadoc",
     "File JSON hasil enkripsi aplikasi ini. Berisi header, kunci AES terenkripsi RSA, "
     "nonce, ciphertext, tag, dan hash SHA-256 asli yang terenkripsi."),
    ("Buka Private Key (KDF)",
     "Private Key disimpan terenkripsi dengan password. Membukanya memakai derivasi kunci "
     "yang sengaja lambat agar tahan tebakan password. Dilakukan sekali per batch."),
    ("Throughput",
     "Ukuran data dokumen dibagi waktu proses, dalam MB per detik. Semakin besar, "
     "semakin cepat."),
    ("ms (milidetik)", "Seperseribu detik: 1000 ms = 1 detik."),
]


# =========================================================
# HELPERS
# =========================================================

_ASCII_MAP = str.maketrans(
    {
        "–": "-", "—": "-", "−": "-", "±": "+-",
        "…": "...", "×": "x", "→": "->", "•": "-",
        "‘": "'", "’": "'", "“": '"', "”": '"',
        "·": "-", "✓": "v", "✕": "x",
    }
)


def _text(value) -> str:
    """Helvetica hanya mendukung ASCII: normalisasi karakter lain."""
    normalized = unicodedata.normalize("NFKD", str(value).translate(_ASCII_MAP))
    return normalized.encode("ascii", "replace").decode("ascii")


def _safe(value) -> str:
    return escape(_text(value))


def _p(value, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_safe(value).replace("\n", "<br/>"), style)


def _pm(markup: str, style: ParagraphStyle) -> Paragraph:
    """Paragraf dengan markup ReportLab. Data dinamis harus lewat _safe()."""
    return Paragraph(markup, style)


def _ms(seconds) -> str:
    if not isinstance(seconds, (int, float)):
        return "-"
    return f"{seconds * 1000:.2f}"


def _size(value) -> str:
    return format_file_size(value) if isinstance(value, int) else "-"


def _time(value) -> str:
    return format_local_timestamp(value, precision="milliseconds") if value else "-"


def _index(record: dict) -> str:
    index = record.get("index")
    return f"{index:02d}" if isinstance(index, int) else "-"


def _status(record: dict) -> str:
    return status_label(record)


def _operation_slug(result: dict) -> str:
    return "enkripsi" if result.get("operation") == "encrypt" else "dekripsi"


def _is_encrypt(result: dict) -> bool:
    return result.get("operation") == "encrypt"


def _size_labels(result: dict) -> tuple[str, str]:
    return (
        ("Ukuran awal", "Ukuran .rsadoc")
        if _is_encrypt(result)
        else ("Ukuran .rsadoc", "Ukuran hasil")
    )


def _stage_color(result: dict, name: str) -> colors.Color:
    names = list(result.get("stage_labels", {}))
    position = names.index(name) if name in names else 0
    return colors.HexColor(STAGE_COLORS[position % len(STAGE_COLORS)])


def _formats_text(counter) -> str:
    return ", ".join(f"{name} {count}" for name, count in sorted(counter.items()))


def report_basename(result: dict) -> str:
    safe_id = "".join(
        char for char in str(result.get("batch_id", "batch"))
        if char.isalnum() or char in "-_"
    )[:40] or "batch"
    return f"{_operation_slug(result)}_{safe_id}"


def _styles() -> dict:
    base = ParagraphStyle(
        "Base", fontName="Helvetica", fontSize=8.5, leading=11.5, textColor=INK,
    )
    return {
        "title": ParagraphStyle(
            "Title", parent=base, fontName="Helvetica-Bold", fontSize=19, leading=23,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle", parent=base, fontSize=9, leading=12, textColor=MUTED,
        ),
        "meta": ParagraphStyle("Meta", parent=base, fontSize=7.8, leading=10.5),
        "h2": ParagraphStyle(
            "H2", parent=base, fontName="Helvetica-Bold", fontSize=12.5, leading=16,
            spaceBefore=2, spaceAfter=2,
        ),
        "h3": ParagraphStyle(
            "H3", parent=base, fontName="Helvetica-Bold", fontSize=9.5, leading=12.5,
            spaceBefore=2, spaceAfter=1,
        ),
        "body": base,
        "caption": ParagraphStyle(
            "Caption", parent=base, fontSize=7.8, leading=10.5, textColor=MUTED,
        ),
        "verdict": ParagraphStyle(
            "Verdict", parent=base, fontName="Helvetica-Bold", fontSize=11.5, leading=14.5,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel", parent=base, fontSize=6.8, leading=8.5, textColor=MUTED,
        ),
        "kpi_value": ParagraphStyle(
            "KpiValue", parent=base, fontName="Helvetica-Bold", fontSize=11, leading=13.5,
        ),
        "th": ParagraphStyle(
            "TableHead", parent=base, fontName="Helvetica-Bold", fontSize=7, leading=8.6,
        ),
        "td": ParagraphStyle("TableCell", parent=base, fontSize=7, leading=8.8),
        "td_bold": ParagraphStyle(
            "TableCellBold", parent=base, fontName="Helvetica-Bold", fontSize=7, leading=8.8,
        ),
        "mono": ParagraphStyle(
            "Mono", parent=base, fontName="Courier", fontSize=6, leading=7.4,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base, fontSize=8.5, leading=11.5, leftIndent=12,
            firstLineIndent=-12, spaceAfter=2.5,
        ),
        "note": ParagraphStyle("Note", parent=base, fontSize=8, leading=11),
    }


def _bullet(text: str, styles: dict, tone: str = "info") -> Paragraph:
    return _pm(
        f'<font color="{TONE_HEX[tone]}" size="11">&#8226;</font>&nbsp;&nbsp;{_safe(text)}',
        styles["bullet"],
    )


def _status_cell(record: dict, styles: dict) -> Paragraph:
    label = _status(record)
    return _pm(
        f'<font color="{TONE_HEX[STATUS_TONES[label]]}"><b>{label}</b></font>',
        styles["td"],
    )


def _data_table(
    header: list,
    rows: list,
    widths: list,
    styles: dict,
    total_rows: int = 0,
) -> Table:
    """Tabel standar laporan. total_rows = jumlah baris subtotal di bagian bawah."""
    data = [[_p(item, styles["th"]) for item in header]]
    data.extend(rows)
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), HEAD_FILL),
        ("LINEBELOW", (0, 0), (-1, 0), 0.8, BORDER_STRONG),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 1), (-1, -1), 0.4, BORDER),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1 - total_rows), [colors.white, ZEBRA]),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]
    if total_rows:
        commands += [
            ("BACKGROUND", (0, -total_rows), (-1, -1), HEAD_FILL),
            ("LINEABOVE", (0, -total_rows), (-1, -total_rows), 0.8, BORDER_STRONG),
        ]
    table.setStyle(TableStyle(commands))
    return table


def _note_box(paragraphs: list, styles: dict, width: float = CONTENT_WIDTH) -> Table:
    table = Table([[paragraphs]], colWidths=[width], hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NOTE_FILL),
                ("LINEBEFORE", (0, 0), (0, -1), 2.5, ACCENT),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _section(number: int, title: str, intro: str | None, styles: dict) -> list:
    """Judul bagian + paragraf penjelas, dijaga agar tidak terpisah dari isinya."""
    parts = [
        CondPageBreak(45 * mm),
        Spacer(1, 5 * mm),
        _p(f"{number}. {title}", styles["h2"]),
    ]
    if intro:
        parts += [_p(intro, styles["caption"]), Spacer(1, 2 * mm)]
    return parts


# =========================================================
# BAGIAN ATAS: JUDUL, STATUS, ANGKA UTAMA, CARA MEMBACA
# =========================================================

def _header_block(result: dict, styles: dict) -> list:
    operation = result.get("operation_label", "Proses")
    generated = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    key_ids = sorted(
        {r.get("key_id") for r in result.get("records", []) if r.get("key_id")}
    )
    meta = [
        ("Batch ID", result.get("batch_id", "-")),
        ("Batch dimulai", _time(result.get("started_at"))),
        ("Batch selesai", _time(result.get("finished_at"))),
        ("Laporan dibuat", f"{generated} (waktu lokal)"),
        ("RSA Key", ", ".join(key_ids) or "-"),
        ("Algoritma", "AES-256-GCM + RSA-2048 OAEP-SHA256"),
    ]
    cells = [
        _pm(f'<font color="#4A5872">{_safe(label)}</font><br/><b>{_safe(value)}</b>', styles["meta"])
        for label, value in meta
    ]
    meta_table = Table(
        [cells[0:3], cells[3:6]],
        colWidths=[CONTENT_WIDTH / 3] * 3,
        hAlign="LEFT",
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    rule = Table([[""]], colWidths=[CONTENT_WIDTH], rowHeights=[2])
    rule.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 1.6, ACCENT)]))
    return [
        _p(f"Laporan {operation} Batch", styles["title"]),
        _p(
            "RSA Digital Document Security, laporan analisis hasil proses "
            f"{operation.lower()} beberapa file sekaligus.",
            styles["subtitle"],
        ),
        Spacer(1, 3 * mm),
        rule,
        Spacer(1, 1 * mm),
        meta_table,
    ]


def _verdict_block(result: dict, summary: dict, styles: dict) -> Table:
    head = verdict(result, summary)
    table = Table(
        [[[_p(head["title"], styles["verdict"]), _p(head["detail"], styles["body"])]]],
        colWidths=[CONTENT_WIDTH],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), ZEBRA),
                ("LINEBEFORE", (0, 0), (0, -1), 4, TONE_COLORS[head["tone"]]),
                ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return table


def _kpi_block(result: dict, summary: dict, styles: dict) -> Table:
    before, after = _size_labels(result)
    items = [
        ("Jumlah file", str(summary["total_files"])),
        ("Berhasil", str(summary["succeeded"])),
        ("Gagal", str(summary["failed"])),
        ("Ditolak", str(summary["rejected"])),
        (f"Total {before.lower()}", format_file_size(summary["total_input_bytes"])),
        (f"Total {after.lower()}", format_file_size(summary["total_output_bytes"])),
        ("Total waktu proses", format_duration(summary["processing_seconds"])),
        ("Rata-rata per file", format_duration(summary["average_seconds"])),
        (
            "Throughput",
            format_throughput(summary["original_bytes"], summary["processing_seconds"]),
        ),
    ]
    width = CONTENT_WIDTH / len(items)
    cells = [
        [_p(label, styles["kpi_label"]), _p(value, styles["kpi_value"])]
        for label, value in items
    ]
    table = Table([cells], colWidths=[width] * len(items))
    table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
                ("LINEAFTER", (0, 0), (-2, -1), 0.4, BORDER),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _reading_guide(result: dict, styles: dict) -> Table:
    operation = result.get("operation_label", "proses").lower()
    size_limit = (
        f"{MAX_FILE_SIZE_MB} MB per file"
        if _is_encrypt(result)
        else f"{MAX_PACKAGE_SIZE_MB} MB per paket .rsadoc"
    )
    lines = [
        "Mulai dari bagian 1 (Rekap per kategori) untuk gambaran besar: berapa file "
        "Dokumen, Gambar, Audio, dan Video yang diproses, berapa lama, dan seberapa cepat.",
        f"Waktu yang diukur adalah waktu proses {operation} di aplikasi, bukan lama "
        "transfer upload di jaringan. Satuan ms = milidetik (1000 ms = 1 detik).",
        "Throughput = ukuran data dokumen dibagi waktu proses. Semakin besar angkanya, "
        "semakin cepat prosesnya.",
        "Status Berhasil = file selesai diproses. Gagal = terjadi kesalahan saat diproses. "
        "Ditolak = file tidak diproses karena melanggar batas aplikasi. Alasan dan "
        "arahannya ada di bagian File yang ditolak atau gagal.",
        f"Batas satu batch: maksimal {MAX_FILES_PER_CATEGORY} file per kategori (total "
        f"{MAX_BATCH_FILES} file) dan {size_limit}.",
    ]
    return _note_box(
        [_p("Cara membaca laporan ini", styles["h3"])]
        + [_bullet(line, styles) for line in lines],
        styles,
    )


# =========================================================
# 1. REKAP PER KATEGORI
# =========================================================

def _recap_table(result: dict, recap: dict, styles: dict) -> Table:
    stage_labels = result.get("stage_labels", {})
    before, after = _size_labels(result)
    is_decrypt = not _is_encrypt(result)
    header = [
        "Kategori", "File", "Berhasil", "Gagal", "Ditolak", "Format",
        before, after, "Total waktu", "Rata-rata per file", "Throughput",
    ]
    widths = [20, 11, 15, 12, 14, 50, 21, 21, 19, 22, 21, 43]
    if is_decrypt:
        header.append("Hash cocok")
        widths = [20, 10, 14, 11, 13, 38, 20, 20, 19, 21, 20, 17, 46]
    header.append("Tahap terberat")

    def row_cells(row: dict, bold: bool = False) -> list:
        style = styles["td_bold"] if bold else styles["td"]
        dominant = row["dominant_stage"]
        cells = [
            _p(row["category"], style),
            _p(row["total"], style),
            _p(row["succeeded"], style),
            _p(row["failed"], style),
            _p(row["rejected"], style),
            # Baris Total cukup menyebut jumlah format; rinciannya ada di bagian 2.
            _p(
                (f"{len(row['formats'])} format" if bold else _formats_text(row["formats"]))
                if row["formats"] else "-",
                style,
            ),
            _p(format_file_size(row["input_bytes"]) if row["succeeded"] else "-", style),
            _p(format_file_size(row["output_bytes"]) if row["succeeded"] else "-", style),
            _p(format_duration(row["processing_seconds"]) if row["succeeded"] else "-", style),
            _p(format_duration(row["average_seconds"]) if row["succeeded"] else "-", style),
            _p(
                format_throughput(row["original_bytes"], row["processing_seconds"])
                if row["succeeded"] else "-",
                style,
            ),
        ]
        if is_decrypt:
            cells.append(_p(f"{row['integrity_verified']}/{row['succeeded']}", style))
        cells.append(
            _p(
                f"{stage_labels.get(dominant, dominant)} ({row['dominant_share'] * 100:.0f}%)"
                if dominant else "-",
                style,
            )
        )
        return cells

    rows = [row_cells(row) for row in recap["rows"]]
    rows.append(row_cells(recap["total"], bold=True))
    return _data_table(header, rows, [w * mm for w in widths], styles, total_rows=1)


def _category_chart(result: dict, recap: dict) -> Drawing | None:
    rows = [row for row in recap["rows"] if row["succeeded"]]
    stage_labels = result.get("stage_labels", {})
    names = [name for name in stage_labels if name not in SHARED_STAGES]
    if not rows or not names:
        return None

    ordered = list(reversed(rows))  # kategori pertama digambar paling atas
    totals = [row["processing_seconds"] * 1000 for row in ordered]
    max_total = max(totals) or 1.0
    row_height = 22
    label_width = 70
    width = CONTENT_WIDTH
    height = row_height * len(ordered) + 60
    drawing = Drawing(width, height)

    chart = HorizontalBarChart()
    chart.x = label_width
    chart.y = 24
    chart.width = width - label_width - 80
    chart.height = row_height * len(ordered)
    chart.data = [
        [row["stage_totals"].get(name, 0.0) * 1000 for row in ordered] for name in names
    ]
    chart.categoryAxis.style = "stacked"
    chart.categoryAxis.categoryNames = [_text(row["category"]) for row in ordered]
    _style_axes(chart)
    chart.categoryAxis.labels.fontSize = 8
    chart.valueAxis.valueMax = max_total * 1.15
    chart.barWidth = 12
    chart.groupSpacing = 10
    for position, name in enumerate(names):
        chart.bars[position].fillColor = _stage_color(result, name)
    drawing.add(chart)

    step = chart.height / len(ordered)
    for position, (row, total) in enumerate(zip(ordered, totals)):
        x = chart.x + total / chart.valueAxis.valueMax * chart.width + 4
        y = chart.y + step * position + step / 2 - 3
        drawing.add(
            String(
                x, y, _text(f"{total:.2f} ms ({row['succeeded']} file)"),
                fontName="Helvetica", fontSize=7, fillColor=INK,
            )
        )
    drawing.add(
        String(
            chart.x + chart.width / 2, 4, "Total waktu proses per kategori (ms)",
            fontName="Helvetica", fontSize=7, fillColor=MUTED, textAnchor="middle",
        )
    )
    drawing.add(_legend(result, names, height - 6))
    return drawing


def _category_notes(result: dict, recap: dict, styles: dict) -> list:
    stage_labels = result.get("stage_labels", {})
    is_encrypt = _is_encrypt(result)
    notes = []
    for row in recap["rows"]:
        parts = [f"{row['category']}: {row['succeeded']} dari {row['total']} file berhasil"]
        if row["succeeded"]:
            parts[0] += f" ({format_file_size(int(row['original_bytes']))} data dokumen)"
            parts.append(
                f"total {format_duration(row['processing_seconds'])}, rata-rata "
                f"{format_duration(row['average_seconds'])} per file, throughput "
                f"{format_throughput(row['original_bytes'], row['processing_seconds'])}"
            )
            dominant = row["dominant_stage"]
            if dominant:
                parts.append(
                    f"tahap terberat {stage_labels.get(dominant, dominant)} "
                    f"({row['dominant_share'] * 100:.0f}%)"
                )
            fastest, slowest = row["fastest"], row["slowest"]
            if fastest and slowest and fastest is not slowest:
                parts.append(f"tercepat {fastest['filename']}, terlama {slowest['filename']}")
            if row["size_change_pct"] is not None:
                change = row["size_change_pct"]
                parts.append(
                    f"ukuran paket {change:+.1f}% dari aslinya"
                    if is_encrypt
                    else f"ukuran hasil {change:+.1f}% dari paket"
                )
        problems = []
        if row["failed"]:
            problems.append(f"{row['failed']} gagal")
        if row["rejected"]:
            problems.append(f"{row['rejected']} ditolak")
        text = "; ".join(parts) + "."
        if problems:
            text += f" Tidak berhasil: {' dan '.join(problems)} (lihat bagian File yang ditolak atau gagal)."
        tone = "good" if row["succeeded"] == row["total"] else ("warn" if row["succeeded"] else "bad")
        notes.append(_bullet(text, styles, tone))

    comparison = category_points(result, recap)[1:]
    notes += [_bullet(point["text"], styles, point["tone"]) for point in comparison]
    if recap["shared_seconds"]:
        notes.append(
            _bullet(
                f"Buka Private Key ({format_duration(recap['shared_seconds'])}) terjadi "
                "sekali per RSA Key untuk seluruh batch, sehingga tidak dimasukkan ke "
                "waktu per kategori. Waktunya tetap tercatat di rincian per tahap.",
                styles,
            )
        )
    return notes


# =========================================================
# 2. REKAP PER FORMAT
# =========================================================

def _format_table(result: dict, styles: dict) -> Table:
    size_label = "Total ukuran awal" if _is_encrypt(result) else "Total ukuran hasil"
    header = ["Format", "Kategori", "File", "Berhasil", size_label, "Total waktu", "Rata-rata per file"]
    rows = [
        [
            _p(row["format"], styles["td_bold"]),
            _p(row["category"], styles["td"]),
            _p(row["total"], styles["td"]),
            _p(row["succeeded"], styles["td"]),
            _p(format_file_size(row["original_bytes"]) if row["succeeded"] else "-", styles["td"]),
            _p(format_duration(row["processing_seconds"]) if row["succeeded"] else "-", styles["td"]),
            _p(format_duration(row["average_seconds"]) if row["succeeded"] else "-", styles["td"]),
        ]
        for row in format_recap(result)
    ]
    return _data_table(header, rows, [w * mm for w in (22, 26, 16, 18, 32, 28, 30)], styles)


# =========================================================
# 3. DETAIL PER FILE
# =========================================================

def _records_by_category(result: dict) -> dict[str, list[dict]]:
    groups = defaultdict(list)
    for record in result.get("records", []):
        groups[record.get("category") or "Lainnya"].append(record)
    return {name: groups[name] for name in category_order(groups)}


def _detail_table(result: dict, category: str, records: list[dict], styles: dict) -> Table:
    before, after = _size_labels(result)
    header = [
        "No", "Nama file", "Format", before, after,
        "Waktu upload", "Mulai proses", "Selesai proses", "Durasi", "Status",
    ]
    rows = []
    for record in records:
        processed = record.get("status") != "rejected"
        rows.append(
            [
                _p(_index(record), styles["td"]),
                _p(record.get("filename", "-"), styles["td"]),
                _p(record.get("format", "-"), styles["td"]),
                _p(_size(record.get("input_size_bytes")), styles["td"]),
                _p(_size(record.get("output_size_bytes")), styles["td"]),
                _p(_time(record.get("uploaded_at")), styles["td"]),
                _p(_time(record.get("started_at")) if processed else "-", styles["td"]),
                _p(_time(record.get("finished_at")) if processed else "-", styles["td"]),
                _p(format_duration(record.get("duration_seconds")) if processed else "-", styles["td"]),
                _status_cell(record, styles),
            ]
        )
    ok = [r for r in records if r.get("status") == "success"]
    rows.append(
        [
            _p("", styles["td_bold"]),
            _p(f"Subtotal {category}", styles["td_bold"]),
            _p("", styles["td_bold"]),
            _p(format_file_size(sum(r.get("input_size_bytes") or 0 for r in ok)), styles["td_bold"]),
            _p(format_file_size(sum(r.get("output_size_bytes") or 0 for r in ok)), styles["td_bold"]),
            _p("", styles["td_bold"]),
            _p("", styles["td_bold"]),
            _p("", styles["td_bold"]),
            _p(format_duration(sum(r.get("duration_seconds") or 0 for r in ok)), styles["td_bold"]),
            _p(f"{len(ok)}/{len(records)} berhasil", styles["td_bold"]),
        ]
    )
    widths = [9, 62, 14, 22, 22, 33, 33, 33, 19, 22]
    return _data_table(header, rows, [w * mm for w in widths], styles, total_rows=1)


# =========================================================
# 4. RINCIAN WAKTU PER TAHAP
# =========================================================

def _stage_explanation_table(result: dict, styles: dict) -> Table:
    stage_labels = result.get("stage_labels", {})
    rows = [
        [
            _p(f"{position}. {label}", styles["td_bold"]),
            _p(STAGE_DESCRIPTIONS.get(name, "-"), styles["td"]),
            _p(STAGE_EXPLANATIONS.get(name, "-"), styles["td"]),
        ]
        for position, (name, label) in enumerate(stage_labels.items(), start=1)
    ]
    return _data_table(
        ["Tahap", "Yang dikerjakan", "Yang memengaruhi lamanya"],
        rows,
        [58 * mm, 100 * mm, 111 * mm],
        styles,
    )


def _style_axes(chart: HorizontalBarChart):
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 6.5
    chart.categoryAxis.labels.fillColor = INK
    chart.categoryAxis.strokeColor = colors.HexColor("#C2C2C2")
    chart.categoryAxis.tickLeft = 0
    chart.valueAxis.valueMin = 0
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 6.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.strokeColor = colors.HexColor("#C2C2C2")
    chart.valueAxis.visibleGrid = 1
    chart.valueAxis.gridStrokeColor = colors.HexColor("#E7E7E7")
    chart.valueAxis.gridStrokeWidth = 0.5
    chart.bars.strokeColor = colors.white
    chart.bars.strokeWidth = 1


def _legend(result: dict, names: list[str], y: float) -> Legend:
    stage_labels = result.get("stage_labels", {})
    legend = Legend()
    legend.x = 0
    legend.y = y
    legend.alignment = "right"
    legend.columnMaximum = 1
    legend.deltax = 0
    legend.variColumn = 1  # lebar kolom mengikuti panjang label
    legend.autoXPadding = 14
    legend.dx = 7
    legend.dy = 7
    legend.fontName = "Helvetica"
    legend.fontSize = 7
    legend.strokeWidth = 0
    legend.colorNamePairs = [
        (_stage_color(result, name), _text(stage_labels[name])) for name in names
    ]
    return legend


def _stage_chart(result: dict, records: list[dict]) -> Drawing | None:
    stage_labels = result.get("stage_labels", {})
    if not records or not stage_labels:
        return None

    names = list(stage_labels)
    # HorizontalBarChart menggambar kategori pertama di bawah: balik urutan
    ordered = list(reversed(records))
    totals = [sum((r.get("stages") or {}).get(n, 0) for n in names) * 1000 for r in ordered]
    max_total = max(totals) or 1.0

    row_height = 16
    plot_height = row_height * len(ordered)
    label_width = 150
    width = CONTENT_WIDTH
    height = plot_height + 62
    drawing = Drawing(width, height)

    chart = HorizontalBarChart()
    chart.x = label_width
    chart.y = 24
    chart.width = width - label_width - 70
    chart.height = plot_height
    chart.data = [
        [(r.get("stages") or {}).get(name, 0) * 1000 for r in ordered]
        for name in names
    ]
    chart.categoryAxis.style = "stacked"
    chart.categoryAxis.categoryNames = [
        _text(f"{r['index']:02d}. {r['filename']}")[:34] for r in ordered
    ]
    _style_axes(chart)
    chart.valueAxis.valueMax = max_total * 1.12
    chart.barWidth = 9
    chart.groupSpacing = 7
    for position, name in enumerate(names):
        chart.bars[position].fillColor = _stage_color(result, name)
    drawing.add(chart)

    step = chart.height / len(ordered)
    for position, total in enumerate(totals):
        x = chart.x + total / chart.valueAxis.valueMax * chart.width + 4
        y = chart.y + step * position + step / 2 - 2.5
        drawing.add(
            String(x, y, f"{total:.2f} ms", fontName="Helvetica", fontSize=6.5, fillColor=INK)
        )

    drawing.add(
        String(
            chart.x + chart.width / 2, 4, "Durasi (ms)",
            fontName="Helvetica", fontSize=7, fillColor=MUTED, textAnchor="middle",
        )
    )
    drawing.add(_legend(result, names, height - 6))
    return drawing


def _stage_table(result: dict, styles: dict) -> Table:
    stage_labels = result.get("stage_labels", {})
    header = (
        ["No", "Nama file", "Kategori"]
        + [f"{label} (ms)" for label in stage_labels.values()]
        + ["Total (ms)"]
    )
    rows = []
    for record in successful_records(result):
        stages = record.get("stages") or {}
        rows.append(
            [
                _p(_index(record), styles["td"]),
                _p(record["filename"], styles["td"]),
                _p(record.get("category", "-"), styles["td"]),
            ]
            + [_p(_ms(stages.get(name)), styles["td"]) for name in stage_labels]
            + [_p(_ms(record.get("duration_seconds")), styles["td_bold"])]
        )
    fixed = 9 * mm + 58 * mm + 20 * mm + 22 * mm
    stage_width = (CONTENT_WIDTH - fixed) / max(len(stage_labels), 1)
    widths = [9 * mm, 58 * mm, 20 * mm] + [stage_width] * len(stage_labels) + [22 * mm]
    return _data_table(header, rows, widths, styles)


def _stage_share_table(result: dict, summary: dict, styles: dict) -> Table:
    stage_labels = result.get("stage_labels", {})
    header = ["Tahap", "Total waktu", "Porsi"]
    rows = [
        [
            _p(label, styles["td"]),
            _p(format_duration(summary["stage_totals"].get(name, 0)), styles["td"]),
            _p(f"{summary['stage_shares'].get(name, 0) * 100:.1f}%", styles["td"]),
        ]
        for name, label in stage_labels.items()
    ]
    return _data_table(header, rows, [70 * mm, 30 * mm, 20 * mm], styles)


# =========================================================
# 5. VERIFIKASI INTEGRITAS
# =========================================================

def _integrity_table(result: dict, styles: dict) -> Table:
    header = [
        "No", "Nama file", "Versi", "Dienkripsi pada", "Tag AES-GCM",
        "SHA-256 hasil dekripsi", "Hash = asli", "Durasi enkripsi", "Durasi dekripsi",
    ]
    rows = []
    for record in successful_records(result):
        sha = record.get("sha256") or ""
        sha_text = f"{sha[:32]}\n{sha[32:]}" if sha else "-"
        verified = record.get("integrity") == "verified"
        rows.append(
            [
                _p(_index(record), styles["td"]),
                _p(record["filename"], styles["td"]),
                _p(f"v{record.get('package_version', '-')}", styles["td"]),
                _p(_time(record.get("encrypted_at")), styles["td"]),
                _p("Valid", styles["td"]),
                _p(sha_text, styles["mono"]),
                _p("Cocok" if verified else "Tidak tersedia (v1)", styles["td"]),
                _p(format_duration(record.get("encryption_duration_seconds")), styles["td"]),
                _p(format_duration(record.get("duration_seconds")), styles["td"]),
            ]
        )
    widths = [9, 52, 11, 32, 20, 66, 26, 24, 24]
    return _data_table(header, rows, [w * mm for w in widths], styles)


# =========================================================
# 6. FILE YANG DITOLAK ATAU GAGAL
# =========================================================

def _rejection_blocks(result: dict, styles: dict) -> list[list]:
    """Satu blok per jenis penolakan: daftar file + alasan + arahan."""
    by_title = defaultdict(list)
    for record in rejected_records(result):
        by_title[(record.get("rejection") or {}).get("title")].append(record)
    blocks = []
    for group in rejection_groups(result):
        rows = [
            [
                _p(_index(record), styles["td"]),
                _p(record.get("filename") or record.get("source_name") or "-", styles["td"]),
                _p(record.get("category", "-"), styles["td"]),
                _p(_size(record.get("input_size_bytes")), styles["td"]),
                _p(record["rejection"].get("reason", "-"), styles["td"]),
            ]
            for record in by_title[group["title"]]
        ]
        guidance = [_bullet(step, styles) for step in group["guidance"]]
        blocks.append(
            [
                Spacer(1, 2 * mm),
                _p(f"Ditolak: {group['title']} ({len(group['files'])} file)", styles["h3"]),
                _data_table(
                    ["No", "Nama file", "Kategori", "Ukuran", "Keterangan"],
                    rows,
                    [9 * mm, 80 * mm, 26 * mm, 24 * mm, 130 * mm],
                    styles,
                ),
                Spacer(1, 2 * mm),
                _note_box(
                    [
                        _pm(f"<b>Kenapa ditolak:</b> {_safe(group['why'])}", styles["note"]),
                        Spacer(1, 1.5 * mm),
                        _pm("<b>Yang bisa dilakukan:</b>", styles["note"]),
                        *guidance,
                    ],
                    styles,
                ),
            ]
        )
    return blocks


def _failure_table(result: dict, styles: dict) -> Table:
    rows = [
        [
            _p(_index(record), styles["td"]),
            _p(record.get("source_name") or record.get("filename", "-"), styles["td"]),
            _p(record.get("category", "-"), styles["td"]),
            _p(record.get("error") or "-", styles["td"]),
            _p(failure_guidance(record.get("error")), styles["td"]),
        ]
        for record in failed_records(result)
    ]
    return _data_table(
        ["No", "File", "Kategori", "Alasan gagal", "Arahan"],
        rows,
        [9 * mm, 62 * mm, 24 * mm, 87 * mm, 87 * mm],
        styles,
    )


def _glossary_table(styles: dict) -> Table:
    rows = [
        [_p(term, styles["td_bold"]), _p(meaning, styles["td"])]
        for term, meaning in GLOSSARY
    ]
    return _data_table(["Istilah", "Arti"], rows, [52 * mm, 217 * mm], styles)


# =========================================================
# PUBLIC API
# =========================================================

def generate_report_pdf(result: dict) -> bytes:
    styles = _styles()
    summary = summarize(result)
    recap = category_recap(result)
    is_encrypt = _is_encrypt(result)
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        rightMargin=MARGIN,
        leftMargin=MARGIN,
        topMargin=12 * mm,
        bottomMargin=13 * mm,
        title=_text(f"Laporan {result.get('operation_label', '')} {result.get('batch_id', '')}"),
        author="RSA Digital Document Security",
    )

    story = [
        *_header_block(result, styles),
        Spacer(1, 4 * mm),
        _verdict_block(result, summary, styles),
        Spacer(1, 3 * mm),
        _kpi_block(result, summary, styles),
        Spacer(1, 4 * mm),
        _reading_guide(result, styles),
    ]

    # 1. Rekap per kategori
    section = 1
    heading = _section(
        section,
        "Rekap per kategori",
        "Setiap baris merangkum satu kategori file. Kolom ukuran, waktu, dan "
        "throughput hanya menghitung file yang berhasil. Rata-rata per file = total "
        "waktu kategori dibagi jumlah file yang berhasil. Baris Total merangkum seluruh batch.",
        styles,
    )
    # Tabel rekap pendek (maksimal 6 baris), jadi dijaga utuh dalam satu halaman.
    story += [heading[0], KeepTogether(heading[1:] + [_recap_table(result, recap, styles)])]
    chart = _category_chart(result, recap)
    if chart:
        story += [
            Spacer(1, 4 * mm),
            KeepTogether(
                [
                    _p(
                        "Grafik: total waktu proses tiap kategori, dipecah per tahap. "
                        "Batang lebih panjang = kategori yang butuh waktu lebih lama.",
                        styles["caption"],
                    ),
                    Spacer(1, 1 * mm),
                    chart,
                ]
            ),
        ]
    notes = _category_notes(result, recap, styles)
    story += [
        Spacer(1, 3 * mm),
        KeepTogether([_p("Catatan per kategori", styles["h3"])] + notes[:1]),
        *notes[1:],
    ]

    # 2. Rekap per format
    section += 1
    story += _section(
        section,
        "Rekap per format",
        "Jumlah file dan waktu proses untuk setiap format (misalnya PDF, JPG, MP4). "
        "Berguna untuk melihat format mana yang paling banyak dan paling lama diproses.",
        styles,
    )
    story.append(_format_table(result, styles))

    # 3. Detail per file
    section += 1
    story += _section(
        section,
        "Detail per file",
        "File dikelompokkan per kategori sesuai urutan upload (No). Waktu upload = saat "
        "file diterima aplikasi. Mulai dan selesai proses = waktu file tersebut diproses "
        "(waktu lokal, presisi milidetik). Durasi = jumlah waktu semua tahap. Baris "
        "Subtotal hanya menjumlahkan file yang berhasil.",
        styles,
    )
    for category, records in _records_by_category(result).items():
        story += [
            CondPageBreak(30 * mm),
            Spacer(1, 2 * mm),
            _p(f"{category} ({len(records)} file)", styles["h3"]),
            _detail_table(result, category, records, styles),
        ]

    # 4. Rincian waktu per tahap
    if successful_records(result):
        section += 1
        story += _section(
            section,
            "Rincian waktu per tahap",
            f"Setiap file melewati {len(result.get('stage_labels', {}))} tahap. Tabel "
            "pertama menjelaskan apa yang dikerjakan setiap tahap dan apa yang membuatnya "
            "cepat atau lambat. Grafik di bawahnya memecah waktu setiap file per tahap.",
            styles,
        )
        story.append(_stage_explanation_table(result, styles))
        for category, records in _records_by_category(result).items():
            ok = [r for r in records if r.get("status") == "success"]
            for start in range(0, len(ok), 12):
                chart = _stage_chart(result, ok[start:start + 12])
                if chart:
                    story.append(
                        KeepTogether(
                            [
                                Spacer(1, 4 * mm),
                                _p(
                                    f"Grafik waktu per tahap: {category}. Setiap batang = "
                                    "satu file; angka di ujung batang = total waktu file itu.",
                                    styles["caption"],
                                ),
                                Spacer(1, 1 * mm),
                                chart,
                            ]
                        )
                    )
        if not is_encrypt:
            story.append(
                _p(
                    "Catatan: Buka Private Key hanya terjadi pada file pertama yang memakai "
                    "sebuah RSA Key; file berikutnya memakai key yang sudah terbuka (0 ms).",
                    styles["caption"],
                )
            )
        story += [
            CondPageBreak(40 * mm),
            Spacer(1, 4 * mm),
            _p("Tabel waktu per tahap untuk setiap file (ms)", styles["h3"]),
            _stage_table(result, styles),
            Spacer(1, 4 * mm),
            KeepTogether(
                [
                    _p("Porsi waktu per tahap untuk seluruh batch", styles["h3"]),
                    _p(
                        "Porsi = waktu satu tahap dibagi total waktu semua tahap. Tahap "
                        "dengan porsi terbesar adalah bagian yang paling menentukan kecepatan.",
                        styles["caption"],
                    ),
                    Spacer(1, 1.5 * mm),
                    _stage_share_table(result, summary, styles),
                ]
            ),
        ]

    # 5. Verifikasi integritas
    if not is_encrypt and successful_records(result):
        section += 1
        story += _section(
            section,
            "Verifikasi integritas",
            "Tag AES-GCM valid berarti ciphertext dan header paket tidak diubah sejak "
            "dienkripsi. Hash = asli berarti SHA-256 hasil dekripsi sama persis dengan "
            "SHA-256 dokumen asli yang disimpan terenkripsi di dalam paket, jadi isi file "
            "terbukti identik. Durasi enkripsi diambil dari activity log jika tersedia.",
            styles,
        )
        story.append(_integrity_table(result, styles))

    # 6. File yang ditolak atau gagal
    if summary["rejected"] or summary["failed"]:
        section += 1
        heading = _section(
            section,
            "File yang ditolak atau gagal",
            "Ditolak = file tidak diproses sama sekali karena melanggar batas aplikasi. "
            "Gagal = file sudah diproses tetapi terjadi kesalahan. Setiap kelompok "
            "dilengkapi alasan dan langkah yang bisa dilakukan.",
            styles,
        )
        blocks = _rejection_blocks(result, styles)
        if summary["failed"]:
            blocks.append(
                [
                    Spacer(1, 2 * mm),
                    _p(f"Gagal saat diproses ({summary['failed']} file)", styles["h3"]),
                    _failure_table(result, styles),
                ]
            )
        # Judul bagian ikut blok pertama, dan setiap blok (daftar file + alasan +
        # arahan) dijaga dalam satu halaman. Blok yang lebih panjang dari satu
        # halaman tetap dipecah oleh ReportLab.
        blocks[0] = heading[1:] + blocks[0]
        story.append(heading[0])
        for position, block in enumerate(blocks):
            if position:
                story.append(CondPageBreak(35 * mm))
            story.append(KeepTogether(block))

    # 7. Kesimpulan
    section += 1
    story += _section(section, "Kesimpulan", None, styles)
    story += [
        _bullet(point["text"], styles, point["tone"])
        for point in build_conclusion(result, summary)
    ]

    # 8. Penjelasan istilah
    section += 1
    story += _section(
        section,
        "Penjelasan istilah",
        "Istilah kriptografi dan satuan yang dipakai di laporan ini.",
        styles,
    )
    story.append(_glossary_table(styles))

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            MARGIN, 7 * mm,
            _text(
                f"RSA Digital Document Security, laporan {_operation_slug(result)} "
                f"batch {result.get('batch_id', '-')}"
            ),
        )
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 7 * mm, f"Halaman {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return output.getvalue()


def _guidance_text(record: dict) -> str:
    if record.get("status") == "rejected" and isinstance(record.get("rejection"), dict):
        return " | ".join(record["rejection"].get("guidance", []))
    if record.get("status") not in ("success", "rejected"):
        return failure_guidance(record.get("error"))
    return ""


def generate_report_csv(result: dict) -> bytes:
    """Data analisis per file (UTF-8 dengan BOM agar terbaca rapi di Excel)."""

    stage_labels = result.get("stage_labels", {})
    is_decrypt = result.get("operation") == "decrypt"
    header = [
        "no", "nama_file", "file_sumber", "format", "kategori", "status",
        "alasan_gagal", "arahan", "ukuran_awal_bytes", "ukuran_hasil_bytes",
        "waktu_upload", "mulai_proses", "selesai_proses",
    ]
    header += [f"{name}_ms" for name in stage_labels]
    header += ["total_ms", "throughput_mb_per_s", "rsa_key_id", "sha256"]
    if is_decrypt:
        header += [
            "versi_paket", "dienkripsi_pada", "integritas",
            "hash_cocok_dengan_asli", "durasi_enkripsi_ms",
        ]

    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header)
    for record in result.get("records", []):
        stages = record.get("stages") or {}
        processed = record.get("status") != "rejected"
        original_size = (
            record.get("output_size_bytes") if is_decrypt else record.get("input_size_bytes")
        )
        duration = record.get("duration_seconds") or 0
        throughput = (
            f"{original_size / (1024 * 1024) / duration:.4f}"
            if record.get("status") == "success" and original_size and duration
            else ""
        )
        row = [
            record.get("index"),
            record.get("filename"),
            record.get("source_name"),
            record.get("format"),
            record.get("category"),
            _status(record),
            record.get("error") or "",
            _guidance_text(record),
            record.get("input_size_bytes"),
            record.get("output_size_bytes") if record.get("output_size_bytes") is not None else "",
            _time(record.get("uploaded_at")),
            _time(record.get("started_at")) if processed else "",
            _time(record.get("finished_at")) if processed else "",
        ]
        row += [
            f"{stages[name] * 1000:.4f}" if name in stages else ""
            for name in stage_labels
        ]
        row += [
            f"{duration * 1000:.4f}" if processed else "",
            throughput,
            record.get("key_id") or "",
            record.get("sha256") or "",
        ]
        if is_decrypt:
            encryption = record.get("encryption_duration_seconds")
            row += [
                record.get("package_version") or "",
                _time(record.get("encrypted_at")) if record.get("encrypted_at") else "",
                record.get("integrity") or "",
                "ya" if record.get("integrity") == "verified" else "",
                f"{encryption * 1000:.4f}" if isinstance(encryption, (int, float)) else "",
            ]
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


def generate_category_csv(result: dict) -> bytes:
    """Rekap per kategori (satu baris per kategori + baris total)."""

    stage_labels = result.get("stage_labels", {})
    recap = category_recap(result)
    header = [
        "kategori", "jumlah_file", "berhasil", "gagal", "ditolak", "format",
        "ukuran_awal_bytes", "ukuran_hasil_bytes", "total_waktu_ms",
        "rata_rata_ms_per_file", "throughput_mb_per_s", "tahap_terberat",
        "porsi_tahap_terberat_persen",
    ]
    if result.get("operation") == "decrypt":
        header.append("hash_cocok")
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(header)
    for row in recap["rows"] + [recap["total"]]:
        dominant = row["dominant_stage"]
        line = [
            row["category"],
            row["total"],
            row["succeeded"],
            row["failed"],
            row["rejected"],
            _formats_text(row["formats"]),
            row["input_bytes"],
            row["output_bytes"],
            f"{row['processing_seconds'] * 1000:.4f}",
            f"{row['average_seconds'] * 1000:.4f}",
            f"{row['throughput_bytes_per_second'] / (1024 * 1024):.4f}",
            stage_labels.get(dominant, "") if dominant else "",
            f"{row['dominant_share'] * 100:.1f}" if dominant else "",
        ]
        if result.get("operation") == "decrypt":
            line.append(row["integrity_verified"])
        writer.writerow(line)
    return output.getvalue().encode("utf-8-sig")


def generate_summary_text(result: dict) -> str:
    summary = summarize(result)
    recap = category_recap(result)
    lines = [
        "RSA DIGITAL DOCUMENT SECURITY - RINGKASAN BATCH",
        f"Operasi   : {result.get('operation_label', '-')}",
        f"Batch ID  : {result.get('batch_id', '-')}",
        f"Dimulai   : {_time(result.get('started_at'))}",
        f"Selesai   : {_time(result.get('finished_at'))}",
        f"File      : {summary['succeeded']} berhasil, {summary['failed']} gagal, "
        f"{summary['rejected']} ditolak (total {summary['total_files']})",
        f"Waktu     : {format_duration(summary['processing_seconds'])} "
        f"(rata-rata {format_duration(summary['average_seconds'])} per file)",
        "",
        "REKAP PER KATEGORI",
    ]
    for row in recap["rows"]:
        lines.append(
            f"- {row['category']:<16}: {row['succeeded']}/{row['total']} berhasil, "
            f"{format_file_size(int(row['original_bytes']))}, "
            f"{format_duration(row['processing_seconds'])}"
            + (
                f" (rata-rata {format_duration(row['average_seconds'])} per file)"
                if row["succeeded"] else ""
            )
        )
    lines += ["", "KESIMPULAN"]
    lines += [
        f"{TONE_MARKS.get(point['tone'], '-')} {point['text']}"
        for point in build_conclusion(result, summary)
    ]
    lines += [
        "",
        "Isi arsip:",
        "- laporan_*.pdf        : laporan analisis lengkap (rekap, tabel, grafik, kesimpulan)",
        "- data_*.csv           : data mentah per file untuk diolah di Excel/Sheets",
        "- rekap_kategori_*.csv : rekap per kategori (Dokumen, Gambar, Audio, Video)",
        "- hasil/<kategori>/    : file hasil proses, dipisah per kategori (jika tersedia)",
    ]
    return "\n".join(lines) + "\n"


def create_report_archive(
    result: dict,
    outputs: list[tuple[str, bytes]] | None = None,
    pdf: bytes | None = None,
    csv_data: bytes | None = None,
) -> bytes:
    """ZIP berisi laporan PDF, data CSV, rekap kategori, ringkasan, dan file hasil.

    File hasil disimpan di hasil/<kategori>/<no>_<nama>, dengan nomor yang sama
    seperti kolom No di laporan.
    """

    basename = report_basename(result)
    outputs = outputs or []
    successes = successful_records(result)
    matched = len(successes) == len(outputs)
    output = io.BytesIO()
    with zipfile.ZipFile(
        output,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=1,
    ) as archive:
        archive.writestr(f"laporan_{basename}.pdf", pdf or generate_report_pdf(result))
        archive.writestr(f"data_{basename}.csv", csv_data or generate_report_csv(result))
        archive.writestr(f"rekap_kategori_{basename}.csv", generate_category_csv(result))
        archive.writestr("ringkasan.txt", generate_summary_text(result).encode("utf-8"))
        for position, (filename, data) in enumerate(outputs, start=1):
            safe_name = Path(str(filename).replace("\\", "/")).name or "dokumen"
            if matched:
                record = successes[position - 1]
                number = record.get("index") or position
                folder = _folder_name(record.get("category"))
            else:
                number, folder = position, "Lainnya"
            # Data terenkripsi/media hampir tidak bisa dikompres: simpan apa adanya
            # agar ZIP 40 file tetap selesai dalam hitungan detik.
            archive.writestr(
                f"hasil/{folder}/{number:02d}_{safe_name}",
                data,
                compress_type=zipfile.ZIP_STORED,
            )
    return output.getvalue()


def _folder_name(category: str | None) -> str:
    cleaned = "".join(
        char for char in str(category or "Lainnya") if char.isalnum() or char in " -_"
    ).strip()
    return cleaned or "Lainnya"
