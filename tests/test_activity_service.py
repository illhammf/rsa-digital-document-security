import json

from pathlib import Path

import src.services.activity_service as activity_service


def test_activity_log_persists_operation_duration(tmp_path, monkeypatch):
    log_path = Path(tmp_path) / "activity.json"
    monkeypatch.setattr(activity_service, "ACTIVITY_PATH", log_path)

    activity_service.log_activity(
        "document_encrypted",
        {
            "key_id": "rsa_test",
            "duration_seconds": 0.125,
        },
    )

    saved = json.loads(log_path.read_text(encoding="utf-8"))
    assert saved["activities"][0]["details"]["duration_seconds"] == 0.125
