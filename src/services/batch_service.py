"""Proses batch enkripsi/dekripsi (maks. 10 file per kategori) beserta pengukuran waktu.

Modul ini tidak bergantung pada Streamlit sehingga bisa diuji langsung.
Halaman hanya menyiapkan BatchItem lalu menampilkan hasilnya.
"""

import time
import uuid

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.decryption_service import (
    DECRYPTION_STAGES,
    decrypt_package,
    parse_package,
)
from src.encryption_service import ENCRYPTION_STAGES, encrypt_bytes
from src.file_manager import get_file_category, get_file_format
from src.services.document_limits import utc_now_iso
from src.services.upload_rules import (
    CategoryQuota,
    Rejection,
    check_package,
    package_category,
    plan_documents,
)


# Tahap dekripsi + buka Private Key (hanya sekali per key dalam satu batch)
DECRYPTION_BATCH_STAGES = {
    "parse": DECRYPTION_STAGES["parse"],
    "key_unlock": "Buka Private Key (password)",
    "rsa_unwrap": DECRYPTION_STAGES["rsa_unwrap"],
    "aes_decrypt": DECRYPTION_STAGES["aes_decrypt"],
    "verify": DECRYPTION_STAGES["verify"],
}

# Kategori paket yang metadatanya tidak terbaca
UNKNOWN_CATEGORY = "Tidak diketahui"

OPERATION_LABELS = {
    "encrypt": "Enkripsi",
    "decrypt": "Dekripsi",
}


class _Rejected(Exception):
    def __init__(self, rejection: Rejection):
        super().__init__(rejection.reason)
        self.rejection = rejection


@dataclass
class BatchItem:
    """Satu file dalam batch. read() dipanggil saat file mulai diproses."""

    name: str
    size: int
    uploaded_at: str
    read: Callable[[], bytes]


def describe_error(error: Exception) -> str:
    message = str(error).strip()
    if message:
        return message
    return f"{type(error).__name__} (tanpa pesan)"


def _clean_name(name: str) -> str:
    return Path(str(name).replace("\\", "/")).name or "dokumen"


def _category(filename: str) -> str:
    try:
        return get_file_category(filename)
    except ValueError:
        return "Lainnya"


def _base_record(index: int, item: BatchItem, filename: str, key_id) -> dict:
    return {
        "index": index,
        "filename": filename,
        "source_name": _clean_name(item.name),
        "format": get_file_format(filename),
        "category": _category(filename),
        "status": "failed",
        "error": None,
        "uploaded_at": item.uploaded_at,
        "started_at": utc_now_iso(),
        "finished_at": None,
        "input_size_bytes": item.size,
        "output_size_bytes": None,
        "output_name": None,
        "stages": {},
        "duration_seconds": 0.0,
        "key_id": key_id,
        "sha256": None,
        "package_id": None,
    }


def _reject(record: dict, rejection: Rejection):
    """File ditolak sebelum diproses: tidak dibaca dan tidak diberi waktu."""
    record.update(
        status="rejected",
        error=rejection.reason,
        rejection=rejection.as_dict(),
        finished_at=record["started_at"],
        duration_seconds=0.0,
    )


def _finish_record(record: dict, started: float):
    record["finished_at"] = utc_now_iso()
    if record["status"] == "success":
        record["duration_seconds"] = sum(record["stages"].values())
    else:
        record["duration_seconds"] = time.perf_counter() - started


def _batch_result(operation, batch_id, started_at, wall_started, records, **extra):
    return {
        "batch_id": batch_id,
        "operation": operation,
        "operation_label": OPERATION_LABELS[operation],
        "started_at": started_at,
        "finished_at": utc_now_iso(),
        "wall_seconds": time.perf_counter() - wall_started,
        "stage_labels": dict(
            ENCRYPTION_STAGES if operation == "encrypt" else DECRYPTION_BATCH_STAGES
        ),
        "records": records,
        **extra,
    }


# =========================================================
# ENKRIPSI
# =========================================================

def run_encryption_batch(
    items: list[BatchItem],
    public_key,
    key_id: str,
    on_progress: Callable[[int, int, dict], None] | None = None,
) -> tuple[dict, list[tuple[str, bytes]]]:
    """
    Mengenkripsi setiap file secara berurutan.

    Returns:
        (result, outputs) - result berisi catatan per file (aman disimpan
        sebagai JSON); outputs berisi pasangan (nama .rsadoc, isi paket).
    """

    batch_id = uuid.uuid4().hex[:12]
    started_at = utc_now_iso()
    wall_started = time.perf_counter()
    records = []
    outputs = []

    decisions = plan_documents([(_clean_name(item.name), item.size) for item in items])
    for index, (item, decision) in enumerate(zip(items, decisions), start=1):
        filename = _clean_name(item.name)
        record = _base_record(index, item, filename, key_id)
        if decision.rejection:
            _reject(record, decision.rejection)
            records.append(record)
            if on_progress:
                on_progress(index, len(items), record)
            continue

        started = time.perf_counter()
        try:
            read_started = time.perf_counter()
            data = item.read()
            read_seconds = time.perf_counter() - read_started

            result = encrypt_bytes(data, filename, public_key, key_id)
            stages = dict(result.stages)
            stages["read"] = stages.get("read", 0.0) + read_seconds

            record.update(
                status="success",
                stages={name: stages[name] for name in ENCRYPTION_STAGES},
                category=result.category,
                output_size_bytes=len(result.package),
                output_name=f"{filename}.rsadoc",
                sha256=result.sha256,
                package_id=result.package_id,
                encrypted_at=result.encrypted_at,
            )
            outputs.append((record["output_name"], result.package))
        except Exception as error:
            record["error"] = describe_error(error)

        _finish_record(record, started)
        records.append(record)
        if on_progress:
            on_progress(index, len(items), record)

    result = _batch_result(
        "encrypt",
        batch_id,
        started_at,
        wall_started,
        records,
        key_id=key_id,
        key_unlocks=[],
    )
    return result, outputs


# =========================================================
# DEKRIPSI
# =========================================================

def run_decryption_batch(
    items: list[BatchItem],
    passwords: dict[str, str],
    load_private_key: Callable[[str, str], object],
    manual_keys: dict[int, str] | None = None,
    encryption_lookup: Callable[[str], dict | None] | None = None,
    on_progress: Callable[[int, int, dict], None] | None = None,
    available_keys: set[str] | None = None,
) -> tuple[dict, list[tuple[str, bytes]]]:
    """
    Mendekripsi setiap paket .rsadoc secara berurutan.

    - Private Key dibuka satu kali per key_id lalu dipakai ulang. Waktu
      membukanya dicatat sebagai tahap "key_unlock" pada file pertama
      yang memakai key tersebut.
    - manual_keys: {posisi file (mulai 0): key_id} untuk paket lama
      tanpa key_id.
    - encryption_lookup(package_id) dipakai untuk mengambil data enkripsi
      dari activity log sebagai pembanding.
    - available_keys: key_id yang ada di aplikasi (None = tidak dicek).
    - Paket yang bukan .rsadoc, lebih dari 15 MB, atau melebihi kuota
      10 paket per kategori dokumen asli ditolak tanpa didekripsi.
    """

    manual_keys = manual_keys or {}
    batch_id = uuid.uuid4().hex[:12]
    started_at = utc_now_iso()
    wall_started = time.perf_counter()
    quota = CategoryQuota()
    unlocked = {}
    unlock_errors = {}
    key_unlocks = []
    records = []
    outputs = []

    for position, item in enumerate(items):
        index = position + 1
        record = _base_record(index, item, _clean_name(item.name), None)
        record["category"] = None
        rejection = check_package(record["source_name"], item.size)
        if rejection:
            record["category"] = UNKNOWN_CATEGORY
            _reject(record, rejection)
            records.append(record)
            if on_progress:
                on_progress(index, len(items), record)
            continue

        started = time.perf_counter()
        try:
            parse_started = time.perf_counter()
            package = parse_package(item.read())
            parse_seconds = time.perf_counter() - parse_started

            info = package.info
            filename = info["original_filename"]
            record.update(
                filename=filename,
                format=get_file_format(filename),
                category=package_category(info),
                package_id=info.get("package_id"),
                package_version=info.get("version"),
                encrypted_at=info.get("encrypted_at"),
                recorded_size_bytes=info.get("original_size_bytes"),
            )
            rejection = quota.admit(record["category"])
            if rejection:
                raise _Rejected(rejection)

            key_id = info.get("key_id") or manual_keys.get(position)
            record["key_id"] = key_id
            if not key_id:
                raise ValueError("RSA Key untuk paket ini belum dipilih.")
            if available_keys is not None and key_id not in available_keys:
                raise ValueError(
                    f"RSA Key {key_id} tidak tersedia di aplikasi ini "
                    "(sudah dihapus atau berasal dari perangkat lain)."
                )

            unlock_seconds = 0.0
            if key_id in unlock_errors:
                raise ValueError(unlock_errors[key_id])
            if key_id not in unlocked:
                unlock_started = time.perf_counter()
                try:
                    password = passwords.get(key_id) or ""
                    if not password:
                        raise ValueError(
                            f"Password Private Key untuk {key_id} belum diisi."
                        )
                    unlocked[key_id] = load_private_key(key_id, password)
                except Exception as error:
                    unlock_errors[key_id] = describe_error(error)
                    key_unlocks.append(
                        {
                            "key_id": key_id,
                            "seconds": time.perf_counter() - unlock_started,
                            "status": "failed",
                            "error": unlock_errors[key_id],
                        }
                    )
                    raise ValueError(unlock_errors[key_id]) from error
                unlock_seconds = time.perf_counter() - unlock_started
                key_unlocks.append(
                    {
                        "key_id": key_id,
                        "seconds": unlock_seconds,
                        "status": "success",
                        "error": None,
                    }
                )

            result = decrypt_package(package, unlocked[key_id])
            stages = {
                "parse": parse_seconds,
                "key_unlock": unlock_seconds,
                **result.stages,
            }
            record.update(
                status="success",
                stages={name: stages.get(name, 0.0) for name in DECRYPTION_BATCH_STAGES},
                output_size_bytes=len(result.plaintext),
                output_name=result.filename,
                sha256=result.sha256,
                expected_sha256=result.expected_sha256,
                integrity=result.integrity,
            )
            outputs.append((result.filename, result.plaintext))
        except _Rejected as rejected:
            _reject(record, rejected.rejection)
            record["filename"] = record["source_name"]
            records.append(record)
            if on_progress:
                on_progress(index, len(items), record)
            continue
        except Exception as error:
            record["error"] = describe_error(error)
            # Nama dari header paket belum terverifikasi: tampilkan nama
            # file .rsadoc yang benar-benar diunggah pengguna.
            record["filename"] = record["source_name"]
            if record["category"] is None:
                record["category"] = UNKNOWN_CATEGORY

        if encryption_lookup and record.get("package_id"):
            encryption = encryption_lookup(record["package_id"])
            if encryption:
                record["encryption_duration_seconds"] = encryption.get(
                    "duration_seconds"
                )
                record["encryption_stages"] = encryption.get("stages")

        _finish_record(record, started)
        records.append(record)
        if on_progress:
            on_progress(index, len(items), record)

    result = _batch_result(
        "decrypt",
        batch_id,
        started_at,
        wall_started,
        records,
        key_id=None,
        key_unlocks=key_unlocks,
    )
    return result, outputs
