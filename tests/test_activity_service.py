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


def test_find_encryption_record_and_batch_results(tmp_path, monkeypatch):
    monkeypatch.setattr(activity_service, "ACTIVITY_PATH", Path(tmp_path) / "activity.json")

    activity_service.log_activities(
        [
            ("document_encrypted", {"package_id": "abc", "duration_seconds": 0.2}),
            ("batch_completed", {"batch_id": "b1", "records": []}),
        ]
    )

    activities = activity_service.get_activity()
    assert [item["action"] for item in activities] == ["batch_completed", "document_encrypted"]
    assert activity_service.find_encryption_record("abc")["duration_seconds"] == 0.2
    assert activity_service.find_encryption_record("tidak-ada") is None
    assert activity_service.get_batch_results()[0]["batch_id"] == "b1"
    assert activity_service.get_activity_summary()["batches"] == 1


def test_rejected_files_are_counted_and_labelled(tmp_path, monkeypatch):
    monkeypatch.setattr(activity_service, "ACTIVITY_PATH", Path(tmp_path) / "activity.json")

    activity_service.log_activities(
        [
            ("document_rejected", {"filename": "film.mp4", "error": "Ukuran 23.00 MB"}),
            ("operation_failed", {"filename": "rusak.rsadoc"}),
            ("document_encrypted", {"filename": "a.pdf"}),
        ]
    )

    summary = activity_service.get_activity_summary()
    assert (summary["rejected"], summary["failed"], summary["encrypted"]) == (1, 1, 1)
    assert activity_service.ACTION_LABELS["document_rejected"] == "File ditolak"
    assert activity_service.activity_status("document_rejected") == "⛔ Ditolak"
    assert activity_service.activity_status("operation_failed") == "❌ Gagal"
    assert activity_service.activity_status("document_encrypted") == "✅ Berhasil"
