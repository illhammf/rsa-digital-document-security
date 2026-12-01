import pytest

from src.key_manager import (
    generate_key_pair,
    list_key_pairs,
    load_public_key,
    load_private_key,
    get_active_key_id,
    set_active_key,
    calculate_fingerprint,
)


def test_generate_multiple_keys():

    first = generate_key_pair("PasswordPertama123")

    second = generate_key_pair("PasswordKedua123")

    keys = list_key_pairs()

    assert first["key_id"] != second["key_id"]

    assert len(keys) == 2

    assert get_active_key_id() == second["key_id"]


def test_load_different_keys():

    first = generate_key_pair("PasswordPertama123")

    public_key = load_public_key(
        first["key_id"]
    )

    private_key = load_private_key(
        first["key_id"],
        "PasswordPertama123"
    )

    assert public_key is not None

    assert private_key is not None


def test_set_active_key():

    first = generate_key_pair("PasswordPertama123")

    second = generate_key_pair("PasswordKedua123")

    set_active_key(first["key_id"])

    assert get_active_key_id() == first["key_id"]


def test_wrong_password():

    generated = generate_key_pair("PasswordBenar123")

    with pytest.raises(ValueError):

        load_private_key(
            generated["key_id"],
            "PasswordSalah123"
        )


def test_invalid_key_id():

    with pytest.raises(ValueError):

        load_public_key("invalid_key")
