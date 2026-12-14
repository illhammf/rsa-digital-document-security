"""Grafik Altair untuk hasil batch (warna mengikuti tema aktif)."""

import altair as alt
import pandas as pd

from src.services.analysis_service import successful_records
from src.ui.theme import palette


def _short(name: str, limit: int = 30) -> str:
    return name if len(name) <= limit else name[: limit - 1] + "…"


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


def stage_breakdown_chart(result: dict) -> alt.Chart | None:
    """Batang bertumpuk: satu batang per file, segmen per tahap proses."""
    records = successful_records(result)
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
                    "Tahap": label,
                    "Urutan": order,
                    "Durasi (ms)": value_ms,
                    "Porsi": value_ms / total_ms if total_ms else 0.0,
                }
            )

    y = alt.Y("File:N", sort=file_order, title=None, axis=alt.Axis(labelLimit=240))
    bars = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=18, stroke=colors["bg"], strokeWidth=2)
        .encode(
            y=y,
            x=alt.X(
                "Durasi (ms):Q",
                stack="zero",
                title="Durasi (ms)",
                # ruang ekstra di kanan untuk label total di ujung batang
                scale=alt.Scale(domain=[0, (max(t["Total (ms)"] for t in totals) or 1) * 1.15]),
            ),
            color=alt.Color(
                "Tahap:N",
                scale=alt.Scale(domain=labels, range=colors["stages"][: len(labels)]),
                sort=labels,
                legend=alt.Legend(title=None),
            ),
            order=alt.Order("Urutan:Q"),
            tooltip=[
                alt.Tooltip("Nama file:N"),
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
    height = 120 + 38 * len(records)
    return _style((bars + end_labels).properties(height=height))


def size_comparison_chart(result: dict) -> alt.Chart | None:
    """Ukuran sebelum vs sesudah proses, per file."""
    records = successful_records(result)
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

    chart = (
        alt.Chart(pd.DataFrame(rows))
        .mark_bar(size=11, cornerRadiusEnd=4)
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
        .properties(height=100 + 38 * len(records))
    )
    return _style(chart)
