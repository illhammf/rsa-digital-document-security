"""Ekspor hasil analisis batch: laporan PDF, data CSV, dan arsip ZIP."""

import csv
import io
import unicodedata
import zipfile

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
    build_conclusion,
    failed_records,
    successful_records,
    summarize,
    verdict,
)
from src.services.document_limits import (
    format_duration,
    format_file_size,
    format_local_timestamp,
    format_throughput,
)


# Palet kategori (mode terang, tervalidasi CVD) untuk tahap proses
STAGE_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]

INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#6B7280")
BORDER = colors.HexColor("#E5E7EB")
HEADER_FILL = colors.HexColor("#0F172A")
ZEBRA = colors.HexColor("#F8FAFC")
TONE_COLORS = {
    "good": colors.HexColor("#0aac23"),
    "warn": colors.HexColor("#fbb315"),
    "bad": colors.HexColor("#dc3c3d"),
    "info": colors.HexColor("#257de0"),
}
TONE_MARKS = {"good": "[OK]", "warn": "[!]", "bad": "[X]", "info": "-"}  # untuk teks polos

PAGE_WIDTH, PAGE_HEIGHT = landscape(A4)
MARGIN = 14 * mm
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


# =========================================================
# HELPERS
# =========================================================

def _text(value) -> str:
    """Helvetica hanya mendukung ASCII: normalisasi karakter lain."""
    normalized = unicodedata.normalize("NFKD", str(value))
    return normalized.encode("ascii", "replace").decode("ascii")


def _p(value, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_text(value)).replace("\n", "<br/>"), style)


def _ms(seconds) -> str:
    if not isinstance(seconds, (int, float)):
        return "-"
    return f"{seconds * 1000:.2f}"


def _size(value) -> str:
    return format_file_size(value) if isinstance(value, int) else "-"


def _time(value) -> str:
    return format_local_timestamp(value, precision="milliseconds") if value else "-"


def _status(record: dict) -> str:
    return "Berhasil" if record.get("status") == "success" else "Gagal"


def _operation_slug(result: dict) -> str:
    return "enkripsi" if result.get("operation") == "encrypt" else "dekripsi"


def report_basename(result: dict) -> str:
    safe_id = "".join(
        char for char in str(result.get("batch_id", "batch"))
        if char.isalnum() or char in "-_"
    )[:40] or "batch"
    return f"{_operation_slug(result)}_{safe_id}"


def _styles() -> dict:
    base = ParagraphStyle(
        "Base",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        textColor=INK,
    )
    return {
        "kicker": ParagraphStyle(
            "Kicker", parent=base, fontName="Helvetica-Bold", fontSize=7,
            textColor=colors.HexColor("#67E8F9"), leading=9,
        ),
        "title": ParagraphStyle(
            "Title", parent=base, fontName="Helvetica-Bold", fontSize=17,
            leading=21, textColor=colors.white,
        ),
        "header_meta": ParagraphStyle(
            "HeaderMeta", parent=base, fontSize=7.5, leading=10,
            textColor=colors.HexColor("#CBD5E1"),
        ),
        "h2": ParagraphStyle(
            "H2", parent=base, fontName="Helvetica-Bold", fontSize=11,
            leading=14, spaceBefore=4, spaceAfter=3,
        ),
        "caption": ParagraphStyle(
            "Caption", parent=base, fontSize=7, leading=9, textColor=MUTED,
        ),
        "body": base,
        "verdict": ParagraphStyle(
            "Verdict", parent=base, fontName="Helvetica-Bold", fontSize=11,
            leading=14,
        ),
        "kpi_label": ParagraphStyle(
            "KpiLabel", parent=base, fontSize=6.5, leading=8, textColor=MUTED,
        ),
        "kpi_value": ParagraphStyle(
            "KpiValue", parent=base, fontName="Helvetica-Bold", fontSize=11,
            leading=13,
        ),
        "th": ParagraphStyle(
            "TableHead", parent=base, fontName="Helvetica-Bold", fontSize=6.8,
            leading=8, textColor=colors.white,
        ),
        "td": ParagraphStyle("TableCell", parent=base, fontSize=6.8, leading=8.4),
        "mono": ParagraphStyle(
            "Mono", parent=base, fontName="Courier", fontSize=6, leading=7.4,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base, fontSize=8.5, leading=11.5, leftIndent=12,
            firstLineIndent=-12, spaceAfter=3,
        ),
    }


def _data_table(header: list, rows: list, widths: list, styles: dict) -> Table:
    data = [[_p(item, styles["th"]) for item in header]]
    data.extend(rows)
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), HEADER_FILL),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, BORDER),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ZEBRA]),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


# =========================================================
# PDF SECTIONS
# =========================================================

def _header_block(result: dict, styles: dict) -> Table:
    operation = result.get("operation_label", "Proses")
    generated = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    key_ids = sorted(
        {r.get("key_id") for r in result.get("records", []) if r.get("key_id")}
    )
    left = [
        _p("RSA DIGITAL DOCUMENT SECURITY  /  LAPORAN ANALISIS", styles["kicker"]),
        Spacer(1, 2),
        _p(f"Laporan {operation} Batch", styles["title"]),
    ]
    right = [
        _p(f"Batch ID: {result.get('batch_id', '-')}", styles["header_meta"]),
        _p(
            f"Batch dimulai: {_time(result.get('started_at'))}",
            styles["header_meta"],
        ),
        _p(f"Laporan dibuat: {generated} (waktu lokal)", styles["header_meta"]),
        _p(f"RSA Key: {', '.join(key_ids) or '-'}", styles["header_meta"]),
        _p("Algoritma: AES-256-GCM + RSA-2048 OAEP-SHA256", styles["header_meta"]),
    ]
    table = Table(
        [[left, right]],
        colWidths=[CONTENT_WIDTH * 0.55, CONTENT_WIDTH * 0.45],
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), HEADER_FILL),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    return table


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
    is_encrypt = result.get("operation") == "encrypt"
    items = [
        ("Jumlah file", str(summary["total_files"])),
        ("Berhasil", str(summary["succeeded"])),
        ("Gagal", str(summary["failed"])),
        (
            "Total ukuran awal" if is_encrypt else "Total paket .rsadoc",
            format_file_size(summary["total_input_bytes"]),
        ),
        (
            "Total ukuran .rsadoc" if is_encrypt else "Total dipulihkan",
            format_file_size(summary["total_output_bytes"]),
        ),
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
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return table


def _detail_table(result: dict, styles: dict) -> Table:
    is_encrypt = result.get("operation") == "encrypt"
    header = [
        "No", "Nama file", "Format", "Kategori",
        "Ukuran awal" if is_encrypt else "Ukuran .rsadoc",
        "Ukuran .rsadoc" if is_encrypt else "Ukuran hasil",
        "Waktu upload", "Mulai proses", "Selesai proses", "Durasi", "Status",
    ]
    rows = []
    for record in result.get("records", []):
        rows.append(
            [
                _p(f"{record.get('index', ''):02d}" if isinstance(record.get("index"), int) else "-", styles["td"]),
                _p(record.get("filename", "-"), styles["td"]),
                _p(record.get("format", "-"), styles["td"]),
                _p(record.get("category", "-"), styles["td"]),
                _p(_size(record.get("input_size_bytes")), styles["td"]),
                _p(_size(record.get("output_size_bytes")), styles["td"]),
                _p(_time(record.get("uploaded_at")), styles["td"]),
                _p(_time(record.get("started_at")), styles["td"]),
                _p(_time(record.get("finished_at")), styles["td"]),
                _p(format_duration(record.get("duration_seconds")), styles["td"]),
                _p(_status(record), styles["td"]),
            ]
        )
    widths = [8, 50, 14, 18, 20, 20, 31, 31, 31, 22, 17]
    return _data_table(header, rows, [w * mm for w in widths], styles)


def _stage_table(result: dict, styles: dict) -> Table:
    stage_labels = result.get("stage_labels", {})
    header = ["No", "Nama file"] + [f"{label} (ms)" for label in stage_labels.values()] + ["Total (ms)"]
    rows = []
    for record in successful_records(result):
        stages = record.get("stages") or {}
        rows.append(
            [_p(f"{record['index']:02d}", styles["td"]), _p(record["filename"], styles["td"])]
            + [_p(_ms(stages.get(name)), styles["td"]) for name in stage_labels]
            + [_p(_ms(record.get("duration_seconds")), styles["td"])]
        )
    stage_width = (CONTENT_WIDTH - 8 * mm - 62 * mm - 26 * mm) / max(len(stage_labels), 1)
    widths = [8 * mm, 62 * mm] + [stage_width] * len(stage_labels) + [26 * mm]
    return _data_table(header, rows, widths, styles)


def _stage_chart(result: dict) -> Drawing | None:
    records = successful_records(result)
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
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 6.5
    chart.categoryAxis.labels.fillColor = INK
    chart.categoryAxis.strokeColor = colors.HexColor("#C2C2C2")
    chart.categoryAxis.tickLeft = 0
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max_total * 1.12
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 6.5
    chart.valueAxis.labels.fillColor = MUTED
    chart.valueAxis.strokeColor = colors.HexColor("#C2C2C2")
    chart.valueAxis.visibleGrid = 1
    chart.valueAxis.gridStrokeColor = colors.HexColor("#E7E7E7")
    chart.valueAxis.gridStrokeWidth = 0.5
    chart.barWidth = 9
    chart.groupSpacing = 7
    chart.bars.strokeColor = colors.white
    chart.bars.strokeWidth = 1
    for position in range(len(names)):
        chart.bars[position].fillColor = colors.HexColor(
            STAGE_COLORS[position % len(STAGE_COLORS)]
        )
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

    legend = Legend()
    legend.x = 0
    legend.y = height - 6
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
        (colors.HexColor(STAGE_COLORS[i % len(STAGE_COLORS)]), _text(stage_labels[n]))
        for i, n in enumerate(names)
    ]
    drawing.add(legend)
    return drawing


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
                _p(f"{record['index']:02d}", styles["td"]),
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
    widths = [8, 50, 11, 32, 20, 66, 26, 24, 24]
    return _data_table(header, rows, [w * mm for w in widths], styles)


def _failure_table(result: dict, styles: dict) -> Table:
    rows = [
        [
            _p(f"{record['index']:02d}", styles["td"]),
            _p(record.get("source_name") or record.get("filename", "-"), styles["td"]),
            _p(record.get("error") or "-", styles["td"]),
        ]
        for record in failed_records(result)
    ]
    return _data_table(["No", "File", "Alasan gagal"], rows, [8 * mm, 70 * mm, 170 * mm], styles)


# =========================================================
# PUBLIC API
# =========================================================

def generate_report_pdf(result: dict) -> bytes:
    styles = _styles()
    summary = summarize(result)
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
        _header_block(result, styles),
        Spacer(1, 5 * mm),
        _verdict_block(result, summary, styles),
        Spacer(1, 4 * mm),
        _kpi_block(result, summary, styles),
        Spacer(1, 6 * mm),
        _p("1. Detail per file", styles["h2"]),
        _p(
            "Waktu upload = saat file diterima aplikasi. Mulai/selesai = waktu "
            "proses kriptografi file tersebut (waktu lokal).",
            styles["caption"],
        ),
        Spacer(1, 2 * mm),
        _detail_table(result, styles),
    ]

    if successful_records(result):
        chart = _stage_chart(result)
        story += [
            CondPageBreak(90 * mm),
            Spacer(1, 6 * mm),
            _p("2. Rincian waktu per tahap", styles["h2"]),
            _p(
                "Setiap batang = satu file, dipecah per tahap proses. Angka di "
                "ujung batang = total waktu file tersebut.",
                styles["caption"],
            ),
            Spacer(1, 2 * mm),
        ]
        if chart:
            story.append(chart)
        story += [
            Spacer(1, 3 * mm),
            _stage_table(result, styles),
            Spacer(1, 4 * mm),
            KeepTogether(
                [
                    _p("Porsi waktu per tahap (seluruh batch)", styles["body"]),
                    Spacer(1, 1.5 * mm),
                    _stage_share_table(result, summary, styles),
                ]
            ),
        ]

    section = 3
    if result.get("operation") == "decrypt" and successful_records(result):
        story += [
            CondPageBreak(60 * mm),
            Spacer(1, 6 * mm),
            _p(f"{section}. Verifikasi integritas", styles["h2"]),
            _p(
                "Tag AES-GCM memastikan ciphertext dan metadata tidak diubah. "
                "SHA-256 hasil dekripsi dibandingkan dengan SHA-256 dokumen asli "
                "yang tersimpan terenkripsi di dalam paket. Durasi enkripsi "
                "diambil dari activity log jika tersedia.",
                styles["caption"],
            ),
            Spacer(1, 2 * mm),
            _integrity_table(result, styles),
        ]
        section += 1

    if failed_records(result):
        story += [
            CondPageBreak(40 * mm),
            Spacer(1, 6 * mm),
            _p(f"{section}. Catatan kegagalan", styles["h2"]),
            _failure_table(result, styles),
        ]
        section += 1

    conclusion = [
        Paragraph(
            f'<font color="{TONE_COLORS[point["tone"]].hexval().replace("0x", "#")}" '
            f'size="12">&#8226;</font>&nbsp;&nbsp;{escape(_text(point["text"]))}',
            styles["bullet"],
        )
        for point in build_conclusion(result, summary)
    ]
    story += [
        CondPageBreak(50 * mm),
        Spacer(1, 6 * mm),
        _p(f"{section}. Kesimpulan", styles["h2"]),
        *conclusion,
    ]

    def draw_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)
        canvas.drawString(
            MARGIN, 7 * mm,
            _text(f"RSA Digital Document Security  /  Batch {result.get('batch_id', '-')}"),
        )
        canvas.drawRightString(PAGE_WIDTH - MARGIN, 7 * mm, f"Halaman {doc.page}")
        canvas.restoreState()

    document.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return output.getvalue()


def generate_report_csv(result: dict) -> bytes:
    """Data analisis per file (UTF-8 dengan BOM agar terbaca rapi di Excel)."""

    stage_labels = result.get("stage_labels", {})
    is_decrypt = result.get("operation") == "decrypt"
    header = [
        "no", "nama_file", "file_sumber", "format", "kategori", "status",
        "alasan_gagal", "ukuran_awal_bytes", "ukuran_hasil_bytes",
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
            record.get("input_size_bytes"),
            record.get("output_size_bytes") if record.get("output_size_bytes") is not None else "",
            _time(record.get("uploaded_at")),
            _time(record.get("started_at")),
            _time(record.get("finished_at")),
        ]
        row += [
            f"{stages[name] * 1000:.4f}" if name in stages else ""
            for name in stage_labels
        ]
        row += [f"{duration * 1000:.4f}", throughput, record.get("key_id") or "", record.get("sha256") or ""]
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


def generate_summary_text(result: dict) -> str:
    summary = summarize(result)
    lines = [
        "RSA DIGITAL DOCUMENT SECURITY - RINGKASAN BATCH",
        f"Operasi   : {result.get('operation_label', '-')}",
        f"Batch ID  : {result.get('batch_id', '-')}",
        f"Dimulai   : {_time(result.get('started_at'))}",
        f"Selesai   : {_time(result.get('finished_at'))}",
        f"File      : {summary['succeeded']} berhasil / {summary['failed']} gagal "
        f"dari {summary['total_files']}",
        f"Waktu     : {format_duration(summary['processing_seconds'])} "
        f"(rata-rata {format_duration(summary['average_seconds'])} per file)",
        "",
        "KESIMPULAN",
    ]
    lines += [
        f"{TONE_MARKS.get(point['tone'], '-')} {point['text']}"
        for point in build_conclusion(result, summary)
    ]
    lines += [
        "",
        "Isi arsip:",
        "- laporan_*.pdf : laporan analisis lengkap (tabel, grafik, kesimpulan)",
        "- data_*.csv    : data mentah per file untuk diolah di Excel/Sheets",
        "- hasil/        : file hasil proses (jika tersedia)",
    ]
    return "\n".join(lines) + "\n"


def create_report_archive(
    result: dict,
    outputs: list[tuple[str, bytes]] | None = None,
    pdf: bytes | None = None,
    csv_data: bytes | None = None,
) -> bytes:
    """ZIP berisi laporan PDF, data CSV, ringkasan teks, dan file hasil."""

    basename = report_basename(result)
    output = io.BytesIO()
    with zipfile.ZipFile(
        output,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=1,
    ) as archive:
        archive.writestr(f"laporan_{basename}.pdf", pdf or generate_report_pdf(result))
        archive.writestr(f"data_{basename}.csv", csv_data or generate_report_csv(result))
        archive.writestr("ringkasan.txt", generate_summary_text(result).encode("utf-8"))
        for index, (filename, data) in enumerate(outputs or [], start=1):
            safe_name = Path(str(filename).replace("\\", "/")).name or "dokumen"
            archive.writestr(f"hasil/{index:02d}_{safe_name}", data)
    return output.getvalue()
