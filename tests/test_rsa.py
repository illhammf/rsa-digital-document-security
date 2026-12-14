import pytest

from cryptography.exceptions import InvalidKey

from src.rsa_manager import (
    decrypt_text,
    encrypt_text,
    generate_key_pair,
    load_private_key,
    load_public_key,
)


PASSWORD = "PasswordRSA2026"


@pytest.fixture(scope="module")
def key_pair():
    # conftest.py mengarahkan rsa_manager ke folder sementara
    generate_key_pair(PASSWORD)
    return load_private_key(PASSWORD), load_public_key()


def test_key_generation(key_pair):
    private_key, public_key = key_pair
    assert private_key is not None
    assert public_key is not None


def test_encryption_and_decryption(key_pair):
    private_key, public_key = key_pair
    plaintext = "Belajar Algoritma RSA"

    ciphertext = encrypt_text(plaintext, public_key)

    assert ciphertext != plaintext.encode("utf-8")
    assert decrypt_text(ciphertext, private_key) == plaintext


def test_wrong_password(key_pair):
    with pytest.raises((ValueError, TypeError, InvalidKey)):
        load_private_key("PasswordSalah2026")


def test_password_must_be_at_least_8_characters():
    with pytest.raises(ValueError, match="8 karakter"):
        generate_key_pair("pendek")
