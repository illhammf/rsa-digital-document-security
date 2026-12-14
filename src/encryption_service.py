import hashlib
import json
import time
import uuid

from dataclasses import dataclass
from pathlib import Path

from src.aes_manager import TAG_SIZE, encrypt_data, generate_aes_key
from src.file_manager import get_file_category
from src.package_format import (
    ALGORITHM,
    KEY_ENCRYPTION,
    PACKAGE_FORMAT,
    PACKAGE_VERSION,
    b64encode,
    build_associated_data,
    oaep_padding,
)
from src.services.document_limits import (
    MAX_FILE_SIZE_BYTES,
    MAX_FILE_SIZE_MB,
    MAX_PACKAGE_SIZE_BYTES,
    MAX_PACKAGE_SIZE_MB,
    utc_now_iso,
)


# Tahap enkripsi yang diukur waktunya (urutan = urutan proses)
ENCRYPTION_STAGES = {
    "read": "Baca file & hash SHA-256",
    "aes_keygen": "Generate AES-256 key",
    "aes_encrypt": "Enkripsi AES-256-GCM",
    "rsa_wrap": "Enkripsi AES key (RSA-OAEP)",
    "packaging": "Packaging Base64 + JSON",
}

_TIMESTAMP_PLACEHOLDER = "2000-01-01T00:00:00.000+00:00"


@dataclass
class EncryptionResult:
    package: bytes
    package_id: str
    sha256: str
    encrypted_at: str
    category: str
    stages: dict

    @property
    def total_seconds(self) -> float:
        return sum(self.stages.values())


def _clean_filename(filename: str) -> str:
    name = Path(str(filename).replace("\\", "/")).name
    if not name:
        raise ValueError("Nama dokumen tidak valid.")
    return name


def _category_for(filename: str) -> str:
    try:
        return get_file_category(filename)
    except ValueError:
        return "Lainnya"


def _metadata_bytes(sha256: str) -> bytes:
    return json.dumps(
        {"sha256": sha256},
        separators=(",", ":"),
    ).encode("ascii")


def _serialize(package: dict) -> bytes:
    return json.dumps(package, indent=4).encode("utf-8")


def _build_package(
    header: dict,
    encrypted_aes_key: bytes,
    nonce: bytes,
    ciphertext: bytes,
    tag: bytes,
    metadata_nonce: bytes,
    encrypted_metadata: bytes,
) -> dict:
    return {
        **header,
        "encrypted_aes_key": b64encode(encrypted_aes_key),
        "nonce": b64encode(nonce),
        "ciphertext": b64encode(ciphertext),
        "authentication_tag": b64encode(tag),
        "metadata_nonce": b64encode(metadata_nonce),
        "encrypted_metadata": b64encode(encrypted_metadata),
    }


def estimate_encrypted_package_size(
    plaintext_size: int,
    original_filename: str,
    public_key,
    key_id: str | None = None,
) -> int:
    """Ukuran paket .rsadoc yang akan dihasilkan (tepat, dalam byte)."""
    if plaintext_size < 0:
        raise ValueError("Ukuran dokumen tidak boleh negatif.")

    filename = _clean_filename(original_filename)
    encrypted_key_size = (public_key.key_size + 7) // 8
    header = {
        "format": PACKAGE_FORMAT,
        "version": PACKAGE_VERSION,
        "package_id": "0" * 32,
        "algorithm": ALGORITHM,
        "key_encryption": KEY_ENCRYPTION,
        "key_id": key_id,
        "original_filename": filename,
        "original_size_bytes": plaintext_size,
        "file_category": _category_for(filename),
        "encrypted_at": _TIMESTAMP_PLACEHOLDER,
    }
    template = _build_package(
        header,
        encrypted_aes_key=b"\0" * encrypted_key_size,
        nonce=b"\0" * 12,
        ciphertext=b"",
        tag=b"\0" * TAG_SIZE,
        metadata_nonce=b"\0" * 12,
        encrypted_metadata=b"\0" * (len(_metadata_bytes("0" * 64)) + TAG_SIZE),
    )
    encoded_ciphertext_size = 4 * ((plaintext_size + 2) // 3)
    return len(_serialize(template)) + encoded_ciphertext_size


def encrypt_bytes(
    plaintext: bytes,
    filename: str,
    public_key,
    key_id: str | None = None,
) -> EncryptionResult:
    """
    Mengenkripsi isi dokumen (bytes) menjadi paket .rsadoc.

    Alur hybrid encryption:
    1. Hitung SHA-256 dokumen asli.
    2. Buat AES-256 key acak untuk dokumen ini.
    3. Enkripsi dokumen dengan AES-256-GCM (header sebagai AAD).
    4. Enkripsi AES key dengan RSA Public Key (RSA-OAEP-SHA256).
    5. Susun paket JSON + Base64.

    Waktu setiap tahap dicatat di EncryptionResult.stages (detik).
    """

    filename = _clean_filename(filename)
    if len(plaintext) > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            f"Ukuran dokumen melebihi batas {MAX_FILE_SIZE_MB} MB."
        )

    stages = {}

    started = time.perf_counter()
    sha256 = hashlib.sha256(plaintext).hexdigest()
    stages["read"] = time.perf_counter() - started

    started = time.perf_counter()
    aes_key = generate_aes_key()
    stages["aes_keygen"] = time.perf_counter() - started

    category = _category_for(filename)
    encrypted_at = utc_now_iso()
    header = {
        "format": PACKAGE_FORMAT,
        "version": PACKAGE_VERSION,
        "package_id": uuid.uuid4().hex,
        "algorithm": ALGORITHM,
        "key_encryption": KEY_ENCRYPTION,
        "key_id": key_id,
        "original_filename": filename,
        "original_size_bytes": len(plaintext),
        "file_category": category,
        "encrypted_at": encrypted_at,
    }
    associated_data = build_associated_data(header)

    started = time.perf_counter()
    nonce, ciphertext, tag = encrypt_data(plaintext, aes_key, associated_data)
    metadata_nonce, metadata_ciphertext, metadata_tag = encrypt_data(
        _metadata_bytes(sha256),
        aes_key,
        associated_data,
    )
    stages["aes_encrypt"] = time.perf_counter() - started

    started = time.perf_counter()
    encrypted_aes_key = public_key.encrypt(aes_key, oaep_padding())
    stages["rsa_wrap"] = time.perf_counter() - started

    started = time.perf_counter()
    package = _serialize(
        _build_package(
            header,
            encrypted_aes_key,
            nonce,
            ciphertext,
            tag,
            metadata_nonce,
            metadata_ciphertext + metadata_tag,
        )
    )
    stages["packaging"] = time.perf_counter() - started

    if len(package) > MAX_PACKAGE_SIZE_BYTES:
        raise ValueError(
            f"Ukuran paket .rsadoc melebihi batas {MAX_PACKAGE_SIZE_MB} MB."
        )

    return EncryptionResult(
        package=package,
        package_id=header["package_id"],
        sha256=sha256,
        encrypted_at=encrypted_at,
        category=category,
        stages=stages,
    )


def encrypt_document(
    input_path: str | Path,
    output_path: str | Path,
    public_key,
    key_id: str | None = None,
) -> Path:
    """
    Mengenkripsi file di disk dan menyimpan paket .rsadoc.
    """

    input_path = Path(input_path)
    output_path = Path(output_path)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Dokumen tidak ditemukan: {input_path}"
        )

    if input_path.stat().st_size > MAX_FILE_SIZE_BYTES:
        raise ValueError(
            f"Ukuran dokumen melebihi batas {MAX_FILE_SIZE_MB} MB."
        )

    if input_path.resolve() == output_path.resolve():
        raise ValueError(
            "File output tidak boleh sama dengan file input."
        )

    result = encrypt_bytes(
        input_path.read_bytes(),
        input_path.name,
        public_key,
        key_id,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(result.package)

    return output_path
