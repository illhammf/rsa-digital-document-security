import json
import os

from collections import Counter

import pytest

from cryptography.hazmat.primitives.asymmetric import rsa

from src.services.batch_service import (
    DECRYPTION_BATCH_STAGES,
    BatchItem,
    run_decryption_batch,
    run_encryption_batch,
)
from src.services.document_limits import (
    MAX_FILE_SIZE_BYTES,
    MAX_PACKAGE_SIZE_BYTES,
    utc_now_iso,
)


FILES = [
    ("proposal.pdf", 40_000),
    ("catatan.txt", 300),
    ("foto.jpg", 120_000),
    ("rekaman.mp3", 75_000),
    ("video.mp4", 250_000),
]


@pytest.fixture(scope="module")
def private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _item(name: str, data: bytes) -> BatchItem:
    return BatchItem(name=name, size=len(data), uploaded_at=utc_now_iso(), read=lambda: data)


@pytest.fixture(scope="module")
def originals():
    return {name: os.urandom(size) for name, size in FILES}


@pytest.fixture(scope="module")
def encrypted(private_key, originals):
    items = [_item(name, data) for name, data in originals.items()]
    return run_encryption_batch(items, private_key.public_key(), "rsa_test")


def _loader(private_key, calls=None):
    def load(key_id, password):
        if calls is not None:
            calls.append(key_id)
        if password != "benar123":
            raise ValueError(f"Password Private Key untuk {key_id} salah.")
        return private_key

    return load


def test_encryption_batch_records_every_file(encrypted, originals):
    result, outputs = encrypted
    records = result["records"]

    assert [r["filename"] for r in records] == list(originals)
    assert all(r["status"] == "success" for r in records)
    assert {r["format"] for r in records} == {"PDF", "TXT", "JPG", "MP3", "MP4"}
    assert {r["category"] for r in records} == {"Dokumen", "Gambar", "Audio", "Video"}
    for record in records:
        assert record["uploaded_at"] and record["started_at"] and record["finished_at"]
        assert set(record["stages"]) == set(result["stage_labels"])
        assert record["duration_seconds"] == pytest.approx(sum(record["stages"].values()))
        assert record["output_size_bytes"] > record["input_size_bytes"]
    assert [name for name, _ in outputs] == [f"{name}.rsadoc" for name in originals]


def _never_read(name: str, size: int) -> BatchItem:
    """File yang harus ditolak sebelum isinya dibaca."""
    return BatchItem(
        name=name,
        size=size,
        uploaded_at=utc_now_iso(),
        read=lambda: pytest.fail(f"{name} seharusnya ditolak tanpa dibaca"),
    )


def test_oversized_file_is_rejected_with_reason_and_guidance(private_key):
    result, outputs = run_encryption_batch(
        [_never_read("terlalu_besar.wav", MAX_FILE_SIZE_BYTES + 1), _item("kecil.txt", b"halo")],
        private_key.public_key(),
        "rsa_test",
    )
    rejected, ok = result["records"]
    assert [rejected["status"], ok["status"]] == ["rejected", "success"]
    assert "10 MB" in rejected["error"]
    assert rejected["rejection"]["code"] == "too_large"
    assert "Base64" in rejected["rejection"]["why"]
    # Arahan menyesuaikan kategori file (Audio) dan menjelaskan langkah berikutnya
    assert rejected["rejection"]["guidance"][0].startswith("Audio:")
    assert rejected["category"] == "Audio"
    assert rejected["duration_seconds"] == 0
    assert len(outputs) == 1


def test_each_category_accepts_ten_files_and_rejects_the_rest(private_key):
    items = [_never_read("foto_besar.jpg", MAX_FILE_SIZE_BYTES + 1)]  # tidak memakai kuota
    items += [_item(f"foto_{i:02d}.jpg", b"jpg") for i in range(11)]
    items += [_item(f"lagu_{i:02d}.mp3", b"mp3") for i in range(10)]
    items += [_item(f"video_{i:02d}.mp4", b"mp4") for i in range(10)]
    items += [_item(f"dokumen_{i:02d}.pdf", b"pdf") for i in range(10)]

    result, outputs = run_encryption_batch(items, private_key.public_key(), "rsa_test")
    records = result["records"]

    assert len(outputs) == 40
    success = Counter(r["category"] for r in records if r["status"] == "success")
    assert success == {"Dokumen": 10, "Gambar": 10, "Audio": 10, "Video": 10}
    rejected = {r["filename"]: r["rejection"]["code"] for r in records if r["status"] == "rejected"}
    assert rejected == {"foto_besar.jpg": "too_large", "foto_10.jpg": "category_full"}
    assert records[11]["index"] == 12  # nomor tetap mengikuti urutan upload


def test_unsupported_and_already_encrypted_files_are_rejected(private_key):
    result, outputs = run_encryption_batch(
        [_never_read("arsip.zip", 10), _never_read("dokumen.pdf.rsadoc", 10), _item("a.txt", b"a")],
        private_key.public_key(),
        "rsa_test",
    )
    codes = [(r.get("rejection") or {}).get("code") for r in result["records"]]
    assert codes == ["unsupported_format", "already_encrypted", None]
    assert result["records"][0]["category"] == "Lainnya"
    assert len(outputs) == 1


def test_decryption_batch_restores_and_verifies(encrypted, originals, private_key):
    _, packages = encrypted
    calls = []
    result, outputs = run_decryption_batch(
        [_item(name, data) for name, data in packages],
        {"rsa_test": "benar123"},
        _loader(private_key, calls),
        encryption_lookup=lambda package_id: {"duration_seconds": 0.5},
    )

    assert dict(outputs) == originals
    assert calls == ["rsa_test"]  # Private Key dibuka sekali untuk seluruh batch
    records = result["records"]
    assert all(r["status"] == "success" for r in records)
    assert all(r["integrity"] == "verified" for r in records)
    assert all(r["sha256"] == r["expected_sha256"] for r in records)
    assert all(r["encryption_duration_seconds"] == 0.5 for r in records)
    assert set(records[0]["stages"]) == set(DECRYPTION_BATCH_STAGES)
    assert records[0]["stages"]["key_unlock"] > 0
    assert all(r["stages"]["key_unlock"] == 0 for r in records[1:])


def test_wrong_password_fails_each_file_with_clear_reason(encrypted, private_key):
    _, packages = encrypted
    calls = []
    result, outputs = run_decryption_batch(
        [_item(name, data) for name, data in packages[:2]],
        {"rsa_test": "salah"},
        _loader(private_key, calls),
    )
    assert outputs == []
    assert calls == ["rsa_test"]  # tidak dicoba ulang per file
    assert all("salah" in r["error"] for r in result["records"])
    assert result["key_unlocks"][0]["status"] == "failed"


def test_tampered_and_unavailable_packages_fail_individually(encrypted, private_key):
    _, packages = encrypted
    name, data = packages[0]
    tampered = json.loads(data)
    tampered["original_filename"] = "diganti.pdf"
    items = [
        _item(name, json.dumps(tampered).encode()),
        _item("rusak.rsadoc", b"{bukan json"),
        _item(*packages[1]),
    ]
    result, outputs = run_decryption_batch(
        items, {"rsa_test": "benar123"}, _loader(private_key)
    )
    statuses = [r["status"] for r in result["records"]]
    assert statuses == ["failed", "failed", "success"]
    # Nama dari header yang dipalsukan tidak dipakai di laporan
    assert result["records"][0]["filename"] == name
    assert "tag AES-GCM" in result["records"][0]["error"]
    assert len(outputs) == 1

    result, _ = run_decryption_batch(
        [_item(*packages[1])], {"rsa_test": "benar123"}, _loader(private_key),
        available_keys={"rsa_lain"},
    )
    assert "tidak tersedia" in result["records"][0]["error"]


def test_decryption_rejects_non_packages_oversized_packages_and_full_categories(private_key):
    public_key = private_key.public_key()
    _, first = run_encryption_batch(
        [_item(f"foto_{i:02d}.png", b"png") for i in range(10)], public_key, "rsa_test"
    )
    _, extra = run_encryption_batch([_item("foto_10.png", b"png")], public_key, "rsa_test")
    items = [
        _never_read("catatan.docx", 100),
        _never_read("palsu.rsadoc", MAX_PACKAGE_SIZE_BYTES + 1),
        *(_item(name, data) for name, data in first + extra),
    ]

    result, outputs = run_decryption_batch(items, {"rsa_test": "benar123"}, _loader(private_key))
    records = result["records"]

    assert len(outputs) == 10
    assert [(r.get("rejection") or {}).get("code") for r in records[:2]] == [
        "not_package",
        "package_too_large",
    ]
    last = records[-1]
    assert last["status"] == "rejected"
    assert last["rejection"]["code"] == "category_full"
    assert last["category"] == "Gambar"
    assert last["filename"] == "foto_10.png.rsadoc"
