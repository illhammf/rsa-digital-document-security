from datetime import datetime

import streamlit as st

from src.services.activity_service import get_activity
from src.services.batch_report_service import generate_batch_report_pdf
from src.services.document_limits import (
    format_file_size,
    format_local_timestamp,
)
from src.ui.components import render_page_header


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


def _format_timestamp(value: str) -> str:
    return format_local_timestamp(value)


@st.fragment(run_every="5s")
def _render_live_activity():
    activities = get_activity()
    now = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S")
    st.caption(f"Diperbarui otomatis setiap 5 detik · Waktu lokal: {now}")

    encrypted = sum(
        1 for item in activities
        if item.get("action") == "document_encrypted"
    )
    decrypted = sum(
        1 for item in activities
        if item.get("action") == "document_decrypted"
    )
    failed = sum(
        1 for item in activities
        if item.get("action") == "operation_failed"
    )
    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Enkripsi berhasil", encrypted)
    metric2.metric("Dekripsi berhasil", decrypted)
    metric3.metric("Proses gagal", failed)

    selected_filter = st.segmented_control(
        "Filter aktivitas",
        options=["Semua", "Enkripsi", "Dekripsi", "Key", "Gagal"],
        default="Semua",
        key="activity_log_filter",
    )
    filtered = []
    for item in activities:
        action = item.get("action", "unknown")
        if selected_filter == "Enkripsi" and action != "document_encrypted":
            continue
        if selected_filter == "Dekripsi" and action != "document_decrypted":
            continue
        if selected_filter == "Key" and not action.startswith("rsa_key_") and action != "active_key_changed":
            continue
        if selected_filter == "Gagal" and action != "operation_failed":
            continue

        details = item.get("details", {})
        if not isinstance(details, dict):
            details = {}
        duration = details.get("duration_seconds")
        filtered.append(
            {
                "Waktu": _format_timestamp(item.get("timestamp", "")),
                "Aktivitas": ACTION_LABELS.get(action, action),
                "Status": (
                    "Gagal"
                    if action == "operation_failed"
                    or details.get("status") == "failed"
                    else "Berhasil"
                ),
                "File": details.get("filename", "—"),
                "Ukuran masuk": (
                    format_file_size(details["input_size_bytes"])
                    if isinstance(details.get("input_size_bytes"), int)
                    else "—"
                ),
                "Ukuran keluar": (
                    format_file_size(details["output_size_bytes"])
                    if isinstance(details.get("output_size_bytes"), int)
                    else "—"
                ),
                "Durasi": (
                    f"{duration:.3f} detik"
                    if isinstance(duration, (int, float))
                    else "—"
                ),
                "RSA Key": details.get("key_id", "—"),
                "Batch ID": details.get("batch_id", "—"),
            }
        )

    st.markdown("### Riwayat aktivitas")
    if not filtered:
        st.info("Belum ada aktivitas pada filter ini.")
        return

    st.dataframe(
        filtered,
        hide_index=True,
        width="stretch",
        height=520,
        alt="Riwayat aktivitas kriptografi beserta waktu, file, ukuran, dan durasi",
    )

    batches = {}
    for item in activities:
        details = item.get("details", {})
        if not isinstance(details, dict) or not details.get("batch_id"):
            continue
        batches.setdefault(details["batch_id"], []).append(item)

    if batches:
        st.markdown("### Laporan batch")
        batch_ids = list(batches)

        def batch_label(batch_id):
            batch_items = batches[batch_id]
            return f"{batch_id} · {len(batch_items)} file"

        selected_batch = st.selectbox(
            "Pilih batch untuk mengunduh laporan",
            options=batch_ids,
            format_func=batch_label,
            key="activity_report_batch",
        )
        batch_items = batches[selected_batch]
        batch_records = []
        operation = "Enkripsi"
        for item in batch_items:
            details = item.get("details", {})
            if not isinstance(details, dict):
                details = {}
            if (
                item.get("action") == "document_decrypted"
                or details.get("operation") == "document_decrypt"
            ):
                operation = "Dekripsi"
            batch_records.append(
                {
                    "filename": details.get("filename", "-"),
                    "status": (
                        "failed"
                        if item.get("action") == "operation_failed"
                        or details.get("status") == "failed"
                        else "success"
                    ),
                    "timestamp": item.get("timestamp"),
                    "input_size_bytes": details.get("input_size_bytes"),
                    "output_size_bytes": details.get("output_size_bytes"),
                    "duration_seconds": details.get("duration_seconds", 0),
                    "key_id": details.get("key_id"),
                }
            )

        report = generate_batch_report_pdf(
            selected_batch,
            operation,
            batch_records,
        )
        safe_batch_id = "".join(
            char for char in selected_batch
            if char.isalnum() or char in "-_"
        )[:40] or "batch"
        st.download_button(
            "Download laporan PDF",
            data=report,
            file_name=f"activity_report_{safe_batch_id}.pdf",
            mime="application/pdf",
            key=f"activity_report_download_{safe_batch_id}",
            on_click="ignore",
        )


def render():
    render_page_header(
        "Audit trail",
        "Activity logs",
        "Pantau hasil operasi, ukuran dokumen, durasi, dan waktu proses. "
        "Data diperbarui otomatis.",
    )
    _render_live_activity()
