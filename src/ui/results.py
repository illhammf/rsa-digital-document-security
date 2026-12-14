"""Tampilan hasil batch: verdict, statistik, kesimpulan, tabel, grafik, ekspor."""

from typing import Callable

import streamlit as st

from src.services.analysis_service import (
    build_conclusion,
    successful_records,
    summarize,
    verdict,
)
from src.services.document_limits import (
    format_duration,
    format_file_size,
    format_friendly_timestamp,
    format_local_timestamp,
    format_throughput,
)
from src.services.report_service import (
    create_report_archive,
    generate_report_csv,
    generate_report_pdf,
    report_basename,
)
from src.ui.charts import size_comparison_chart, stage_breakdown_chart
from src.ui.theme import palette
from src.ui.components import (
    conclusion_card,
    section_heading,
    segmented_bar,
    stat_grid,
    verdict_banner,
)


def build_exports(result: dict, outputs: list[tuple[str, bytes]] | None) -> dict:
    """Buat semua file ekspor sekali, lalu simpan di session_state."""
    pdf = generate_report_pdf(result)
    csv_data = generate_report_csv(result)
    return {
        "pdf": pdf,
        "csv": csv_data,
        "zip": create_report_archive(result, outputs, pdf=pdf, csv_data=csv_data),
        "has_files": bool(outputs),
    }


def _ms(seconds) -> float | None:
    return seconds * 1000 if isinstance(seconds, (int, float)) else None


def _size(value) -> str:
    return format_file_size(value) if isinstance(value, int) else "-"


def _time(value) -> str:
    return format_local_timestamp(value, precision="milliseconds") if value else "-"


def _status(record: dict) -> str:
    return "✅ Berhasil" if record.get("status") == "success" else "❌ Gagal"


def _detail_rows(result: dict) -> list[dict]:
    is_encrypt = result.get("operation") == "encrypt"
    rows = []
    for record in result.get("records", []):
        input_size = record.get("input_size_bytes")
        output_size = record.get("output_size_bytes")
        change = (
            f"{(output_size - input_size) / input_size * 100:+.1f}%"
            if isinstance(input_size, int) and isinstance(output_size, int) and input_size
            else "-"
        )
        row = {
            "No": record.get("index"),
            "Nama file": record.get("filename"),
            "Format": record.get("format"),
            "Kategori": record.get("category"),
            ("Ukuran awal" if is_encrypt else "Ukuran .rsadoc"): _size(input_size),
            ("Ukuran .rsadoc" if is_encrypt else "Ukuran hasil"): _size(output_size),
            "Perubahan": change,
            "Waktu upload": _time(record.get("uploaded_at")),
            "Mulai proses": _time(record.get("started_at")),
            "Selesai proses": _time(record.get("finished_at")),
            "Durasi (ms)": _ms(record.get("duration_seconds")),
            "Status": _status(record),
            "Keterangan": record.get("error") or "-",
        }
        if not is_encrypt:
            row = {"No": row.pop("No"), "File paket": record.get("source_name"), **row}
        rows.append(row)
    return rows


def _stage_rows(result: dict) -> list[dict]:
    stage_labels = result.get("stage_labels", {})
    rows = []
    for record in successful_records(result):
        stages = record.get("stages") or {}
        row = {"No": record["index"], "Nama file": record["filename"]}
        for name, label in stage_labels.items():
            row[f"{label} (ms)"] = _ms(stages.get(name, 0.0))
        row["Total (ms)"] = _ms(record.get("duration_seconds"))
        rows.append(row)
    return rows


def _integrity_rows(result: dict) -> list[dict]:
    rows = []
    for record in successful_records(result):
        verified = record.get("integrity") == "verified"
        rows.append(
            {
                "No": record["index"],
                "Nama file": record["filename"],
                "Versi paket": f"v{record.get('package_version', '-')}",
                "Dienkripsi pada": _time(record.get("encrypted_at")),
                "Tag AES-GCM": "✅ Valid",
                "Cocok dengan asli": "✅ Identik" if verified else "— (paket v1)",
                "Durasi enkripsi (ms)": _ms(record.get("encryption_duration_seconds")),
                "Durasi dekripsi (ms)": _ms(record.get("duration_seconds")),
                "SHA-256 hasil dekripsi": record.get("sha256") or "-",
            }
        )
    return rows


def _download_row(result: dict, exports: dict, key_prefix: str):
    basename = report_basename(result)
    section_heading(None, "Unduh hasil")
    st.caption(
        "ZIP berisi file hasil, laporan PDF, dan data CSV."
        if exports.get("has_files")
        else "ZIP berisi laporan PDF dan data CSV."
    )
    columns = st.columns(3)
    columns[0].download_button(
        "Unduh semua (ZIP)",
        data=exports["zip"],
        file_name=f"rsadoc_{basename}.zip",
        mime="application/zip",
        key=f"{key_prefix}_zip",
        on_click="ignore",
        type="primary",
        icon=":material/folder_zip:",
        width="stretch",
    )
    columns[1].download_button(
        "Unduh laporan (PDF)",
        data=exports["pdf"],
        file_name=f"laporan_{basename}.pdf",
        mime="application/pdf",
        key=f"{key_prefix}_pdf",
        on_click="ignore",
        icon=":material/picture_as_pdf:",
        width="stretch",
    )
    columns[2].download_button(
        "Unduh data (CSV)",
        data=exports["csv"],
        file_name=f"data_{basename}.csv",
        mime="text/csv",
        key=f"{key_prefix}_csv",
        on_click="ignore",
        icon=":material/table_view:",
        width="stretch",
    )


def render_batch_result(
    result: dict,
    exports: dict[str, bytes | Callable[[], bytes] | bool],
    key_prefix: str,
):
    summary = summarize(result)
    is_encrypt = result.get("operation") == "encrypt"
    head = verdict(result, summary)

    section_heading("✓", f"Hasil {result.get('operation_label', '').lower()}",
                    f"Batch {result.get('batch_id', '-')} · dimulai "
                    f"{format_friendly_timestamp(result.get('started_at'))}")
    verdict_banner(head["tone"], head["title"], head["detail"])

    stat_grid(
        [
            {"label": "Jumlah file", "value": summary["total_files"], "tone": "accent",
             "hint": f"{len(summary['formats'])} format berbeda"},
            {"label": "Berhasil", "value": summary["succeeded"], "tone": "good",
             "hint": f"{summary['success_rate'] * 100:.0f}% sukses"},
            {"label": "Gagal", "value": summary["failed"],
             "tone": "bad" if summary["failed"] else "info"},
            {"label": "Total ukuran awal" if is_encrypt else "Total dipulihkan",
             "value": format_file_size(summary["original_bytes"]), "tone": "violet",
             "hint": (f"jadi {format_file_size(summary['total_output_bytes'])} .rsadoc"
                      if is_encrypt else
                      f"dari {format_file_size(summary['total_input_bytes'])} .rsadoc")},
            {"label": "Total waktu proses", "value": format_duration(summary["processing_seconds"]),
             "tone": "info", "hint": f"rata-rata {format_duration(summary['average_seconds'])}/file"},
            {"label": "Throughput",
             "value": format_throughput(summary["original_bytes"], summary["processing_seconds"]),
             "tone": "accent", "hint": "data dokumen per detik"},
        ]
    )

    _download_row(result, exports, key_prefix)

    section_heading(None, "Kesimpulan" if not is_encrypt else "Ringkasan analisis")
    conclusion_card(build_conclusion(result, summary))

    tab_names = ["Detail per file", "Waktu per tahap", "Ukuran file"]
    if not is_encrypt:
        tab_names.append("Verifikasi integritas")
    tabs = st.tabs(tab_names)

    with tabs[0]:
        st.caption(
            "Waktu upload = saat file diterima aplikasi. Mulai/selesai proses "
            "dicatat per file dengan presisi milidetik (waktu lokal)."
        )
        rows = _detail_rows(result)
        max_duration = max((row["Durasi (ms)"] or 0 for row in rows), default=0) or 1
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            column_config={
                "No": st.column_config.NumberColumn(width="small", format="%02d"),
                "Durasi (ms)": st.column_config.ProgressColumn(
                    format="%.2f ms", min_value=0, max_value=max_duration,
                ),
            },
        )

    with tabs[1]:
        chart = stage_breakdown_chart(result)
        if chart is None:
            st.info("Tidak ada file yang berhasil, jadi tidak ada rincian waktu.")
        else:
            st.altair_chart(chart, theme=None, width="stretch")
            st.markdown("**Porsi waktu seluruh batch per tahap**")
            stage_labels = result.get("stage_labels", {})
            segmented_bar(
                [
                    (label, summary["stage_shares"].get(name, 0.0), palette()["stages"][i % 5])
                    for i, (name, label) in enumerate(stage_labels.items())
                ]
            )
            st.write("")
            column_config = {
                f"{label} (ms)": st.column_config.NumberColumn(format="%.3f")
                for label in stage_labels.values()
            }
            column_config["Total (ms)"] = st.column_config.NumberColumn(format="%.3f")
            st.dataframe(
                _stage_rows(result),
                hide_index=True,
                width="stretch",
                column_config=column_config,
            )
            if result.get("operation") == "decrypt":
                st.caption(
                    "Buka Private Key hanya terjadi sekali per RSA Key dalam satu batch "
                    "(file berikutnya memakai key yang sudah terbuka, jadi 0 ms)."
                )

    with tabs[2]:
        chart = size_comparison_chart(result)
        if chart is None:
            st.info("Tidak ada file yang berhasil diproses.")
        else:
            st.altair_chart(chart, theme=None, width="stretch")
            st.caption(
                "Paket .rsadoc lebih besar sekitar 33% karena ciphertext di-encode "
                "Base64 agar bisa disimpan sebagai teks JSON."
            )

    if not is_encrypt:
        with tabs[3]:
            st.caption(
                "Tag AES-GCM membuktikan ciphertext dan metadata tidak diubah. "
                "SHA-256 hasil dekripsi dibandingkan dengan SHA-256 dokumen asli "
                "yang disimpan terenkripsi di dalam paket. Durasi enkripsi diambil "
                "dari activity log (kosong jika paket dibuat di perangkat lain)."
            )
            rows = _integrity_rows(result)
            if rows:
                st.dataframe(
                    rows,
                    hide_index=True,
                    width="stretch",
                    column_config={
                        "SHA-256 hasil dekripsi": st.column_config.TextColumn(width="large"),
                        "Durasi enkripsi (ms)": st.column_config.NumberColumn(format="%.2f"),
                        "Durasi dekripsi (ms)": st.column_config.NumberColumn(format="%.2f"),
                    },
                )
            else:
                st.info("Belum ada file yang berhasil didekripsi.")
