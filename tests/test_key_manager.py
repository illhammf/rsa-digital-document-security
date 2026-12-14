
from pathlib import Path
import tempfile
import json

import pytest

import src.key_manager as key_manager

from src.encryption_service import encrypt_document
from src.decryption_service import decrypt_document

from src.key_manager import (
    archive_key,
    generate_key_pair,
    list_key_pairs,
    load_public_key,
    load_private_key,
    get_active_key_id,
    set_active_key,
    delete_key_pair,
    unarchive_key,
)


# =========================================================
# ISOLATED TEST STORAGE
# =========================================================

@pytest.fixture(autouse=True)
def isolated_key_storage(monkeypatch):

    with tempfile.TemporaryDirectory() as temp_dir:

        root = Path(temp_dir)

        monkeypatch.setattr(
            key_manager,
            "KEYS_DIR",
            root / "keys"
        )

        monkeypatch.setattr(
            key_manager,
            "KEY_PAIRS_DIR",
            root / "keys" / "key_pairs"
        )

        monkeypatch.setattr(
            key_manager,
            "REGISTRY_PATH",
            root / "keys" / "key_registry.json"
        )

        monkeypatch.setattr(
            key_manager,
            "LEGACY_PRIVATE_KEY",
            root / "keys" / "private_key.pem"
        )

        monkeypatch.setattr(
            key_manager,
            "LEGACY_PUBLIC_KEY",
            root / "keys" / "public_key.pem"
        )

        yield


# =========================================================
# TEST MULTIPLE RSA KEY GENERATION
# =========================================================

def test_generate_multiple_keys():

    first = generate_key_pair(
        "PasswordPertama123"
    )

    second = generate_key_pair(
        "PasswordKedua123"
    )

    keys = list_key_pairs()

    assert first["key_id"] != second["key_id"]

    assert len(keys) == 2

    assert get_active_key_id() == second["key_id"]


# =========================================================
# TEST LOADING DIFFERENT KEYS
# =========================================================

def test_load_different_keys():

    first = generate_key_pair(
        "PasswordPertama123"
    )

    public_key = load_public_key(
        first["key_id"]
    )

    private_key = load_private_key(
        first["key_id"],
        "PasswordPertama123"
    )

    assert public_key is not None

    assert private_key is not None


# =========================================================
# TEST SET ACTIVE KEY
# =========================================================

def test_set_active_key():

    first = generate_key_pair(
        "PasswordPertama123"
    )

    second = generate_key_pair(
        "PasswordKedua123"
    )

    set_active_key(
        first["key_id"]
    )

    assert get_active_key_id() == first["key_id"]


# =========================================================
# TEST WRONG PASSWORD
# =========================================================

def test_wrong_password():

    generated = generate_key_pair(
        "PasswordBenar123"
    )

    with pytest.raises(ValueError):

        load_private_key(
            generated["key_id"],
            "PasswordSalah123"
        )


# =========================================================
# TEST INVALID KEY ID
# =========================================================

def test_invalid_key_id():

    with pytest.raises(ValueError):

        load_public_key(
            "invalid_key"
        )


def test_delete_non_active_key():
    first = generate_key_pair("PasswordPertama123")
    second = generate_key_pair("PasswordKedua123")

    delete_key_pair(first["key_id"])

    assert [item["key_id"] for item in list_key_pairs()] == [second["key_id"]]
    assert get_active_key_id() == second["key_id"]


def test_active_key_requires_replacement_before_delete():
    active = generate_key_pair("PasswordAktif123")
    replacement = generate_key_pair("PasswordBaru123")
    set_active_key(active["key_id"])

    with pytest.raises(ValueError, match="pengganti"):
        delete_key_pair(active["key_id"])

    delete_key_pair(active["key_id"], replacement["key_id"])
    assert get_active_key_id() == replacement["key_id"]


def test_archive_key_keeps_pair_available_for_decryption():
    key = generate_key_pair("PasswordArsip123")
    replacement = generate_key_pair("PasswordPengganti123")
    set_active_key(replacement["key_id"])

    archive_key(key["key_id"])

    listed = next(
        item for item in list_key_pairs()
        if item["key_id"] == key["key_id"]
    )
    assert listed["is_archived"] is True
    assert listed["available"] is True

    private_key = load_private_key(
        key["key_id"],
        "PasswordArsip123",
    )
    public_key = load_public_key(key["key_id"])
    assert private_key is not None
    assert public_key is not None

    unarchive_key(key["key_id"])
    listed = next(
        item for item in list_key_pairs()
        if item["key_id"] == key["key_id"]
    )
    assert listed["is_archived"] is False


def test_active_key_cannot_be_archived_without_replacement():
    active = generate_key_pair("PasswordAktif123")
    replacement = generate_key_pair("PasswordBaru123")

    set_active_key(active["key_id"])

    with pytest.raises(ValueError, match="pengganti"):
        archive_key(active["key_id"])

    archive_key(active["key_id"], replacement["key_id"])
    assert get_active_key_id() == replacement["key_id"]


def test_three_keys_decrypt_after_active_key_changes():
    passwords = {
        "A": "PasswordKeyA123",
        "B": "PasswordKeyB123",
        "C": "PasswordKeyC123",
    }
    generated = {
        label: generate_key_pair(password)
        for label, password in passwords.items()
    }

    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)

        packages = {}
        for label, result in generated.items():
            set_active_key(result["key_id"])
            source = root / f"{label}.txt"
            package = root / f"{label}.rsadoc"
            source.write_text(f"Dokumen milik key {label}", encoding="utf-8")
            encrypt_document(
                source,
                package,
                load_public_key(result["key_id"]),
                key_id=result["key_id"],
            )
            packages[label] = (package, result["key_id"])

            metadata = json.loads(package.read_text(encoding="utf-8"))
            assert metadata["key_id"] == result["key_id"]

        set_active_key(generated["C"]["key_id"])

        for label, (package, key_id) in packages.items():
            private_key = load_private_key(
                key_id,
                passwords[label],
            )
            output_dir = root / f"hasil_{label}"
            restored = decrypt_document(
                package,
                output_dir,
                private_key,
            )
            assert restored.read_text(encoding="utf-8") == (
                f"Dokumen milik key {label}"
            )


# =========================================================
# TEST LEGACY MIGRATION (sekali saja, tidak menghidupkan key terhapus)
# =========================================================

def _write_legacy_key(password="PasswordLama123"):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_manager.KEYS_DIR.mkdir(parents=True, exist_ok=True)
    key_manager.LEGACY_PRIVATE_KEY.write_bytes(
        private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(password.encode()),
        )
    )
    key_manager.LEGACY_PUBLIC_KEY.write_bytes(
        private_key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )


def test_legacy_key_is_migrated_once_into_empty_registry():
    _write_legacy_key()

    key_id = key_manager.migrate_legacy_key()

    assert key_id is not None
    assert [item["key_id"] for item in list_key_pairs()] == [key_id]
    assert get_active_key_id() == key_id
    assert key_manager.migrate_legacy_key() is None


def test_deleted_legacy_key_does_not_come_back():
    _write_legacy_key()
    legacy_id = key_manager.migrate_legacy_key()
    replacement = generate_key_pair("PasswordBaru123", set_as_active=True)

    delete_key_pair(legacy_id)
    key_manager.migrate_legacy_key()  # dipanggil di setiap rerun aplikasi

    remaining = [item["key_id"] for item in list_key_pairs()]
    assert remaining == [replacement["key_id"]]


def test_legacy_key_is_not_imported_into_registry_in_use():
    existing = generate_key_pair("PasswordAda123")
    _write_legacy_key()

    assert key_manager.migrate_legacy_key() is None
    assert [item["key_id"] for item in list_key_pairs()] == [existing["key_id"]]
