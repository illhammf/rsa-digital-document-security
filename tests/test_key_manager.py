
from pathlib import Path
import tempfile

import pytest

import src.key_manager as key_manager

from src.key_manager import (
    generate_key_pair,
    list_key_pairs,
    load_public_key,
    load_private_key,
    get_active_key_id,
    set_active_key,
    delete_key_pair,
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
