import io
import unicodedata
import zipfile

from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.services.document_limits import (
    format_file_size,
    format_local_timestamp,
)


def _report_text(value) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    return normalized.encode("ascii", "replace").decode("ascii")


def _paragraph(value, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_report_text(value)).replace("\n", "<br/>"), style)


def _format_timestamp(value: str | None) -> str:
    return _report_text(format_local_timestamp(value))


def generate_batch_report_pdf(
    batch_id: str,
    operation: str,
    records: list[dict],
) -> bytes:
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=landscape(A4),
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=13 * mm,
        bottomMargin=14 * mm,
        title="RSA Digital Document Security - Batch Report",
        author="RSA Digital Document Security",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#111111"),
        alignment=TA_LEFT,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8,
        leading=10,
    )
    header_style = ParagraphStyle(
        "ReportHeader",
        parent=body_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    cell_style = ParagraphStyle(
        "ReportCell",
        parent=body_style,
        fontSize=7,
        leading=8,
    )

    succeeded = sum(1 for record in records if record["status"] == "success")
    failed = len(records) - succeeded
    generated_at = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")

    story = [
        _paragraph("RSA DIGITAL DOCUMENT SECURITY", body_style),
        Spacer(1, 2 * mm),
        _paragraph(f"Laporan batch: {_report_text(operation)}", title_style),
        _paragraph(f"Batch ID: {batch_id}", body_style),
        _paragraph(f"Dibuat: {generated_at} (waktu lokal)", body_style),
        Spacer(1, 5 * mm),
    ]

    summary = Table(
        [
            ["Jumlah file", "Berhasil", "Gagal"],
            [str(len(records)), str(succeeded), str(failed)],
        ],
        colWidths=[35 * mm, 35 * mm, 35 * mm],
    )
    summary.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#222222")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#BBBBBB")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#DDDDDD")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.extend([summary, Spacer(1, 6 * mm)])

    headings = [
        "File",
        "Status",
        "Ukuran masuk",
        "Ukuran keluar",
        "Durasi",
        "RSA Key ID",
        "Waktu lokal",
    ]
    table_data = [[_paragraph(item, header_style) for item in headings]]
    for record in records:
        table_data.append(
            [
                _paragraph(record.get("filename", "-"), cell_style),
                _paragraph(
                    "Berhasil" if record["status"] == "success" else "Gagal",
                    cell_style,
                ),
                _paragraph(
                    format_file_size(record["input_size_bytes"])
                    if record.get("input_size_bytes") is not None
                    else "-",
                    cell_style,
                ),
                _paragraph(
                    format_file_size(record["output_size_bytes"])
                    if record.get("output_size_bytes") is not None
                    else "-",
                    cell_style,
                ),
                _paragraph(
                    f"{record.get('duration_seconds', 0):.3f} detik",
                    cell_style,
                ),
                _paragraph(record.get("key_id") or "-", cell_style),
                _paragraph(_format_timestamp(record.get("timestamp")), cell_style),
            ]
        )

    report_table = Table(
        table_data,
        colWidths=[
            49 * mm,
            20 * mm,
            25 * mm,
            25 * mm,
            24 * mm,
            34 * mm,
            45 * mm,
        ],
        repeatRows=1,
        hAlign="LEFT",
    )
    report_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#222222")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CCCCCC")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                    colors.white,
                    colors.HexColor("#F3F3F3"),
                ]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(report_table)

    def draw_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawRightString(
            landscape(A4)[0] - 14 * mm,
            7 * mm,
            f"Page {doc.page}",
        )
        canvas.restoreState()

    document.build(
        story,
        onFirstPage=draw_page_number,
        onLaterPages=draw_page_number,
    )
    return output.getvalue()


def create_batch_archive(files: list[tuple[str, bytes]]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(
        output,
        mode="w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:
        for index, (filename, data) in enumerate(files, start=1):
            safe_name = Path(filename.replace("\\", "/")).name or "document"
            archive.writestr(f"{index:02d}_{safe_name}", data)
    return output.getvalue()
