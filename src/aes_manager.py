
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


# Konfigurasi AES-256-GCM
KEY_SIZE = 256
NONCE_SIZE = 12
TAG_SIZE = 16


def generate_aes_key() -> bytes:
    """
    Menghasilkan AES key sepanjang 256 bit.
    """

    return AESGCM.generate_key(bit_length=KEY_SIZE)


def encrypt_data(
    plaintext: bytes,
    key: bytes
) -> tuple[bytes, bytes, bytes]:
    """
    Mengenkripsi data menggunakan AES-256-GCM.

    Returns:
        nonce, ciphertext, authentication_tag
    """

    if len(key) != 32:
        raise ValueError("AES-256 membutuhkan key 32 byte.")

    # Membuat nonce acak 96 bit
    nonce = os.urandom(NONCE_SIZE)

    aesgcm = AESGCM(key)

    # Hasil encrypt berisi ciphertext + authentication tag
    encrypted_data = aesgcm.encrypt(
        nonce,
        plaintext,
        None
    )

    ciphertext = encrypted_data[:-TAG_SIZE]
    authentication_tag = encrypted_data[-TAG_SIZE:]

    return nonce, ciphertext, authentication_tag


def decrypt_data(
    nonce: bytes,
    ciphertext: bytes,
    authentication_tag: bytes,
    key: bytes
) -> bytes:
    """
    Mendekripsi data menggunakan AES-256-GCM.
    """

    if len(key) != 32:
        raise ValueError("AES-256 membutuhkan key 32 byte.")

    if len(nonce) != NONCE_SIZE:
        raise ValueError("Nonce harus sepanjang 12 byte.")

    if len(authentication_tag) != TAG_SIZE:
        raise ValueError("Authentication tag harus 16 byte.")

    aesgcm = AESGCM(key)

    # Menggabungkan ciphertext dan authentication tag
    encrypted_data = ciphertext + authentication_tag

    # Akan menghasilkan InvalidTag jika autentikasi gagal
    plaintext = aesgcm.decrypt(
        nonce,
        encrypted_data,
        None
    )

    return plaintext
