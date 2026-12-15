from collections import Counter

import streamlit as st

from src.decryption_service import read_package_info
from src.file_manager import get_file_format
from src.key_manager import list_key_pairs, load_private_key
from src.services.activity_service import find_encryption_record, log_activities
from src.services.batch_service import BatchItem, run_decryption_batch
from src.services.document_limits import (
    CATEGORIES,
    MAX_BATCH_FILES,
    MAX_FILES_PER_CATEGORY,
    MAX_PACKAGE_SIZE_MB,
    UPLOAD_CEILING_MB,
    format_file_size,
    format_local_timestamp,
    utc_now_iso,
)
from src.services.upload_rules import (
    check_package,
    group_rejections,
    package_category,
    plan_packages,
)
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


UPLOADER_VERSION_KEY = "decrypt_uploader_version"
UPLOAD_TIMES_KEY = "decrypt_upload_times"
PACKAGE_INFO_KEY = "decrypt_package_info"
_REJECTED_NOTE = (
    "{count} file ditolak. Alasan dan arahannya ada di bagian File yang ditolak "
    "pada hasil di bawah."
)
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
        if item.file_id in infos:
            continue
        if check_package(item.name, item.size) is not None:
            # Bukan .rsadoc atau terlalu besar: ditolak, tidak perlu dibaca.
            infos[item.file_id] = {"info": None, "error": None}
            continue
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
                        "category": record["category"],
                        "package_id": record.get("package_id"),
                        "integrity": record.get("integrity"),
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
                        "operation": "document_decrypt",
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


def _progress_line(record: dict) -> str:
    if record["status"] == "success":
        integrity = "terverifikasi" if record.get("integrity") == "verified" else "tag valid"
        return (
            f"✅ {record['filename']}: {record['duration_seconds'] * 1000:.2f} ms, "
            f"integritas {integrity}"
        )
    if record["status"] == "rejected":
        return f"⛔ {record['filename']}: ditolak ({record['rejection']['title']})"
    return f"❌ {record['filename']}: {record['error']}"


def render():
    render_page_header(
        "Dekripsi dokumen",
        f"Unggah paket .rsadoc hingga {MAX_FILES_PER_CATEGORY} per kategori dokumen asli "
        f"(total {MAX_BATCH_FILES}), isi password RSA Key, lalu aplikasi memulihkan file "
        "dan memeriksa apakah isinya sama dengan aslinya.",
    )

    left, right = st.columns([1.7, 1], gap="large")
    with right:
        info_card(
            "Batas & keamanan",
            f"Maks. <b>{MAX_FILES_PER_CATEGORY} paket per kategori</b> dokumen asli (total "
            f"{MAX_BATCH_FILES} paket) dan <b>{MAX_PACKAGE_SIZE_MB} MB</b> per paket (dokumen "
            "10 MB menjadi paket +-13.4 MB). Paket yang diubah walau satu karakter, "
            "termasuk nama file di dalamnya, akan gagal didekripsi.",
        )
    with left:
        section_heading("1", "Upload paket .rsadoc")
        # Jenis file dan batas 15 MB diperiksa oleh aplikasi supaya file yang
        # salah tetap muncul di antrian beserta alasan dan arahannya.
        uploaded_files = st.file_uploader(
            "Pilih file .rsadoc",
            accept_multiple_files=True,
            key=f"decrypt_upload_{st.session_state.get(UPLOADER_VERSION_KEY, 0)}",
            on_change=_clear_result,
            max_upload_size=UPLOAD_CEILING_MB,
            label_visibility="collapsed",
        )
        st.caption(
            f"Batas: {MAX_PACKAGE_SIZE_MB} MB per paket dan {MAX_FILES_PER_CATEGORY} paket per "
            f"kategori dokumen asli, total {MAX_BATCH_FILES} paket per batch. Hanya file "
            ".rsadoc hasil halaman Enkripsi yang bisa didekripsi."
        )

    if not uploaded_files:
        st.session_state.pop(UPLOAD_TIMES_KEY, None)
        st.session_state.pop(PACKAGE_INFO_KEY, None)
        empty_state(
            "Belum ada paket dipilih",
            "Pilih file .rsadoc hasil enkripsi aplikasi ini. Paket ada di folder hasil/ "
            "di dalam ZIP hasil enkripsi.",
        )
        return

    upload_times, infos = _track_uploads(uploaded_files)
    available_keys = {item["key_id"] for item in list_key_pairs() if item["available"]}
    package_infos = [infos.get(item.file_id, {}).get("info") for item in uploaded_files]
    decisions = plan_packages(
        [
            (item.name, item.size, package_category(info) if info else None)
            for item, info in zip(uploaded_files, package_infos)
        ]
    )
    accepted_count = sum(1 for decision in decisions if decision.accepted)
    rejected = [
        (item.name, decision.rejection)
        for item, decision in zip(uploaded_files, decisions)
        if not decision.accepted
    ]

    section_heading("2", "Antrian paket", "Metadata dibaca dari header paket sebelum dekripsi.")
    queue_rows = []
    required_keys = set()
    legacy_positions = []
    problems = 0
    for position, (item, decision, info) in enumerate(zip(uploaded_files, decisions, package_infos)):
        meta = infos.get(item.file_id, {})
        if decision.rejection:
            status, note = "⛔ Ditolak", decision.rejection.reason
        elif not info:
            problems += 1
            status, note = "❌ Paket rusak", meta.get("error") or "-"
        elif info["key_id"] and info["key_id"] not in available_keys:
            problems += 1
            status = "❌ RSA Key tidak tersedia"
            note = f"RSA Key {info['key_id']} tidak ada di aplikasi ini."
        elif not info["key_id"]:
            status, note = "⚠️ Paket lama: pilih key", "Pilih RSA Key di bawah tabel."
            legacy_positions.append(position)
        else:
            status, note = "✅ Siap", "-"
            required_keys.add(info["key_id"])
        queue_rows.append(
            {
                "No": position + 1,
                "File paket": item.name,
                "Status": status,
                "Nama file asli": info["original_filename"] if info else "-",
                "Kategori": decision.category if info else "-",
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
                "Keterangan": note,
            }
        )

    ready_count = sum(1 for row in queue_rows if row["Status"].startswith("✅"))
    used = Counter(
        decision.category
        for decision, info in zip(decisions, package_infos)
        if decision.accepted and info
    )
    overflow = Counter(
        decision.category
        for decision in decisions
        if decision.rejection and decision.rejection.code == "category_full"
    )
    stat_grid(
        [
            {"label": "Paket dipilih", "value": len(uploaded_files), "tone": "accent",
             "hint": f"maks. {MAX_FILES_PER_CATEGORY} per kategori"},
            {"label": "Siap didekripsi", "value": ready_count, "tone": "good"},
            {"label": "Ditolak", "value": len(rejected),
             "tone": "warn" if rejected else "info",
             "hint": "lihat alasan di bawah" if rejected else "semua paket memenuhi batas"},
            {"label": "Bermasalah", "value": problems, "tone": "bad" if problems else "info",
             "hint": "lihat kolom Keterangan" if problems else None},
            {"label": "RSA Key dibutuhkan", "value": len(required_keys) or "-", "tone": "info"},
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
                f"{len(rejected)} file tidak akan didekripsi",
                "Paket lain tetap bisa didekripsi. File yang ditolak tetap dicatat di laporan "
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

    manual_keys = {}
    if legacy_positions and available_keys:
        st.info("Paket lama (v1) tidak menyimpan key_id. Pilih RSA Key yang dipakai saat enkripsi.")
        for position in legacy_positions:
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
        f"Dekripsi {accepted_count} paket",
        type="primary",
        width="stretch",
        icon=":material/lock_open:",
        disabled=not required_keys or bool(missing_password),
        key="start_decrypt_batch",
    ):
        # Semua file dikirim: yang ditolak tidak didekripsi, hanya dicatat di laporan.
        items = [
            BatchItem(
                name=item.name,
                size=item.size,
                uploaded_at=upload_times.get(item.file_id) or utc_now_iso(),
                read=item.getvalue,
            )
            for item in uploaded_files
        ]
        with st.status(f"Mendekripsi {accepted_count} paket...", expanded=True) as status:
            progress = st.progress(0.0)

            def on_progress(done, total, record):
                st.write(_progress_line(record))
                progress.progress(done / total, text=f"{done} dari {total} paket diperiksa")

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
                label=(
                    f"Selesai: {ok} dari {accepted_count} paket berhasil didekripsi"
                    + (f", {len(rejected)} ditolak" if rejected else "")
                ),
                state="complete" if ok == accepted_count else "error",
                expanded=False,
            )
        st.session_state[RESULT_KEY] = {"result": result, "exports": exports}
        if rejected:
            rejection_slot.caption(_REJECTED_NOTE.format(count=len(rejected)))
    elif not st.session_state.get(RESULT_KEY) and rejected and accepted_count:
        st.caption(
            f"{len(rejected)} file yang ditolak tidak didekripsi, tetapi tetap tercatat "
            "di laporan beserta alasannya."
        )

    stored = st.session_state.get(RESULT_KEY)
    if stored:
        render_batch_result(stored["result"], stored["exports"], key_prefix="decrypt")
