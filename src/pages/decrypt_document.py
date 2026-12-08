import tempfile
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path

import streamlit as st

from src.decryption_service import (
    decrypt_document,
    get_encrypted_document_info,
)
from src.key_manager import list_key_pairs, load_private_key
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
    st.session_state.pop("decrypt_batch_result", None)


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
            "File asli": item["filename"],
            "Status": "Berhasil" if item["status"] == "success" else "Gagal",
            "Ukuran .rsadoc": (
                format_file_size(item["input_size_bytes"])
                if item.get("input_size_bytes") is not None
                else "-"
            ),
            "Ukuran hasil": (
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
        alt="Hasil dekripsi per file, termasuk status, ukuran, durasi, dan waktu proses",
    )

    if result["archive"]:
        st.download_button(
            "Download semua dokumen hasil (.zip)",
            data=result["archive"],
            file_name=f"decrypted_{result['batch_id']}.zip",
            mime="application/zip",
            key="download_decrypted_batch",
            on_click="ignore",
            width="stretch",
            type="primary",
        )
    st.download_button(
        "Download laporan batch (PDF)",
        data=result["report"],
        file_name=f"decryption_report_{result['batch_id']}.pdf",
        mime="application/pdf",
        key="download_decryption_report",
        on_click="ignore",
        width="stretch",
    )


def render():
    render_page_header(
        "Recovery",
        "Decrypt documents",
        "Pulihkan hingga 10 paket .rsadoc sekaligus. Setiap file diproses "
        "dengan RSA Key yang tercatat pada paket.",
    )

    uploaded_files = st.file_uploader(
        "Pilih file .rsadoc",
        type=["rsadoc"],
        accept_multiple_files=True,
        key="decrypt_batch_upload",
        on_change=_clear_batch_result,
        max_upload_size=MAX_UPLOAD_SIZE_MB,
    )
    if not uploaded_files:
        st.caption(
            f"Pilih maksimal {MAX_BATCH_FILES} file .rsadoc. Batas setiap "
            f"file {MAX_UPLOAD_SIZE_MB} MB."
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

    file_details = []
    for uploaded in uploaded_files:
        info = None
        parse_error = None
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                package_path = Path(temp_dir) / "uploaded.rsadoc"
                package_path.write_bytes(uploaded.getvalue())
                info = get_encrypted_document_info(package_path)
        except Exception as error:
            parse_error = str(error)
        file_details.append(
            {
                "file": uploaded,
                "info": info,
                "parse_error": parse_error,
            }
        )

    st.dataframe(
        [
            {
                "File paket": item["file"].name,
                "Nama file asli": (
                    item["info"]["original_filename"]
                    if item["info"] and item["info"]["original_filename"]
                    else "Metadata tidak tersedia"
                ),
                "Ukuran .rsadoc": format_file_size(item["file"].size),
                "Ukuran asli tercatat": (
                    format_file_size(item["info"]["original_size_bytes"])
                    if item["info"]
                    and item["info"]["original_size_bytes"] is not None
                    else "Tidak tercatat"
                ),
            }
            for item in file_details
        ],
        hide_index=True,
        width="stretch",
        alt="Daftar paket .rsadoc, nama dokumen asli, dan ukuran file",
    )

    available_keys = [
        item["key_id"]
        for item in list_key_pairs()
        if item["available"]
    ]
    selected_keys = {}
    for index, item in enumerate(file_details):
        uploaded = item["file"]
        info = item["info"]
        if item["parse_error"]:
            st.error(
                f"{uploaded.name}: paket tidak valid ({item['parse_error']})."
            )
            continue

        key_id = info["key_id"]
        if key_id:
            if key_id not in available_keys:
                item["parse_error"] = (
                    f"RSA Key pada paket tidak tersedia: {key_id}"
                )
                st.error(f"{uploaded.name}: {item['parse_error']}.")
                continue
            selected_keys[index] = key_id
            st.caption(f"{uploaded.name} → RSA Key `{key_id}`")
        else:
            st.warning(
                f"{uploaded.name} adalah paket lama tanpa key_id. "
                "Pilih key yang digunakan secara manual."
            )
            if available_keys:
                selected_keys[index] = st.selectbox(
                    f"RSA Key untuk {uploaded.name}",
                    options=available_keys,
                    key=f"legacy_decrypt_key_{index}",
                )

    password_by_key = {}
    required_keys = sorted(set(selected_keys.values()))
    if required_keys:
        st.markdown("#### Password Private Key")
        for key_id in required_keys:
            password_by_key[key_id] = st.text_input(
                f"Password untuk {key_id}",
                type="password",
                key=f"batch_decrypt_password_{key_id}",
            )
    elif not all(item["parse_error"] for item in file_details):
        st.warning("Tidak ada RSA Key yang tersedia untuk dekripsi.")
        return

    st.caption(
        "Ukuran asli tercatat adalah metadata paket. Ukuran setelah dekripsi "
        "dihitung dari file hasil yang benar-benar dipulihkan."
    )

    if st.button(
        f"Dekripsi {len(file_details)} file",
        width="stretch",
        type="primary",
        key="start_decrypt_batch",
    ):
        batch_id = uuid.uuid4().hex[:12]
        records = []
        decrypted_outputs = []
        progress = st.progress(0, text="Menyiapkan batch...")

        for index, item in enumerate(file_details):
            uploaded = item["file"]
            started_at = time.perf_counter()
            selected_id = selected_keys.get(index)
            timestamp = datetime.now(timezone.utc).isoformat()
            try:
                if item["parse_error"]:
                    raise ValueError(item["parse_error"])
                if not selected_id:
                    raise ValueError("RSA Key untuk file ini belum dipilih.")
                if not password_by_key.get(selected_id):
                    raise ValueError(
                        f"Masukkan password Private Key untuk {selected_id}."
                    )

                private_key = load_private_key(
                    selected_id,
                    password_by_key[selected_id],
                )
                with tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    package_path = temp_path / "uploaded.rsadoc"
                    output_dir = temp_path / "decrypted"
                    package_path.write_bytes(uploaded.getvalue())
                    with st.spinner(f"Mendekripsi {uploaded.name}..."):
                        output_path = decrypt_document(
                            package_path,
                            output_dir,
                            private_key,
                        )
                    decrypted_data = output_path.read_bytes()
                    original_name = output_path.name

                duration = time.perf_counter() - started_at
                timestamp = datetime.now(timezone.utc).isoformat()
                record = {
                    "filename": original_name,
                    "status": "success",
                    "timestamp": timestamp,
                    "input_size_bytes": uploaded.size,
                    "output_size_bytes": len(decrypted_data),
                    "duration_seconds": duration,
                    "key_id": selected_id,
                }
                records.append(record)
                decrypted_outputs.append((original_name, decrypted_data))
                try:
                    log_activity(
                        "document_decrypted",
                        {
                            "batch_id": batch_id,
                            "filename": original_name,
                            "status": "success",
                            "key_id": selected_id,
                            "input_size_bytes": uploaded.size,
                            "output_size_bytes": len(decrypted_data),
                            "duration_seconds": round(duration, 6),
                        },
                    )
                except OSError as log_error:
                    st.warning(f"Hasil dekripsi tercatat, tetapi log gagal: {log_error}")
                st.success(f"Berhasil didekripsi: {uploaded.name}")
            except Exception as error:
                duration = time.perf_counter() - started_at
                records.append(
                    {
                        "filename": (
                            item["info"]["original_filename"]
                            if item["info"] and item["info"]["original_filename"]
                            else uploaded.name
                        ),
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
                            "operation": "document_decrypt",
                            "filename": uploaded.name,
                            "status": "failed",
                            "key_id": selected_id,
                            "input_size_bytes": uploaded.size,
                            "duration_seconds": round(duration, 6),
                        },
                    )
                except OSError as log_error:
                    st.warning(f"Log kegagalan tidak dapat disimpan: {log_error}")
                st.error(f"Gagal mendekripsi {uploaded.name}: {error}")

            progress.progress(
                (index + 1) / len(file_details),
                text=f"Selesai {index + 1} dari {len(file_details)} file",
            )

        result = {
            "batch_id": batch_id,
            "records": records,
            "archive": create_batch_archive(decrypted_outputs)
            if decrypted_outputs
            else None,
            "report": generate_batch_report_pdf(
                batch_id,
                "Dekripsi",
                records,
            ),
            "signature": tuple(
                (item["file"].name, item["file"].size)
                for item in file_details
            ),
        }
        st.session_state["decrypt_batch_result"] = result

    result = st.session_state.get("decrypt_batch_result")
    current_signature = tuple(
        (item["file"].name, item["file"].size)
        for item in file_details
    )
    if result and result["signature"] == current_signature:
        _render_batch_result(result)
