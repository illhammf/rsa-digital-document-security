import json

from pathlib import Path

from src.services.document_limits import utc_now_iso


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ACTIVITY_PATH = BASE_DIR / "storage" / "activity.json"

MAX_ACTIVITIES = 500

# Nama aktivitas yang ditampilkan di Dashboard dan Riwayat
ACTION_LABELS = {
    "document_encrypted": "Enkripsi dokumen",
    "document_decrypted": "Dekripsi dokumen",
    "document_rejected": "File ditolak",
    "operation_failed": "Proses gagal",
    "batch_completed": "Batch selesai",
    "rsa_key_created": "RSA Key dibuat",
    "active_key_changed": "Key aktif diganti",
    "rsa_key_archived": "RSA Key diarsipkan",
    "rsa_key_unarchived": "RSA Key dipulihkan",
    "rsa_key_deleted": "RSA Key dihapus",
}


def activity_status(action: str) -> str:
    """Ditolak = dicegah sebelum diproses, Gagal = error saat diproses."""
    if action == "operation_failed":
        return "❌ Gagal"
    if action == "document_rejected":
        return "⛔ Ditolak"
    return "✅ Berhasil"


def create_activity_log():
    ACTIVITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ACTIVITY_PATH.exists():
        _write_activities([])


def _write_activities(activities: list[dict]):
    """Tulis ke file sementara lalu ganti, agar file log tidak pernah setengah jadi."""
    ACTIVITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = ACTIVITY_PATH.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(
            {"version": 1, "activities": activities[:MAX_ACTIVITIES]},
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    temporary_path.replace(ACTIVITY_PATH)


def get_activity() -> list[dict]:
    create_activity_log()
    try:
        data = json.loads(ACTIVITY_PATH.read_text(encoding="utf-8"))
        activities = data.get("activities", [])
        return activities if isinstance(activities, list) else []
    except (json.JSONDecodeError, OSError, AttributeError):
        return []


def log_activity(action: str, details: dict | None = None):
    log_activities([(action, details)])


def log_activities(entries: list[tuple[str, dict | None]]):
    """Mencatat beberapa aktivitas sekaligus (satu kali tulis ke disk)."""
    activities = get_activity()
    timestamp = utc_now_iso()
    new_entries = [
        {
            "timestamp": timestamp,
            "action": action,
            "details": details or {},
        }
        for action, details in entries
    ]
    # Entri terbaru di posisi paling atas
    _write_activities(list(reversed(new_entries)) + activities)


def _details(item: dict) -> dict:
    details = item.get("details", {})
    return details if isinstance(details, dict) else {}


def get_activity_summary() -> dict:
    activities = get_activity()
    key_usage = {}
    for item in activities:
        if item.get("action") != "document_encrypted":
            continue
        key_id = _details(item).get("key_id")
        if key_id:
            key_usage[key_id] = key_usage.get(key_id, 0) + 1

    return {
        "encrypted": sum(
            1 for item in activities
            if item.get("action") == "document_encrypted"
        ),
        "decrypted": sum(
            1 for item in activities
            if item.get("action") == "document_decrypted"
        ),
        "failed": sum(
            1 for item in activities
            if item.get("action") == "operation_failed"
        ),
        "rejected": sum(
            1 for item in activities
            if item.get("action") == "document_rejected"
        ),
        "batches": sum(
            1 for item in activities
            if item.get("action") == "batch_completed"
        ),
        "key_usage": key_usage,
    }


def find_encryption_record(package_id: str | None) -> dict | None:
    """Catatan enkripsi (durasi, waktu) untuk paket dengan package_id ini."""
    if not package_id:
        return None
    for item in get_activity():
        if item.get("action") != "document_encrypted":
            continue
        details = _details(item)
        if details.get("package_id") == package_id:
            return details
    return None


def get_batch_results() -> list[dict]:
    """Hasil batch lengkap yang tersimpan, terbaru lebih dulu."""
    return [
        _details(item)
        for item in get_activity()
        if item.get("action") == "batch_completed"
        and isinstance(_details(item).get("records"), list)
    ]
