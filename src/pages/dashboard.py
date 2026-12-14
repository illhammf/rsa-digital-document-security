import streamlit as st

from src.key_manager import get_active_key_id, list_key_pairs
from src.services.activity_service import get_activity, get_activity_summary
from src.services.document_limits import format_duration, format_local_timestamp
from src.ui.components import (
    empty_state,
    pipeline,
    render_page_header,
    section_heading,
    stat_grid,
)


ACTION_LABELS = {
    "document_encrypted": "Enkripsi dokumen",
    "document_decrypted": "Dekripsi dokumen",
    "operation_failed": "Proses gagal",
    "batch_completed": "Batch selesai",
    "rsa_key_created": "RSA Key dibuat",
    "active_key_changed": "Active Key diganti",
    "rsa_key_archived": "RSA Key diarsipkan",
    "rsa_key_unarchived": "RSA Key dipulihkan",
    "rsa_key_deleted": "RSA Key dihapus",
}


def _page_link(name: str, label: str, icon: str):
    from src.navigation import get_page

    page = get_page(name)
    if page is not None:
        st.page_link(page, label=label, icon=icon, width="stretch")


def render():
    render_page_header(
        "Overview",
        "Security Dashboard",
        "Ringkasan RSA Key, aktivitas kriptografi, dan alur hybrid encryption "
        "yang dipakai aplikasi ini.",
        highlight="Dashboard",
        chips=[
            "<b>RSA-2048</b> OAEP-SHA256",
            "<b>AES-256</b> GCM",
            "<b>SHA-256</b> verifikasi",
            "Batch <b>10 file</b>",
        ],
    )

    keys = list_key_pairs()
    active_id = get_active_key_id()
    summary = get_activity_summary()
    archived = sum(1 for item in keys if item["is_archived"])

    stat_grid(
        [
            {"label": "RSA Key", "value": len(keys), "tone": "violet",
             "hint": f"{archived} diarsipkan" if archived else "semua aktif dipakai"},
            {"label": "Active Key", "value": "Siap" if active_id else "Belum ada",
             "tone": "good" if active_id else "warn",
             "hint": f"{active_id[:12]}…" if active_id else "buat di Key Management"},
            {"label": "Dokumen dienkripsi", "value": summary["encrypted"], "tone": "accent"},
            {"label": "Dokumen didekripsi", "value": summary["decrypted"], "tone": "info"},
            {"label": "Proses gagal", "value": summary["failed"],
             "tone": "bad" if summary["failed"] else "good"},
            {"label": "Batch tercatat", "value": summary["batches"], "tone": "violet",
             "hint": "laporan bisa diunduh ulang"},
        ]
    )

    section_heading(None, "Mulai cepat")
    col1, col2, col3 = st.columns(3)
    with col1:
        _page_link("encrypt", "Enkripsi batch dokumen", ":material/lock:")
    with col2:
        _page_link("decrypt", "Dekripsi & verifikasi", ":material/lock_open:")
    with col3:
        _page_link("activity", "Riwayat & laporan", ":material/monitoring:")

    section_heading(None, "Alur hybrid encryption")
    pipeline(
        [
            ("Dokumen", "PDF, gambar, audio, video, dll."),
            ("AES-256-GCM", "Isi dienkripsi dengan key acak"),
            ("RSA-OAEP", "AES key dikunci Public Key"),
            (".rsadoc", "Paket + metadata terautentikasi"),
            ("Verifikasi", "Tag GCM + SHA-256 saat dekripsi"),
        ]
    )

    section_heading(None, "Aktivitas terakhir")
    activities = [item for item in get_activity() if item.get("action") != "batch_completed"]
    if not activities:
        empty_state("Belum ada aktivitas", "Aktivitas enkripsi, dekripsi, dan RSA Key akan muncul di sini.")
        return

    rows = []
    for item in activities[:8]:
        details = item.get("details") if isinstance(item.get("details"), dict) else {}
        action = item.get("action", "-")
        rows.append(
            {
                "Waktu": format_local_timestamp(item.get("timestamp")),
                "Aktivitas": ACTION_LABELS.get(action, action),
                "File": details.get("filename", "-"),
                "Durasi": (
                    format_duration(details["duration_seconds"])
                    if isinstance(details.get("duration_seconds"), (int, float)) else "-"
                ),
                "RSA Key": details.get("key_id", "-"),
                "Status": "❌ Gagal" if action == "operation_failed" else "✅ Berhasil",
            }
        )
    st.dataframe(rows, hide_index=True, width="stretch")
