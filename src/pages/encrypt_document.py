import tempfile
import time

from pathlib import Path

import streamlit as st

from src.encryption_service import encrypt_document
from src.encryption_service import get_max_plaintext_size
from src.file_manager import (
    SUPPORTED_FILES,
    get_file_category,
    get_supported_extensions,
)
from src.key_manager import (
    get_active_key_id,
    list_key_pairs,
    load_public_key,
)
from src.services.activity_service import log_activity
from src.services.document_limits import (
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    format_file_size,
)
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
    st.markdown("#### Format yang didukung")
    format_columns = st.columns(4)
    for column, (category_name, extensions) in zip(
        format_columns,
        SUPPORTED_FILES.items(),
    ):
        column.markdown(f"**{category_name}**")
        column.caption(
            " · ".join(
                extension.lstrip(".").upper()
                for extension in sorted(extensions)
            )
        )

    uploaded = st.file_uploader(
        "Pilih dokumen",
        type=supported,
        key="encrypt_document_upload",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )

    if uploaded is None:
        st.caption(f"Ukuran maksimum upload: {MAX_UPLOAD_SIZE_MB} MB.")
        return

    if uploaded.size > MAX_UPLOAD_SIZE_BYTES:
        st.error(f"Ukuran file melebihi batas {MAX_UPLOAD_SIZE_MB} MB.")
        return

    category = get_file_category(uploaded.name)
    col1, col2, col3 = st.columns(3)
    col1.metric("Nama File", uploaded.name)
    col2.metric("Kategori", category)
    col3.metric("Ukuran file asli", format_file_size(uploaded.size))

    try:
        public_key = load_public_key(selected_id)
        max_plaintext_size = get_max_plaintext_size(
            uploaded.name,
            public_key,
            selected_id,
        )
    except Exception as error:
        st.error(f"Tidak dapat memeriksa RSA Key yang dipilih: {error}")
        return

    st.caption(
        f"Batas upload berlaku untuk file asli dan paket .rsadoc. "
        f"Agar hasil enkripsi bisa diunggah kembali, ukuran file asli "
        f"maksimal {format_file_size(max_plaintext_size)} karena overhead Base64."
    )
    if uploaded.size > max_plaintext_size:
        st.warning(
            "File ini masih di bawah batas upload, tetapi terlalu besar "
            "agar paket .rsadoc hasilnya tetap maksimal 10 MB. "
            "Pilih file yang lebih kecil."
        )
        return

    st.write("")
    st.info("Satu AES Key acak baru akan dibuat untuk dokumen ini.")

    if st.button(
        "Mulai Enkripsi",
        width="stretch",
        type="primary",
    ):
        started_at = time.perf_counter()
        try:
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
            size_col1, size_col2 = st.columns(2)
            size_col1.metric(
                "Ukuran file asli",
                format_file_size(uploaded.size),
            )
            size_col2.metric(
                "Ukuran paket .rsadoc",
                format_file_size(len(encrypted_data)),
            )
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
