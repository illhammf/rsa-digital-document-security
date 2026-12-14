import streamlit as st

from src.decryption_service import read_package_info
from src.file_manager import get_file_format
from src.key_manager import list_key_pairs, load_private_key
from src.services.activity_service import find_encryption_record, log_activities
from src.services.batch_service import BatchItem, run_decryption_batch
from src.services.document_limits import (
    MAX_BATCH_FILES,
    MAX_PACKAGE_SIZE_BYTES,
    MAX_PACKAGE_SIZE_MB,
    format_file_size,
    format_local_timestamp,
    utc_now_iso,
)
from src.ui.components import (
    empty_state,
    info_card,
    render_page_header,
    section_heading,
    stat_grid,
)
from src.ui.results import build_exports, render_batch_result


UPLOADER_VERSION_KEY = "decrypt_uploader_version"
UPLOAD_TIMES_KEY = "decrypt_upload_times"
PACKAGE_INFO_KEY = "decrypt_package_info"
RESULT_KEY = "decrypt_batch_result"


def _clear_result():
    st.session_state.pop(RESULT_KEY, None)


def _reset_batch():
    """Ganti key uploader agar daftar paket kosong kembali."""
    st.session_state[UPLOADER_VERSION_KEY] = st.session_state.get(UPLOADER_VERSION_KEY, 0) + 1
    st.session_state.pop(UPLOAD_TIMES_KEY, None)
    st.session_state.pop(PACKAGE_INFO_KEY, None)
    _clear_result()


def _track_uploads(files) -> tuple[dict, dict]:
    """Catat waktu upload dan baca metadata paket sekali per file."""
    times = st.session_state.setdefault(UPLOAD_TIMES_KEY, {})
    infos = st.session_state.setdefault(PACKAGE_INFO_KEY, {})
    now = utc_now_iso()
    current = set()
    for item in files:
        current.add(item.file_id)
        times.setdefault(item.file_id, now)
        if item.file_id not in infos:
            try:
                infos[item.file_id] = {"info": read_package_info(item.getvalue()), "error": None}
            except Exception as error:
                infos[item.file_id] = {"info": None, "error": str(error) or type(error).__name__}
    for store in (times, infos):
        for file_id in list(store):
            if file_id not in current:
                del store[file_id]
    return times, infos


def _log_batch(result: dict):
    entries = []
    for record in result["records"]:
        if record["status"] == "success":
            entries.append(
                (
                    "document_decrypted",
                    {
                        "batch_id": result["batch_id"],
                        "filename": record["filename"],
                        "status": "success",
                        "key_id": record["key_id"],
                        "package_id": record.get("package_id"),
                        "integrity": record.get("integrity"),
                        "input_size_bytes": record["input_size_bytes"],
                        "output_size_bytes": record["output_size_bytes"],
                        "duration_seconds": round(record["duration_seconds"], 6),
                        "stages": {k: round(v, 6) for k, v in record["stages"].items()},
                    },
                )
            )
        else:
            entries.append(
                (
                    "operation_failed",
                    {
                        "batch_id": result["batch_id"],
                        "operation": "document_decrypt",
                        "filename": record["filename"],
                        "status": "failed",
                        "error": record["error"],
                        "key_id": record["key_id"],
                        "input_size_bytes": record["input_size_bytes"],
                        "duration_seconds": round(record["duration_seconds"], 6),
                    },
                )
            )
    entries.append(("batch_completed", result))
    try:
        log_activities(entries)
    except OSError as error:
        st.warning(f"Hasil dekripsi tidak dapat dicatat ke activity log: {error}")


def render():
    render_page_header(
        "Dekripsi dokumen",
        "Unggah hingga 10 paket .rsadoc, isi password RSA Key, lalu aplikasi "
        "memulihkan file dan memeriksa apakah isinya sama dengan aslinya.",
    )

    left, right = st.columns([1.7, 1], gap="large")
    with right:
        info_card(
            "Batas & keamanan",
            f"Maks. <b>{MAX_BATCH_FILES} paket</b> per batch, <b>{MAX_PACKAGE_SIZE_MB} MB</b> "
            "per paket (dokumen 10 MB menjadi paket +-13.4 MB). Paket yang diubah "
            "walau satu karakter, termasuk nama file di dalamnya, akan ditolak.",
        )
    with left:
        section_heading("1", "Upload paket .rsadoc")
        uploaded_files = st.file_uploader(
            "Pilih file .rsadoc",
            type=["rsadoc"],
            accept_multiple_files=True,
            key=f"decrypt_upload_{st.session_state.get(UPLOADER_VERSION_KEY, 0)}",
            on_change=_clear_result,
            max_upload_size=MAX_PACKAGE_SIZE_MB,
            label_visibility="collapsed",
        )

    if not uploaded_files:
        st.session_state.pop(UPLOAD_TIMES_KEY, None)
        st.session_state.pop(PACKAGE_INFO_KEY, None)
        empty_state(
            "Belum ada paket dipilih",
            f"Pilih hingga {MAX_BATCH_FILES} file .rsadoc hasil enkripsi aplikasi ini.",
        )
        return

    upload_times, infos = _track_uploads(uploaded_files)
    available_keys = {item["key_id"] for item in list_key_pairs() if item["available"]}
    batch_files = uploaded_files[:MAX_BATCH_FILES]

    section_heading("2", "Antrian paket", "Metadata dibaca dari header paket sebelum dekripsi.")
    queue_rows = []
    required_keys = set()
    legacy_positions = []
    for position, item in enumerate(uploaded_files):
        meta = infos.get(item.file_id, {})
        info = meta.get("info")
        if position >= MAX_BATCH_FILES:
            status = f"❌ Melebihi {MAX_BATCH_FILES} file"
        elif item.size > MAX_PACKAGE_SIZE_BYTES:
            status = f"❌ Lebih dari {MAX_PACKAGE_SIZE_MB} MB"
        elif not info:
            status = f"❌ Paket rusak: {meta.get('error')}"
        elif info["key_id"] and info["key_id"] not in available_keys:
            status = "❌ RSA Key tidak tersedia"
        elif not info["key_id"]:
            status = "⚠️ Paket lama: pilih key"
            legacy_positions.append(position)
        else:
            status = "✅ Siap"
            required_keys.add(info["key_id"])
        queue_rows.append(
            {
                "No": position + 1,
                "File paket": item.name,
                "Nama file asli": info["original_filename"] if info else "-",
                "Format": get_file_format(info["original_filename"]) if info else "-",
                "Ukuran .rsadoc": format_file_size(item.size),
                "Ukuran asli": (
                    format_file_size(info["original_size_bytes"])
                    if info and info["original_size_bytes"] is not None else "-"
                ),
                "Dienkripsi pada": format_local_timestamp(info.get("encrypted_at")) if info else "-",
                "Waktu upload": format_local_timestamp(upload_times.get(item.file_id)),
                "RSA Key": (info or {}).get("key_id") or "-",
                "Versi": f"v{info['version']}" if info else "-",
                "Status": status,
            }
        )

    ready_count = sum(1 for row in queue_rows if row["Status"].startswith("✅"))
    stat_grid(
        [
            {"label": "Paket dipilih", "value": len(uploaded_files), "tone": "accent",
             "hint": f"maks. {MAX_BATCH_FILES} per batch"},
            {"label": "Siap didekripsi", "value": ready_count, "tone": "good"},
            {"label": "Bermasalah", "value": len(uploaded_files) - ready_count - len(legacy_positions),
             "tone": "bad" if len(uploaded_files) - ready_count - len(legacy_positions) else "info"},
            {"label": "Total ukuran paket",
             "value": format_file_size(sum(item.size for item in uploaded_files)), "tone": "violet"},
            {"label": "RSA Key dibutuhkan", "value": len(required_keys) or "-", "tone": "info"},
        ]
    )
    st.dataframe(queue_rows, hide_index=True, width="stretch")
    if len(uploaded_files) > MAX_BATCH_FILES:
        st.warning(f"Hanya {MAX_BATCH_FILES} paket pertama yang akan diproses.")

    manual_keys = {}
    if legacy_positions and available_keys:
        st.info("Paket lama (v1) tidak menyimpan key_id. Pilih RSA Key yang dipakai saat enkripsi.")
        for position in legacy_positions:
            if position >= MAX_BATCH_FILES:
                continue
            manual_keys[position] = st.selectbox(
                f"RSA Key untuk {uploaded_files[position].name}",
                options=sorted(available_keys),
                key=f"legacy_decrypt_key_{uploaded_files[position].file_id}",
            )
        required_keys.update(manual_keys.values())

    passwords = {}
    if required_keys:
        section_heading("3", "Password Private Key",
                        "Private Key disimpan terenkripsi. Masukkan password tiap key yang dibutuhkan.")
        columns = st.columns(min(len(required_keys), 2))
        for position, key_id in enumerate(sorted(required_keys)):
            with columns[position % len(columns)]:
                passwords[key_id] = st.text_input(
                    f"Password untuk {key_id}",
                    type="password",
                    key=f"batch_decrypt_password_{key_id}",
                )

    missing_password = [key_id for key_id in required_keys if not passwords.get(key_id)]
    if missing_password:
        st.caption("Isi password untuk semua RSA Key di atas agar tombol dekripsi aktif.")

    action, reset = st.columns([3, 1])
    reset.button(
        "Kosongkan daftar", icon=":material/restart_alt:", width="stretch", on_click=_reset_batch,
    )
    if action.button(
        f"Dekripsi {len(batch_files)} paket",
        type="primary",
        width="stretch",
        icon=":material/lock_open:",
        disabled=not required_keys or bool(missing_password),
        key="start_decrypt_batch",
    ):
        items = [
            BatchItem(
                name=item.name,
                size=item.size,
                uploaded_at=upload_times.get(item.file_id) or utc_now_iso(),
                read=item.getvalue,
            )
            for item in batch_files
        ]
        with st.status(f"Mendekripsi {len(items)} paket...", expanded=True) as status:
            progress = st.progress(0.0)

            def on_progress(done, total, record):
                icon = "✅" if record["status"] == "success" else "❌"
                detail = (
                    f"{record['duration_seconds'] * 1000:.2f} ms · integritas "
                    + ("terverifikasi" if record.get("integrity") == "verified" else "tag valid")
                    if record["status"] == "success"
                    else record["error"]
                )
                st.write(f"{icon} {record['filename']} — {detail}")
                progress.progress(done / total, text=f"{done} dari {total} paket selesai")

            result, outputs = run_decryption_batch(
                items,
                passwords,
                load_private_key,
                manual_keys=manual_keys,
                encryption_lookup=find_encryption_record,
                on_progress=on_progress,
                available_keys=available_keys,
            )
            st.write("Menyusun laporan PDF, CSV, dan arsip ZIP...")
            exports = build_exports(result, outputs)
            _log_batch(result)
            ok = sum(1 for r in result["records"] if r["status"] == "success")
            status.update(
                label=f"Selesai: {ok} dari {len(items)} paket berhasil didekripsi",
                state="complete" if ok == len(items) else "error",
                expanded=False,
            )
        st.session_state[RESULT_KEY] = {"result": result, "exports": exports}

    stored = st.session_state.get(RESULT_KEY)
    if stored:
        render_batch_result(stored["result"], stored["exports"], key_prefix="decrypt")
