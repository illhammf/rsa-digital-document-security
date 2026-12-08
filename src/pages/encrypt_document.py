import tempfile
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from src.encryption_service import (
    encrypt_document,
    get_max_plaintext_size,
)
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
from src.services.batch_report_service import (
    create_batch_archive,
    generate_batch_report_pdf,
)
from src.services.document_limits import (
    MAX_BATCH_FILES,
    MAX_UPLOAD_SIZE_BYTES,
    MAX_UPLOAD_SIZE_MB,
    format_file_size,
    format_local_timestamp,
)
from src.ui.components import render_page_header


def _clear_batch_result():
    st.session_state.pop("encrypt_batch_result", None)


def _render_batch_result(result: dict):
    records = result["records"]
    succeeded = sum(1 for item in records if item["status"] == "success")
    failed = len(records) - succeeded

    st.markdown("### Hasil batch")
    metric1, metric2, metric3 = st.columns(3)
    metric1.metric("Jumlah file", len(records))
    metric2.metric("Berhasil", succeeded)
    metric3.metric("Gagal", failed)

    display_rows = [
        {
            "File": item["filename"],
            "Status": "Berhasil" if item["status"] == "success" else "Gagal",
            "Ukuran asli": (
                format_file_size(item["input_size_bytes"])
                if item.get("input_size_bytes") is not None
                else "-"
            ),
            "Ukuran .rsadoc": (
                format_file_size(item["output_size_bytes"])
                if item.get("output_size_bytes") is not None
                else "-"
            ),
            "Durasi": f"{item['duration_seconds']:.3f} detik",
            "Waktu": format_local_timestamp(item["timestamp"]),
        }
        for item in records
    ]
    st.dataframe(
        display_rows,
        hide_index=True,
        width="stretch",
        alt="Hasil enkripsi per file, termasuk status, ukuran, durasi, dan waktu proses",
    )

    if result["archive"]:
        st.download_button(
            "Download semua paket terenkripsi (.zip)",
            data=result["archive"],
            file_name=f"encrypted_{result['batch_id']}.zip",
            mime="application/zip",
            key="download_encrypted_batch",
            on_click="ignore",
            width="stretch",
            type="primary",
        )
    st.download_button(
        "Download laporan batch (PDF)",
        data=result["report"],
        file_name=f"encryption_report_{result['batch_id']}.pdf",
        mime="application/pdf",
        key="download_encryption_report",
        on_click="ignore",
        width="stretch",
    )


def render():
    render_page_header(
        "Protection",
        "Encrypt documents",
        "Enkripsi hingga 10 dokumen sekaligus. Setiap file menggunakan AES-256-GCM "
        "dan AES Key-nya diamankan dengan RSA-2048.",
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
        extension.removeprefix(".")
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

    uploaded_files = st.file_uploader(
        "Pilih dokumen",
        type=supported,
        accept_multiple_files=True,
        key="encrypt_batch_upload",
        on_change=_clear_batch_result,
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    if not uploaded_files:
        st.caption(
            f"Pilih maksimal {MAX_BATCH_FILES} file. Batas setiap file "
            f"{MAX_UPLOAD_SIZE_MB} MB."
        )
        return

    if len(uploaded_files) > MAX_BATCH_FILES:
        st.error(f"Maksimal {MAX_BATCH_FILES} file untuk satu batch.")
        return

    oversized = [
        item.name for item in uploaded_files
        if item.size > MAX_UPLOAD_SIZE_BYTES
    ]
    if oversized:
        st.error(
            f"Setiap file harus berukuran maksimal {MAX_UPLOAD_SIZE_MB} MB: "
            + ", ".join(oversized)
        )
        return

    try:
        public_key = load_public_key(selected_id)
        file_details = []
        for item in uploaded_files:
            category = get_file_category(item.name)
            max_size = get_max_plaintext_size(
                item.name,
                public_key,
                selected_id,
            )
            file_details.append(
                {
                    "file": item,
                    "category": category,
                    "max_plaintext_size": max_size,
                }
            )
    except Exception as error:
        st.error(f"Tidak dapat memeriksa RSA Key atau format file: {error}")
        return

    too_large_for_package = [
        item["file"].name
        for item in file_details
        if item["file"].size > item["max_plaintext_size"]
    ]
    if too_large_for_package:
        st.warning(
            "File berikut terlalu besar untuk menghasilkan paket .rsadoc "
            "di bawah batas 10 MB: " + ", ".join(too_large_for_package)
        )
        return

    st.caption(
        f"Setiap file dan setiap paket hasil dibatasi maksimal "
        f"{MAX_UPLOAD_SIZE_MB} MB. Ukuran total batch dapat mencapai "
        f"{MAX_BATCH_FILES} file × {MAX_UPLOAD_SIZE_MB} MB."
    )
    st.dataframe(
        [
            {
                "Nama file": item["file"].name,
                "Kategori": item["category"],
                "Ukuran asli": format_file_size(item["file"].size),
            }
            for item in file_details
        ],
        hide_index=True,
        width="stretch",
        alt="Daftar dokumen yang dipilih untuk enkripsi",
    )

    if st.button(
        f"Enkripsi {len(file_details)} file",
        width="stretch",
        type="primary",
        key="start_encrypt_batch",
    ):
        batch_id = uuid.uuid4().hex[:12]
        records = []
        encrypted_outputs = []
        progress = st.progress(0, text="Menyiapkan batch...")

        for index, item in enumerate(file_details, start=1):
            uploaded = item["file"]
            started_at = time.perf_counter()
            timestamp = datetime.now(timezone.utc).isoformat()
            try:
                with tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    input_path = temp_path / Path(uploaded.name).name
                    output_path = temp_path / f"{input_path.name}.rsadoc"
                    input_path.write_bytes(uploaded.getvalue())

                    with st.spinner(f"Mengenkripsi {uploaded.name}..."):
                        encrypt_document(
                            input_path,
                            output_path,
                            public_key,
                            key_id=selected_id,
                        )
                    encrypted_data = output_path.read_bytes()

                duration = time.perf_counter() - started_at
                timestamp = datetime.now(timezone.utc).isoformat()
                record = {
                    "filename": uploaded.name,
                    "status": "success",
                    "timestamp": timestamp,
                    "input_size_bytes": uploaded.size,
                    "output_size_bytes": len(encrypted_data),
                    "duration_seconds": duration,
                    "key_id": selected_id,
                }
                records.append(record)
                encrypted_outputs.append(
                    (f"{uploaded.name}.rsadoc", encrypted_data)
                )
                try:
                    log_activity(
                        "document_encrypted",
                        {
                            "batch_id": batch_id,
                            "filename": uploaded.name,
                            "status": "success",
                            "key_id": selected_id,
                            "category": item["category"],
                            "input_size_bytes": uploaded.size,
                            "output_size_bytes": len(encrypted_data),
                            "duration_seconds": round(duration, 6),
                        },
                    )
                except OSError as log_error:
                    st.warning(f"Hasil enkripsi tercatat, tetapi log gagal: {log_error}")
                st.success(f"Berhasil dienkripsi: {uploaded.name}")
            except Exception as error:
                duration = time.perf_counter() - started_at
                records.append(
                    {
                        "filename": uploaded.name,
                        "status": "failed",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "input_size_bytes": uploaded.size,
                        "output_size_bytes": None,
                        "duration_seconds": duration,
                        "key_id": selected_id,
                    }
                )
                try:
                    log_activity(
                        "operation_failed",
                        {
                            "batch_id": batch_id,
                            "operation": "document_encrypt",
                            "filename": uploaded.name,
                            "status": "failed",
                            "key_id": selected_id,
                            "input_size_bytes": uploaded.size,
                            "duration_seconds": round(duration, 6),
                        },
                    )
                except OSError as log_error:
                    st.warning(f"Log kegagalan tidak dapat disimpan: {log_error}")
                st.error(f"Gagal mengenkripsi {uploaded.name}: {error}")

            progress.progress(
                index / len(file_details),
                text=f"Selesai {index} dari {len(file_details)} file",
            )

        result = {
            "batch_id": batch_id,
            "key_id": selected_id,
            "records": records,
            "archive": create_batch_archive(encrypted_outputs)
            if encrypted_outputs
            else None,
            "report": generate_batch_report_pdf(
                batch_id,
                "Enkripsi",
                records,
            ),
            "signature": tuple(
                (item["file"].name, item["file"].size)
                for item in file_details
            ),
        }
        st.session_state["encrypt_batch_result"] = result

    result = st.session_state.get("encrypt_batch_result")
    current_signature = tuple(
        (item["file"].name, item["file"].size)
        for item in file_details
    )
    if (
        result
        and result["key_id"] == selected_id
        and result["signature"] == current_signature
    ):
        _render_batch_result(result)
