import tempfile
import time

from pathlib import Path

import streamlit as st

from src.encryption_service import encrypt_document
from src.file_manager import get_file_category, get_supported_extensions
from src.key_manager import (
    get_active_key_id,
    list_key_pairs,
    load_public_key,
)
from src.services.activity_service import log_activity
from src.ui.components import render_page_header


def render():
    render_page_header(
        "Protection",
        "Encrypt Document",
        "Enkripsi file dengan AES-256-GCM dan amankan AES Key menggunakan RSA-2048.",
    )

    keys = [
        item for item in list_key_pairs()
        if item["available"] and not item["is_archived"]
    ]
    if not keys:
        st.warning("Belum ada RSA Key tersedia untuk enkripsi.")
        return

    key_ids = [item["key_id"] for item in keys]
    active_id = get_active_key_id()
    selected_id = st.selectbox(
        "RSA Key untuk enkripsi",
        options=key_ids,
        index=key_ids.index(active_id) if active_id in key_ids else 0,
    )

    supported = [
        extension.replace(".", "")
        for extension in get_supported_extensions()
    ]
    uploaded = st.file_uploader(
        "Pilih dokumen",
        type=supported,
        key="encrypt_document_upload",
    )

    if uploaded is None:
        st.caption("Format yang didukung: TXT, PDF, DOC, DOCX, gambar, audio, dan video.")
        return

    category = get_file_category(uploaded.name)
    col1, col2, col3 = st.columns(3)
    col1.metric("Nama File", uploaded.name)
    col2.metric("Kategori", category)
    col3.metric("Ukuran", f"{uploaded.size / 1024:.2f} KB")

    st.write("")
    st.info("Satu AES Key acak baru akan dibuat untuk dokumen ini.")

    if st.button(
        "Mulai Enkripsi",
        width="stretch",
        type="primary",
    ):
        started_at = time.perf_counter()
        try:
            public_key = load_public_key(selected_id)
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                input_path = temp_path / uploaded.name
                output_path = temp_path / f"{uploaded.name}.rsadoc"
                input_path.write_bytes(uploaded.getvalue())

                with st.spinner("Mengenkripsi dokumen..."):
                    encrypt_document(
                        input_path,
                        output_path,
                        public_key,
                        key_id=selected_id,
                    )
                encrypted_data = output_path.read_bytes()

            duration_seconds = time.perf_counter() - started_at
            log_activity(
                "document_encrypted",
                {
                    "key_id": selected_id,
                    "category": category,
                    "duration_seconds": round(duration_seconds, 6),
                },
            )
            st.success("Dokumen berhasil dienkripsi.")
            st.metric("Waktu proses enkripsi", f"{duration_seconds:.3f} detik")
            st.download_button(
                "Download .rsadoc",
                data=encrypted_data,
                file_name=f"{uploaded.name}.rsadoc",
                mime="application/json",
                width="stretch",
                type="primary",
            )
        except Exception as error:
            duration_seconds = time.perf_counter() - started_at
            log_activity(
                "operation_failed",
                {
                    "operation": "document_encrypt",
                    "duration_seconds": round(duration_seconds, 6),
                },
            )
            st.metric("Waktu proses hingga gagal", f"{duration_seconds:.3f} detik")
            st.error(f"Enkripsi gagal: {error}")
