import json

from datetime import datetime, timezone
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent.parent
ACTIVITY_PATH = BASE_DIR / "storage" / "activity.json"


def create_activity_log():
    ACTIVITY_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not ACTIVITY_PATH.exists():
        ACTIVITY_PATH.write_text(
            json.dumps({"version": 1, "activities": []}, indent=4),
            encoding="utf-8",
        )


def log_activity(action: str, details: dict | None = None):
    create_activity_log()
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "action": action,
        "details": details or {},
    }

    try:
        data = json.loads(ACTIVITY_PATH.read_text(encoding="utf-8"))
        activities = data.get("activities")
        if not isinstance(activities, list):
            raise ValueError
    except (json.JSONDecodeError, OSError, ValueError):
        activities = []

    activities.insert(0, entry)
    ACTIVITY_PATH.write_text(
        json.dumps(
            {"version": 1, "activities": activities[:500]},
            indent=4,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def get_activity() -> list[dict]:
    create_activity_log()
    try:
        data = json.loads(ACTIVITY_PATH.read_text(encoding="utf-8"))
        activities = data.get("activities", [])
        return activities if isinstance(activities, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def get_activity_summary() -> dict:
    activities = get_activity()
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
        "key_usage": {
            key_id: sum(
                1 for item in activities
                if item.get("action") == "document_encrypted"
                and item.get("details", {}).get("key_id") == key_id
            )
            for key_id in {
                item.get("details", {}).get("key_id")
                for item in activities
                if item.get("action") == "document_encrypted"
                and item.get("details", {}).get("key_id")
            }
        },
    }
