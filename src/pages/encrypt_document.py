from collections import Counter

import streamlit as st

from src.encryption_service import estimate_encrypted_package_size
from src.file_manager import SUPPORTED_FILES, get_file_format
from src.key_manager import get_active_key_id, list_key_pairs, load_public_key
from src.services.activity_service import log_activities
from src.services.batch_service import BatchItem, run_encryption_batch
from src.services.document_limits import (
    CATEGORIES,
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_MB,
    MAX_FILES_PER_CATEGORY,
    UPLOAD_CEILING_MB,
    format_file_size,
    format_local_timestamp,
    utc_now_iso,
)
from src.services.upload_rules import group_rejections, plan_documents
from src.ui.components import (
    empty_state,
    info_card,
    quota_meters,
    rejection_panel,
    render_page_header,
    section_heading,
    stat_grid,
)
from src.ui.results import build_exports, render_batch_result


UPLOADER_VERSION_KEY = "encrypt_uploader_version"
UPLOAD_TIMES_KEY = "encrypt_upload_times"
_REJECTED_NOTE = (
    "{count} file ditolak. Alasan dan arahannya ada di bagian File yang ditolak "
    "pada hasil di bawah."
)
RESULT_KEY = "encrypt_batch_result"


def _clear_result():
    st.session_state.pop(RESULT_KEY, None)


def _reset_batch():
    """Ganti key uploader agar daftar file kosong kembali."""
    st.session_state[UPLOADER_VERSION_KEY] = st.session_state.get(UPLOADER_VERSION_KEY, 0) + 1
    st.session_state.pop(UPLOAD_TIMES_KEY, None)
    _clear_result()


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
        + "<div style='margin-top:6px'>"
        f"Maks. <b>{MAX_FILES_PER_CATEGORY} file per kategori</b> (total {MAX_BATCH_FILES} "
        f"file per batch) dan <b>{MAX_FILE_SIZE_MB} MB</b> per file. File yang melanggar "
        "batas ditolak beserta alasan dan arahannya; file lain tetap diproses.</div>",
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
        elif record["status"] == "rejected":
            entries.append(
                (
                    "document_rejected",
                    {
                        "batch_id": result["batch_id"],
                        "operation": "document_encrypt",
                        "filename": record["filename"],
                        "status": "rejected",
                        "category": record["category"],
                        "code": (record.get("rejection") or {}).get("code"),
                        "error": record["error"],
                        "key_id": record["key_id"],
                        "input_size_bytes": record["input_size_bytes"],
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


def _progress_line(record: dict) -> str:
    if record["status"] == "success":
        return f"✅ {record['filename']}: {record['duration_seconds'] * 1000:.2f} ms"
    if record["status"] == "rejected":
        return f"⛔ {record['filename']}: ditolak ({record['rejection']['title']})"
    return f"❌ {record['filename']}: {record['error']}"


def render():
    render_page_header(
        "Enkripsi dokumen",
        f"Unggah hingga {MAX_FILES_PER_CATEGORY} file per kategori (dokumen, gambar, audio, "
        f"video), total {MAX_BATCH_FILES} file sekaligus. Isi file dikunci dengan "
        "AES-256-GCM, lalu kuncinya dilindungi RSA-2048.",
    )

    keys = [
        item for item in list_key_pairs()
        if item["available"] and not item["is_archived"]
    ]
    if not keys:
        empty_state(
            "Belum ada RSA Key",
            "Buat dulu di halaman RSA Key pada menu samping.",
        )
        return

    left, right = st.columns([1.7, 1], gap="large")
    with right:
        _formats_card()

    with left:
        section_heading("1", "Pilih RSA Key")
        key_ids = [item["key_id"] for item in keys]
        active_id = get_active_key_id()
        selected_id = st.selectbox(
            "RSA Key untuk enkripsi",
            options=key_ids,
            index=key_ids.index(active_id) if active_id in key_ids else 0,
            format_func=lambda key_id: (
                f"{key_id} (aktif)" if key_id == active_id else key_id
            ),
            on_change=_clear_result,
            label_visibility="collapsed",
        )

        section_heading("2", "Upload dokumen")
        # Format dan batas 10 MB diperiksa oleh aplikasi (bukan oleh browser),
        # supaya file yang tidak memenuhi syarat tetap muncul di antrian dengan
        # alasan dan arahan yang jelas, bukan ditolak diam-diam.
        uploaded_files = st.file_uploader(
            "Pilih dokumen",
            accept_multiple_files=True,
            key=f"encrypt_upload_{st.session_state.get(UPLOADER_VERSION_KEY, 0)}",
            on_change=_clear_result,
            max_upload_size=UPLOAD_CEILING_MB,
            label_visibility="collapsed",
        )
        st.caption(
            f"Batas: {MAX_FILE_SIZE_MB} MB per file dan {MAX_FILES_PER_CATEGORY} file per "
            f"kategori (Dokumen, Gambar, Audio, Video), total {MAX_BATCH_FILES} file per batch."
        )

    if not uploaded_files:
        st.session_state.pop(UPLOAD_TIMES_KEY, None)
        empty_state(
            "Belum ada dokumen dipilih",
            "Seret file ke kotak upload di atas, atau klik tombol Upload. "
            f"Boleh campur: misalnya {MAX_FILES_PER_CATEGORY} foto, {MAX_FILES_PER_CATEGORY} "
            f"video, {MAX_FILES_PER_CATEGORY} dokumen, dan {MAX_FILES_PER_CATEGORY} musik.",
        )
        return

    upload_times = _track_upload_times(uploaded_files)
    public_key = load_public_key(selected_id)
    decisions = plan_documents([(item.name, item.size) for item in uploaded_files])
    accepted = [item for item, decision in zip(uploaded_files, decisions) if decision.accepted]
    rejected = [
        (item.name, decision.rejection)
        for item, decision in zip(uploaded_files, decisions)
        if not decision.accepted
    ]

    section_heading("3", "Antrian batch", "Periksa daftar file sebelum enkripsi dimulai.")
    queue_rows = []
    for position, (item, decision) in enumerate(zip(uploaded_files, decisions), start=1):
        queue_rows.append(
            {
                "No": position,
                "Nama file": item.name,
                "Status": "✅ Siap" if decision.accepted else "⛔ Ditolak",
                "Kategori": decision.category,
                "Format": get_file_format(item.name),
                "Ukuran": format_file_size(item.size),
                "Perkiraan .rsadoc": (
                    format_file_size(
                        estimate_encrypted_package_size(item.size, item.name, public_key, selected_id)
                    )
                    if decision.accepted else "-"
                ),
                "Waktu upload": format_local_timestamp(upload_times.get(item.file_id)),
                "Keterangan": decision.rejection.reason if decision.rejection else "-",
            }
        )

    used = Counter(decision.category for decision in decisions if decision.accepted)
    overflow = Counter(
        decision.category
        for decision in decisions
        if decision.rejection and decision.rejection.code == "category_full"
    )
    stat_grid(
        [
            {"label": "File dipilih", "value": len(uploaded_files), "tone": "accent",
             "hint": f"maks. {MAX_FILES_PER_CATEGORY} per kategori"},
            {"label": "Siap dienkripsi", "value": len(accepted), "tone": "good",
             "hint": f"dari {len(used)} kategori"},
            {"label": "Ditolak", "value": len(rejected),
             "tone": "warn" if rejected else "info",
             "hint": "lihat alasan di bawah" if rejected else "semua file memenuhi batas"},
            {"label": "Ukuran yang diproses",
             "value": format_file_size(sum(item.size for item in accepted)), "tone": "violet"},
            {"label": "Jenis format",
             "value": len({get_file_format(item.name) for item in accepted}), "tone": "info"},
        ]
    )
    quota_meters(used, overflow, MAX_FILES_PER_CATEGORY, CATEGORIES)
    # Setelah proses selesai, alasan penolakan ditampilkan di bagian hasil;
    # di antrian cukup satu baris agar halaman tidak menampilkannya dua kali.
    rejection_slot = st.empty()
    if rejected and not st.session_state.get(RESULT_KEY):
        with rejection_slot.container():
            rejection_panel(
                group_rejections(rejected),
                f"{len(rejected)} file tidak akan dienkripsi",
                "File lain tetap bisa dienkripsi. File yang ditolak tetap dicatat di laporan "
                "beserta alasannya.",
            )
    elif rejected:
        rejection_slot.caption(_REJECTED_NOTE.format(count=len(rejected)))
    st.dataframe(
        queue_rows,
        hide_index=True,
        width="stretch",
        column_config={"No": st.column_config.NumberColumn(width="small", format="%02d")},
    )

    action, reset = st.columns([3, 1])
    reset.button(
        "Kosongkan daftar", icon=":material/restart_alt:", width="stretch", on_click=_reset_batch,
    )
    if action.button(
        f"Enkripsi {len(accepted)} file",
        type="primary",
        width="stretch",
        icon=":material/lock:",
        disabled=not accepted,
        key="start_encrypt_batch",
    ):
        # Semua file dikirim: yang ditolak tidak dibaca, hanya dicatat di laporan.
        items = [
            BatchItem(
                name=item.name,
                size=item.size,
                uploaded_at=upload_times.get(item.file_id) or utc_now_iso(),
                read=item.getvalue,
            )
            for item in uploaded_files
        ]
        with st.status(f"Mengenkripsi {len(accepted)} file...", expanded=True) as status:
            progress = st.progress(0.0)

            def on_progress(done, total, record):
                st.write(_progress_line(record))
                progress.progress(done / total, text=f"{done} dari {total} file diperiksa")

            result, outputs = run_encryption_batch(
                items, public_key, selected_id, on_progress=on_progress,
            )
            st.write("Menyusun laporan PDF, CSV, dan arsip ZIP...")
            exports = build_exports(result, outputs)
            _log_batch(result)
            ok = sum(1 for r in result["records"] if r["status"] == "success")
            status.update(
                label=(
                    f"Selesai: {ok} dari {len(accepted)} file berhasil dienkripsi"
                    + (f", {len(rejected)} ditolak" if rejected else "")
                ),
                state="complete" if ok == len(accepted) else "error",
                expanded=False,
            )
        st.session_state[RESULT_KEY] = {"result": result, "exports": exports}
        if rejected:
            rejection_slot.caption(_REJECTED_NOTE.format(count=len(rejected)))
    elif not st.session_state.get(RESULT_KEY) and rejected and accepted:
        st.caption(
            f"{len(rejected)} file yang ditolak tidak dienkripsi, tetapi tetap tercatat "
            "di laporan beserta alasannya."
        )

    stored = st.session_state.get(RESULT_KEY)
    if stored:
        render_batch_result(stored["result"], stored["exports"], key_prefix="encrypt")
