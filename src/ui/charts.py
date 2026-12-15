"""Grafik Altair untuk hasil batch (warna mengikuti tema aktif)."""

import altair as alt
import pandas as pd

from src.services.analysis_service import SHARED_STAGES, successful_records
from src.ui.theme import palette


def _short(name: str, limit: int = 30) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


def _row_height(count: int) -> int:
    """Tinggi satu baris batang: lega untuk sedikit file, rapat untuk 40 file."""
    if count <= 12:
        return 38
    if count <= 24:
        return 30
    return 26


_BAR_SIZE = {38: 18, 30: 16, 26: 14}


def _style(chart: alt.Chart) -> alt.Chart:
    colors = palette()
    return (
        chart.configure(background="transparent", font="Segoe UI, system-ui, sans-serif")
        .configure_view(stroke=None)
        .configure_axis(
            gridColor=colors["border"],
            gridWidth=1,
            domainColor=colors["border-strong"],
            tickColor=colors["border-strong"],
            labelColor=colors["muted"],
            titleColor=colors["muted"],
            labelFontSize=12,
            titleFontSize=12,
            titleFontWeight="normal",
        )
        .configure_legend(
            labelColor=colors["muted"],
            titleColor=colors["muted"],
            labelFontSize=12,
            symbolType="square",
            orient="top",
            direction="horizontal",
            columns=3,
            labelLimit=260,
        )
    )


def _stage_color(result: dict, shown: list[str]) -> alt.Color:
    """Warna tahap selalu sama di semua grafik, walaupun ada tahap yang disembunyikan."""
    labels = list(result.get("stage_labels", {}).values())
    return alt.Color(
        "Tahap:N",
        scale=alt.Scale(domain=labels, range=palette()["stages"][: len(labels)]),
        sort=labels,
        legend=alt.Legend(title=None, values=shown),
    )


def stage_breakdown_chart(result: dict, records: list[dict] | None = None) -> alt.Chart | None:
    """Batang bertumpuk: satu batang per file, segmen per tahap proses."""
    records = successful_records(result) if records is None else records
    stage_labels = result.get("stage_labels", {})
    if not records or not stage_labels:
        return None

    colors = palette()
    labels = list(stage_labels.values())
    file_order = [f"{r['index']:02d}. {_short(r['filename'])}" for r in records]
    rows, totals = [], []
    for record, file_label in zip(records, file_order):
        stages = record.get("stages") or {}
        total_ms = sum(stages.values()) * 1000
        totals.append({"File": file_label, "Total (ms)": total_ms, "Label": f"{total_ms:.2f} ms"})
        for order, (name, label) in enumerate(stage_labels.items()):
            value_ms = stages.get(name, 0.0) * 1000
            rows.append(
                {
                    "File": file_label,
                    "Nama file": record["filename"],
                    "Kategori": record.get("category") or "-",
                    "Tahap": label,
                    "Urutan": order,
                    "Durasi (ms)": value_ms,
                    "Porsi": value_ms / total_ms if total_ms else 0.0,
                }
            )

    row_height = _row_height(len(records))
    y = alt.Y("File:N", sort=file_order, title=None, axis=alt.Axis(labelLimit=240))
    bars = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=_BAR_SIZE[row_height], stroke=colors["bg"], strokeWidth=2)
        .encode(
            y=y,
            x=alt.X(
                "Durasi (ms):Q",
                stack="zero",
                title="Durasi (ms)",
                # ruang ekstra di kanan untuk label total di ujung batang
                scale=alt.Scale(domain=[0, (max(t["Total (ms)"] for t in totals) or 1) * 1.15]),
            ),
            color=_stage_color(result, labels),
            order=alt.Order("Urutan:Q"),
            tooltip=[
                alt.Tooltip("Nama file:N"),
                alt.Tooltip("Kategori:N"),
                alt.Tooltip("Tahap:N"),
                alt.Tooltip("Durasi (ms):Q", format=".3f"),
                alt.Tooltip("Porsi:Q", format=".1%"),
            ],
        )
    )
    end_labels = (
        alt.Chart(pd.DataFrame(totals))
        .mark_text(align="left", dx=6, color=colors["text"], fontSize=11)
        .encode(y=y, x="Total (ms):Q", text="Label:N")
    )
    # tinggi grafik sudah termasuk legenda (2 baris) dan sumbu
    height = 120 + row_height * len(records)
    return _style((bars + end_labels).properties(height=height))


def category_stage_chart(result: dict, recap: dict) -> alt.Chart | None:
    """Satu batang per kategori: total waktu proses, dipecah per tahap.

    Tahap yang terjadi sekali per batch (buka Private Key) tidak dimasukkan,
    sama seperti tabel rekap per kategori.
    """
    stage_labels = {
        name: label
        for name, label in result.get("stage_labels", {}).items()
        if name not in SHARED_STAGES
    }
    recap_rows = [row for row in recap.get("rows", []) if row["succeeded"]]
    if not recap_rows or not stage_labels:
        return None

    colors = palette()
    order = [row["category"] for row in recap_rows]
    rows, totals = [], []
    for row in recap_rows:
        total_ms = row["processing_seconds"] * 1000
        totals.append(
            {
                "Kategori": row["category"],
                "Total (ms)": total_ms,
                "Label": f"{total_ms:.2f} ms ({row['succeeded']} file)",
            }
        )
        for position, (name, label) in enumerate(stage_labels.items()):
            value_ms = row["stage_totals"].get(name, 0.0) * 1000
            rows.append(
                {
                    "Kategori": row["category"],
                    "Tahap": label,
                    "Urutan": position,
                    "Durasi (ms)": value_ms,
                    "Porsi": value_ms / total_ms if total_ms else 0.0,
                    "File berhasil": row["succeeded"],
                }
            )

    y = alt.Y("Kategori:N", sort=order, title=None, axis=alt.Axis(labelFontSize=13))
    bars = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=24, stroke=colors["bg"], strokeWidth=2)
        .encode(
            y=y,
            x=alt.X(
                "Durasi (ms):Q",
                stack="zero",
                title="Total waktu proses per kategori (ms)",
                scale=alt.Scale(domain=[0, (max(t["Total (ms)"] for t in totals) or 1) * 1.25]),
            ),
            color=_stage_color(result, list(stage_labels.values())),
            order=alt.Order("Urutan:Q"),
            tooltip=[
                alt.Tooltip("Kategori:N"),
                alt.Tooltip("File berhasil:Q"),
                alt.Tooltip("Tahap:N"),
                alt.Tooltip("Durasi (ms):Q", format=".3f"),
                alt.Tooltip("Porsi:Q", format=".1%"),
            ],
        )
    )
    end_labels = (
        alt.Chart(pd.DataFrame(totals))
        .mark_text(align="left", dx=6, color=colors["text"], fontSize=12)
        .encode(y=y, x="Total (ms):Q", text="Label:N")
    )
    return _style((bars + end_labels).properties(height=110 + 48 * len(recap_rows)))


def size_comparison_chart(result: dict, records: list[dict] | None = None) -> alt.Chart | None:
    """Ukuran sebelum vs sesudah proses, per file."""
    records = successful_records(result) if records is None else records
    if not records:
        return None

    is_encrypt = result.get("operation") == "encrypt"
    before = "Ukuran awal" if is_encrypt else "Paket .rsadoc"
    after = "Paket .rsadoc" if is_encrypt else "Hasil dekripsi"
    max_bytes = max(
        max(r.get("input_size_bytes") or 0, r.get("output_size_bytes") or 0)
        for r in records
    )
    unit, divisor = ("MB", 1024 * 1024) if max_bytes >= 1024 * 1024 else ("KB", 1024)

    file_order = [f"{r['index']:02d}. {_short(r['filename'])}" for r in records]
    rows = []
    for record, file_label in zip(records, file_order):
        for series, field in ((before, "input_size_bytes"), (after, "output_size_bytes")):
            rows.append(
                {
                    "File": file_label,
                    "Nama file": record["filename"],
                    "Jenis": series,
                    f"Ukuran ({unit})": (record.get(field) or 0) / divisor,
                }
            )

    row_height = _row_height(len(records))
    chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=11 if row_height > 30 else 8, cornerRadiusEnd=4)
        .encode(
            y=alt.Y("File:N", sort=file_order, title=None, axis=alt.Axis(labelLimit=240)),
            yOffset=alt.YOffset("Jenis:N", sort=[before, after]),
            x=alt.X(f"Ukuran ({unit}):Q", title=f"Ukuran ({unit})"),
            color=alt.Color(
                "Jenis:N",
                scale=alt.Scale(domain=[before, after], range=palette()["stages"][:2]),
                legend=alt.Legend(title=None),
            ),
            tooltip=[
                alt.Tooltip("Nama file:N"),
                alt.Tooltip("Jenis:N"),
                alt.Tooltip(f"Ukuran ({unit}):Q", format=".2f"),
            ],
        )
        .properties(height=100 + row_height * len(records))
    )
    return _style(chart)
