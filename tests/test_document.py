import base64
import json
import os

import pytest

from cryptography.hazmat.primitives.asymmetric import rsa

from src.aes_manager import encrypt_data, generate_aes_key
from src.decryption_service import (
    DECRYPTION_STAGES,
    IntegrityError,
    KeyMismatchError,
    PackageError,
    decrypt_document,
    decrypt_package,
    get_encrypted_document_info,
    read_package_info,
)
from src.encryption_service import (
    ENCRYPTION_STAGES,
    encrypt_bytes,
    encrypt_document,
    estimate_encrypted_package_size,
)
from src.package_format import oaep_padding
from src.services.document_limits import MAX_FILE_SIZE_BYTES, MAX_PACKAGE_SIZE_BYTES


@pytest.fixture(scope="module")
def private_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture(scope="module")
def public_key(private_key):
    return private_key.public_key()


def _tamper(package: bytes, **changes) -> bytes:
    data = json.loads(package)
    data.update(changes)
    return json.dumps(data).encode("utf-8")


def test_document_encryption_and_decryption(tmp_path, private_key, public_key):
    original_file = tmp_path / "dokumen.txt"
    encrypted_file = tmp_path / "dokumen.rsadoc"
    content = "Belajar Hybrid Encryption RSA dan AES-256-GCM".encode("utf-8")
    original_file.write_bytes(content)

    assert encrypt_document(original_file, encrypted_file, public_key, "rsa_test").exists()
    restored = decrypt_document(encrypted_file, tmp_path / "hasil", private_key)

    assert restored.name == "dokumen.txt"
    assert restored.read_bytes() == content

    info = get_encrypted_document_info(encrypted_file)
    assert info["version"] == 2
    assert info["key_id"] == "rsa_test"
    assert info["original_size_bytes"] == len(content)
    assert info["file_category"] == "Dokumen"
    assert info["encrypted_at"]


def test_package_size_estimate_is_exact(tmp_path, public_key):
    for size in (0, 1, 1000, 123_457):
        result = encrypt_bytes(os.urandom(size), "laporan akhir.pdf", public_key, "rsa_test")
        assert len(result.package) == estimate_encrypted_package_size(
            size, "laporan akhir.pdf", public_key, "rsa_test"
        )


def test_ten_megabyte_document_fits_package_limit(public_key):
    assert estimate_encrypted_package_size(
        MAX_FILE_SIZE_BYTES, "video.mp4", public_key, "rsa_test"
    ) <= MAX_PACKAGE_SIZE_BYTES


def test_encrypt_bytes_records_every_stage(public_key, private_key):
    data = os.urandom(5000)
    encrypted = encrypt_bytes(data, "foto.png", public_key, "rsa_test")
    assert set(encrypted.stages) == set(ENCRYPTION_STAGES)
    assert all(value >= 0 for value in encrypted.stages.values())

    decrypted = decrypt_package(encrypted.package, private_key)
    assert set(decrypted.stages) == set(DECRYPTION_STAGES)
    assert decrypted.plaintext == data
    assert decrypted.integrity == "verified"
    assert decrypted.sha256 == decrypted.expected_sha256 == encrypted.sha256


def test_sha256_is_not_stored_in_plaintext(public_key):
    encrypted = encrypt_bytes(b"rahasia", "a.txt", public_key)
    assert encrypted.sha256.encode("ascii") not in encrypted.package


def test_oversized_input_and_package_are_rejected(tmp_path):
    oversized_input = tmp_path / "besar.txt"
    with oversized_input.open("wb") as file:
        file.truncate(MAX_FILE_SIZE_BYTES + 1)
    with pytest.raises(ValueError, match="10 MB"):
        encrypt_document(oversized_input, tmp_path / "hasil.rsadoc", None)

    oversized_package = tmp_path / "besar.rsadoc"
    with oversized_package.open("wb") as file:
        file.truncate(MAX_PACKAGE_SIZE_BYTES + 1)
    with pytest.raises(ValueError, match="15 MB"):
        decrypt_document(oversized_package, tmp_path / "hasil", None)


def test_wrong_private_key_is_reported(public_key):
    package = encrypt_bytes(b"Pengujian RSA dan AES", "a.txt", public_key).package
    other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    with pytest.raises(KeyMismatchError):
        decrypt_package(package, other_key)


def test_ciphertext_tampering_is_detected(public_key, private_key):
    package = encrypt_bytes(b"Dokumen yang akan diuji", "a.txt", public_key).package
    data = json.loads(package)
    ciphertext = bytearray(base64.b64decode(data["ciphertext"]))
    ciphertext[0] ^= 1
    tampered = _tamper(package, ciphertext=base64.b64encode(ciphertext).decode("ascii"))

    with pytest.raises(IntegrityError, match="tag AES-GCM"):
        decrypt_package(tampered, private_key)


@pytest.mark.parametrize(
    "changes",
    [
        {"original_filename": "virus.exe"},
        {"original_size_bytes": 1},
        {"key_id": "rsa_lain"},
        {"encrypted_at": "2020-01-01T00:00:00.000+00:00"},
        {"version": 1},  # downgrade ke format lama tanpa AAD
    ],
)
def test_header_tampering_is_detected(public_key, private_key, changes):
    package = encrypt_bytes(b"isi dokumen", "laporan.pdf", public_key, "rsa_test").package
    with pytest.raises(IntegrityError):
        decrypt_package(_tamper(package, **changes), private_key)


def test_invalid_packages_are_rejected():
    with pytest.raises(PackageError):
        read_package_info(b"bukan json")
    with pytest.raises(PackageError, match="Versi"):
        read_package_info(json.dumps({"version": 99}).encode())


def test_version_1_packages_still_decrypt(public_key, private_key):
    """Paket lama (tanpa AAD dan tanpa hash) harus tetap bisa dibuka."""
    content = b"dokumen lama"
    aes_key = generate_aes_key()
    nonce, ciphertext, tag = encrypt_data(content, aes_key)
    package = json.dumps(
        {
            "version": 1,
            "algorithm": "AES-256-GCM",
            "key_encryption": "RSA-OAEP-SHA256",
            "key_id": None,
            "original_filename": "lama.txt",
            "original_size_bytes": len(content),
            "encrypted_aes_key": base64.b64encode(
                public_key.encrypt(aes_key, oaep_padding())
            ).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "ciphertext": base64.b64encode(ciphertext).decode(),
            "authentication_tag": base64.b64encode(tag).decode(),
        }
    ).encode()

    result = decrypt_package(package, private_key)
    assert result.plaintext == content
    assert result.integrity == "tag_only"
    assert result.expected_sha256 is None
