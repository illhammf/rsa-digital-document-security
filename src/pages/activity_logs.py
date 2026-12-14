from datetime import datetime

import streamlit as st

from src.services.activity_service import get_activity, get_batch_results
from src.services.analysis_service import summarize
from src.services.document_limits import (
    format_duration,
    format_file_size,
    format_friendly_timestamp,
    format_local_timestamp,
)
from src.services.report_service import (
    create_report_archive,
    generate_report_csv,
    generate_report_pdf,
)
from src.ui.components import empty_state, render_page_header, section_heading, stat_grid
from src.ui.results import render_batch_result


ACTION_LABELS = {
    "document_encrypted": "Enkripsi dokumen",
    "document_decrypted": "Dekripsi dokumen",
    "operation_failed": "Proses gagal",
    "rsa_key_created": "RSA Key dibuat",
    "active_key_changed": "Active Key diganti",
    "rsa_key_archived": "RSA Key diarsipkan",
    "rsa_key_unarchived": "RSA Key dipulihkan",
    "rsa_key_deleted": "RSA Key dihapus",
}


@st.fragment(run_every="5s")
def _render_live_activity():
    activities = [
        item for item in get_activity()
        if item.get("action") != "batch_completed"
    ]
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    st.caption(f"Diperbarui otomatis setiap 5 detik · waktu lokal {now}")

    count = lambda action: sum(1 for item in activities if item.get("action") == action)  # noqa: E731
    stat_grid(
        [
            {"label": "Enkripsi berhasil", "value": count("document_encrypted"), "tone": "accent"},
            {"label": "Dekripsi berhasil", "value": count("document_decrypted"), "tone": "info"},
            {"label": "Proses gagal", "value": count("operation_failed"),
             "tone": "bad" if count("operation_failed") else "good"},
            {"label": "Total aktivitas", "value": len(activities), "tone": "violet"},
        ]
    )

    selected_filter = st.segmented_control(
        "Filter aktivitas",
        options=["Semua", "Enkripsi", "Dekripsi", "Key", "Gagal"],
        default="Semua",
        key="activity_log_filter",
    )
    rows = []
    for item in activities:
        action = item.get("action", "unknown")
        if selected_filter == "Enkripsi" and action != "document_encrypted":
            continue
        if selected_filter == "Dekripsi" and action != "document_decrypted":
            continue
        if selected_filter == "Key" and not (
            action.startswith("rsa_key_") or action == "active_key_changed"
        ):
            continue
        if selected_filter == "Gagal" and action != "operation_failed":
            continue

        details = item.get("details") if isinstance(item.get("details"), dict) else {}
        duration = details.get("duration_seconds")
        rows.append(
            {
                "Waktu": format_local_timestamp(item.get("timestamp")),
                "Aktivitas": ACTION_LABELS.get(action, action),
                "Status": "❌ Gagal" if action == "operation_failed" else "✅ Berhasil",
                "File": details.get("filename", "-"),
                "Ukuran masuk": (
                    format_file_size(details["input_size_bytes"])
                    if isinstance(details.get("input_size_bytes"), int) else "-"
                ),
                "Ukuran keluar": (
                    format_file_size(details["output_size_bytes"])
                    if isinstance(details.get("output_size_bytes"), int) else "-"
                ),
                "Durasi": format_duration(duration) if isinstance(duration, (int, float)) else "-",
                "Keterangan": details.get("error", "-"),
                "RSA Key": details.get("key_id", "-"),
                "Batch ID": details.get("batch_id", "-"),
            }
        )

    if not rows:
        empty_state("Belum ada aktivitas", "Tidak ada aktivitas untuk filter ini.")
        return
    st.dataframe(rows, hide_index=True, width="stretch", height=420)


def _batch_label(result: dict) -> str:
    summary = summarize(result)
    return (
        f"{result.get('operation_label', '-')} · "
        f"{format_friendly_timestamp(result.get('started_at'))} · "
        f"{summary['succeeded']}/{summary['total_files']} berhasil · "
        f"{result.get('batch_id', '-')}"
    )


def _render_batch_history():
    batches = get_batch_results()
    if not batches:
        empty_state(
            "Belum ada batch tersimpan",
            "Setelah enkripsi/dekripsi batch selesai, hasil analisisnya tersimpan di sini.",
        )
        return

    by_id = {result.get("batch_id"): result for result in batches}
    selected_id = st.selectbox(
        "Pilih batch",
        options=list(by_id),
        format_func=lambda batch_id: _batch_label(by_id[batch_id]),
        key="activity_report_batch",
    )
    result = by_id[selected_id]
    # File hasil tidak disimpan di server, jadi ZIP berisi laporan saja.
    exports = {
        "pdf": lambda: generate_report_pdf(result),
        "csv": lambda: generate_report_csv(result),
        "zip": lambda: create_report_archive(result, None),
        "has_files": False,
    }
    render_batch_result(result, exports, key_prefix=f"history_{selected_id}")


def render():
    render_page_header(
        "Audit trail",
        "Activity & Reports",
        "Pantau setiap operasi kriptografi dan buka kembali hasil analisis batch "
        "sebelumnya, lengkap dengan laporan PDF/CSV yang bisa diunduh ulang.",
        highlight="Reports",
    )
    tab_history, tab_log = st.tabs(["Riwayat batch & laporan", "Log aktivitas (live)"])
    with tab_history:
        _render_batch_history()
    with tab_log:
        section_heading(None, "Log aktivitas")
        _render_live_activity()
