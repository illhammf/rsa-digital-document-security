import tempfile
import time

from pathlib import Path

import streamlit as st

from src.decryption_service import (
    decrypt_document,
    get_encrypted_document_info,
)
from src.key_manager import list_key_pairs, load_private_key
from src.services.activity_service import log_activity
from src.services.document_limits import (
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    format_file_size,
)
from src.ui.components import render_page_header


def render():
    render_page_header(
        "Recovery",
        "Decrypt Document",
        "Baca key_id dari paket .rsadoc lalu buka dokumen menggunakan Private Key yang sesuai.",
    )

    uploaded = st.file_uploader(
        "Pilih file .rsadoc",
        type=["rsadoc"],
        key="decrypt_document_upload",
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )

    if uploaded is None:
        st.caption(
            f"Ukuran maksimum upload: {MAX_UPLOAD_SIZE_MB} MB."
        )
        return

    if uploaded.size > MAX_UPLOAD_SIZE_BYTES:
        st.error(f"Ukuran file melebihi batas {MAX_UPLOAD_SIZE_MB} MB.")
        return

    password = st.text_input(
        "Password Private Key",
        type="password",
        key="decrypt_private_password",
    )

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        encrypted_path = temp_path / "uploaded.rsadoc"
        encrypted_path.write_bytes(uploaded.getvalue())

        try:
            package_info = get_encrypted_document_info(encrypted_path)
        except Exception as error:
            st.error(f"Paket terenkripsi tidak valid: {error}")
            return

    key_id = package_info["key_id"]
    recorded_original_size = package_info["original_size_bytes"]
    with st.container(border=True):
        st.markdown("#### Informasi file")
        info_col1, info_col2 = st.columns(2)
        info_col1.metric(
            "Ukuran paket .rsadoc",
            format_file_size(uploaded.size),
        )
        info_col2.metric(
            "Ukuran asli tercatat",
            (
                format_file_size(recorded_original_size)
                if recorded_original_size is not None
                else "Tidak tercatat"
            ),
        )
        st.caption(
            f"Nama file asli: {package_info['original_filename'] or 'Tidak tercatat'}"
        )
        st.caption(
            "Ukuran asli tercatat berasal dari metadata paket; ukuran hasil "
            "setelah dekripsi adalah ukuran aktual."
        )

    available_keys = [
        item["key_id"]
        for item in list_key_pairs()
        if item["available"]
    ]
    if not available_keys:
        st.warning("Tidak ada pasangan RSA Key yang tersedia.")
        return

    if key_id:
        if key_id not in available_keys:
            st.error("RSA Key yang tercatat pada paket tidak ditemukan atau telah dihapus.")
            st.caption(f"Key ID yang diperlukan: `{key_id}`")
            return
        selected_id = key_id
        st.info(f"RSA Key paket: `{selected_id}`")
    else:
        st.warning(
            "Paket lama tidak memiliki key_id. Pilih secara manual "
            "hanya jika Anda yakin pasangan key tersebut digunakan."
        )
        selected_id = st.selectbox(
            "RSA Key yang digunakan saat enkripsi",
            options=available_keys,
            key="legacy_manual_key",
        )

    st.write("")
    if st.button(
        "Mulai Dekripsi",
        width="stretch",
        type="primary",
    ):
        if not password:
            st.warning("Masukkan password Private Key.")
            return

        started_at = time.perf_counter()
        try:
            private_key = load_private_key(selected_id, password)
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                encrypted_path = temp_path / "uploaded.rsadoc"
                output_dir = temp_path / "decrypted"
                encrypted_path.write_bytes(uploaded.getvalue())

                with st.spinner("Mendekripsi dokumen..."):
                    output_path = decrypt_document(
                        encrypted_path,
                        output_dir,
                        private_key,
                    )
                decrypted_data = output_path.read_bytes()
                original_name = output_path.name

            duration_seconds = time.perf_counter() - started_at
            log_activity(
                "document_decrypted",
                {
                    "key_id": selected_id,
                    "duration_seconds": round(duration_seconds, 6),
                },
            )
            st.success("Autentikasi AES-GCM berhasil. Dokumen dipulihkan.")
            st.metric(
                "Ukuran hasil dekripsi",
                format_file_size(len(decrypted_data)),
            )
            st.caption(
                "Ukuran hasil dekripsi adalah ukuran aktual file yang dipulihkan."
            )
            st.metric("Waktu proses dekripsi", f"{duration_seconds:.3f} detik")
            st.download_button(
                "Download Dokumen",
                data=decrypted_data,
                file_name=original_name,
                mime="application/octet-stream",
                width="stretch",
                type="primary",
            )
        except Exception as error:
            duration_seconds = time.perf_counter() - started_at
            log_activity(
                "operation_failed",
                {
                    "operation": "document_decrypt",
                    "duration_seconds": round(duration_seconds, 6),
                },
            )
            st.metric("Waktu proses hingga gagal", f"{duration_seconds:.3f} detik")
            st.error(f"Dekripsi gagal: {error}")
