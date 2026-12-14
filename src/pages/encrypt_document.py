import streamlit as st

from src.encryption_service import estimate_encrypted_package_size
from src.file_manager import (
    SUPPORTED_FILES,
    get_file_category,
    get_file_format,
    get_supported_extensions,
)
from src.key_manager import get_active_key_id, list_key_pairs, load_public_key
from src.services.activity_service import log_activities
from src.services.batch_service import BatchItem, run_encryption_batch
from src.services.document_limits import (
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_BYTES,
    MAX_FILE_SIZE_MB,
    format_file_size,
    format_local_timestamp,
    utc_now_iso,
)
from src.ui.components import (
    empty_state,
    info_card,
    pipeline,
    render_page_header,
    section_heading,
    stat_grid,
)
from src.ui.results import build_exports, render_batch_result


UPLOADER_KEY = "encrypt_batch_upload"
UPLOAD_TIMES_KEY = "encrypt_upload_times"
RESULT_KEY = "encrypt_batch_result"


def _clear_result():
    st.session_state.pop(RESULT_KEY, None)


def _track_upload_times(files) -> dict:
    """Catat kapan setiap file pertama kali diterima aplikasi."""
    times = st.session_state.setdefault(UPLOAD_TIMES_KEY, {})
    now = utc_now_iso()
    current = set()
    for item in files:
        times.setdefault(item.file_id, now)
        current.add(item.file_id)
    for file_id in list(times):
        if file_id not in current:
            del times[file_id]
    return times


def _formats_card():
    groups = "".join(
        '<div class="format-group">'
        f'<div class="label">{category}</div>'
        '<div class="chips">'
        + "".join(f"<span>{ext.lstrip('.').upper()}</span>" for ext in sorted(extensions))
        + "</div></div>"
        for category, extensions in SUPPORTED_FILES.items()
    )
    info_card(
        "Format & batas",
        groups
        + f"<div style='margin-top:6px'>Maks. <b>{MAX_BATCH_FILES} file</b> per batch, "
        f"<b>{MAX_FILE_SIZE_MB} MB</b> per file. Ukuran dan format tiap file boleh berbeda.</div>",
    )


def _log_batch(result: dict):
    entries = []
    for record in result["records"]:
        if record["status"] == "success":
            entries.append(
                (
                    "document_encrypted",
                    {
                        "batch_id": result["batch_id"],
                        "filename": record["filename"],
                        "status": "success",
                        "key_id": record["key_id"],
                        "category": record["category"],
                        "package_id": record["package_id"],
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
                        "operation": "document_encrypt",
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
        st.warning(f"Hasil enkripsi tidak dapat dicatat ke activity log: {error}")


def render():
    render_page_header(
        "Protection",
        "Enkripsi dokumen batch",
        "Unggah hingga 10 dokumen sekaligus dengan format dan ukuran berbeda. "
        "Setiap file dienkripsi AES-256-GCM dengan key acak, lalu AES key-nya "
        "dikunci memakai RSA-2048. Semua tahap diukur waktunya untuk laporan analisis.",
        highlight="batch",
    )
    pipeline(
        [
            ("Upload", "Waktu upload dicatat per file"),
            ("SHA-256", "Sidik jari dokumen asli"),
            ("AES-256-GCM", "Enkripsi isi + tag integritas"),
            ("RSA-OAEP", "AES key dikunci Public Key"),
            (".rsadoc", "Paket JSON siap disimpan"),
        ]
    )

    keys = [
        item for item in list_key_pairs()
        if item["available"] and not item["is_archived"]
    ]
    if not keys:
        empty_state(
            "Belum ada RSA Key untuk enkripsi",
            "Buat RSA Key terlebih dahulu di halaman Key Management.",
        )
        return

    left, right = st.columns([1.7, 1], gap="large")
    with right:
        _formats_card()

    with left:
        section_heading("01", "Pilih RSA Key")
        key_ids = [item["key_id"] for item in keys]
        active_id = get_active_key_id()
        selected_id = st.selectbox(
            "RSA Key untuk enkripsi",
            options=key_ids,
            index=key_ids.index(active_id) if active_id in key_ids else 0,
            format_func=lambda key_id: (
                f"{key_id}  ·  Active Key" if key_id == active_id else key_id
            ),
            on_change=_clear_result,
            label_visibility="collapsed",
        )

        section_heading("02", "Upload dokumen")
        uploaded_files = st.file_uploader(
            "Pilih dokumen",
            type=[extension.lstrip(".") for extension in get_supported_extensions()],
            accept_multiple_files=True,
            key=UPLOADER_KEY,
            on_change=_clear_result,
            max_upload_size=MAX_FILE_SIZE_MB,
            label_visibility="collapsed",
        )

    if not uploaded_files:
        st.session_state.pop(UPLOAD_TIMES_KEY, None)
        empty_state(
            "Belum ada dokumen dipilih",
            f"Seret hingga {MAX_BATCH_FILES} file ke kotak upload di atas, atau klik tombol Upload.",
        )
        return

    upload_times = _track_upload_times(uploaded_files)
    public_key = load_public_key(selected_id)

    section_heading("03", "Antrian batch", "Periksa daftar file sebelum enkripsi dimulai.")
    queue_rows = []
    for position, item in enumerate(uploaded_files, start=1):
        if position > MAX_BATCH_FILES:
            status = f"❌ Melebihi {MAX_BATCH_FILES} file"
        elif item.size > MAX_FILE_SIZE_BYTES:
            status = f"❌ Lebih dari {MAX_FILE_SIZE_MB} MB"
        else:
            status = "✅ Siap"
        try:
            category = get_file_category(item.name)
        except ValueError:
            category = "Lainnya"
        queue_rows.append(
            {
                "No": position,
                "Nama file": item.name,
                "Format": get_file_format(item.name),
                "Kategori": category,
                "Ukuran": format_file_size(item.size),
                "Perkiraan .rsadoc": format_file_size(
                    estimate_encrypted_package_size(item.size, item.name, public_key, selected_id)
                ),
                "Waktu upload": format_local_timestamp(upload_times.get(item.file_id)),
                "Status": status,
            }
        )

    ready = [
        item for position, item in enumerate(uploaded_files, start=1)
        if position <= MAX_BATCH_FILES and item.size <= MAX_FILE_SIZE_BYTES
    ]
    rejected = len(uploaded_files) - len(ready)
    stat_grid(
        [
            {"label": "File dipilih", "value": len(uploaded_files), "tone": "accent",
             "hint": f"maks. {MAX_BATCH_FILES} per batch"},
            {"label": "Siap dienkripsi", "value": len(ready), "tone": "good"},
            {"label": "Ditolak", "value": rejected, "tone": "bad" if rejected else "info"},
            {"label": "Total ukuran",
             "value": format_file_size(sum(item.size for item in uploaded_files)),
             "tone": "violet"},
            {"label": "Jenis format",
             "value": len({get_file_format(item.name) for item in uploaded_files}),
             "tone": "info"},
        ]
    )
    st.dataframe(queue_rows, hide_index=True, width="stretch")

    if len(uploaded_files) > MAX_BATCH_FILES:
        st.warning(
            f"Hanya {MAX_BATCH_FILES} file pertama yang akan diproses. "
            "Hapus file berlebih atau proses di batch berikutnya."
        )

    # File yang terlalu besar tetap dicatat di laporan sebagai "Gagal"
    batch_files = uploaded_files[:MAX_BATCH_FILES]
    if st.button(
        f"Enkripsi {len(batch_files)} file sekarang",
        type="primary",
        width="stretch",
        icon=":material/lock:",
        disabled=not ready,
        key="start_encrypt_batch",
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
        with st.status(f"Mengenkripsi {len(items)} file...", expanded=True) as status:
            progress = st.progress(0.0)

            def on_progress(done, total, record):
                icon = "✅" if record["status"] == "success" else "❌"
                detail = (
                    f"{record['duration_seconds'] * 1000:.2f} ms"
                    if record["status"] == "success"
                    else record["error"]
                )
                st.write(f"{icon} {record['filename']} — {detail}")
                progress.progress(done / total, text=f"{done} dari {total} file selesai")

            result, outputs = run_encryption_batch(
                items, public_key, selected_id, on_progress=on_progress,
            )
            st.write("Menyusun laporan PDF, CSV, dan arsip ZIP...")
            exports = build_exports(result, outputs)
            _log_batch(result)
            ok = sum(1 for r in result["records"] if r["status"] == "success")
            status.update(
                label=f"Selesai: {ok} dari {len(items)} file berhasil dienkripsi",
                state="complete" if ok == len(items) else "error",
                expanded=False,
            )
        st.session_state[RESULT_KEY] = {"result": result, "exports": exports}

    stored = st.session_state.get(RESULT_KEY)
    if stored:
        render_batch_result(stored["result"], stored["exports"], key_prefix="encrypt")
