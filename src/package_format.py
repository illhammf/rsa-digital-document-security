"""Format paket .rsadoc yang dipakai bersama oleh enkripsi dan dekripsi.

Versi 2 (saat ini):
- Header (nama file, ukuran, key_id, waktu enkripsi, dst.) disimpan terbuka,
  tetapi diautentikasi sebagai AAD AES-GCM. Mengubah satu karakter header
  akan membuat dekripsi gagal.
- Hash SHA-256 dokumen asli disimpan terenkripsi (encrypted_metadata) agar
  hasil dekripsi bisa diverifikasi tanpa membocorkan hash ke pihak luar.

Versi 1 (lama) tetap bisa didekripsi, tanpa AAD dan tanpa verifikasi hash.
"""

import base64
import json

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding


PACKAGE_FORMAT = "rsadoc"
PACKAGE_VERSION = 2
SUPPORTED_VERSIONS = (1, 2)

ALGORITHM = "AES-256-GCM"
KEY_ENCRYPTION = "RSA-OAEP-SHA256"

# Urutan field header yang ikut diautentikasi (AAD)
HEADER_FIELDS = (
    "format",
    "version",
    "package_id",
    "algorithm",
    "key_encryption",
    "key_id",
    "original_filename",
    "original_size_bytes",
    "file_category",
    "encrypted_at",
)


def oaep_padding() -> padding.OAEP:
    return padding.OAEP(
        mgf=padding.MGF1(algorithm=hashes.SHA256()),
        algorithm=hashes.SHA256(),
        label=None,
    )


def build_associated_data(header: dict) -> bytes:
    """Serialisasi header yang deterministik untuk dipakai sebagai AAD."""
    canonical = {name: header.get(name) for name in HEADER_FIELDS}
    return json.dumps(
        canonical,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")


def b64encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def b64decode(value) -> bytes:
    if not isinstance(value, str):
        raise ValueError("Field Base64 tidak valid.")
    return base64.b64decode(value, validate=True)
