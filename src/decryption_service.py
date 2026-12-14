import hashlib
import json
import time

from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag

from src.aes_manager import TAG_SIZE, decrypt_data
from src.package_format import (
    ALGORITHM,
    KEY_ENCRYPTION,
    SUPPORTED_VERSIONS,
    b64decode,
    build_associated_data,
    oaep_padding,
)
from src.services.document_limits import (
    MAX_PACKAGE_SIZE_BYTES,
    MAX_PACKAGE_SIZE_MB,
)


# Tahap dekripsi yang diukur waktunya (urutan = urutan proses)
DECRYPTION_STAGES = {
    "parse": "Baca & parsing paket",
    "rsa_unwrap": "Dekripsi AES key (RSA-OAEP)",
    "aes_decrypt": "Dekripsi AES-256-GCM + cek tag",
    "verify": "Verifikasi hash SHA-256",
}


class PackageError(ValueError):
    """Paket .rsadoc rusak atau formatnya tidak dikenali."""


class KeyMismatchError(ValueError):
    """AES key tidak bisa dibuka dengan Private Key yang dipakai."""


class IntegrityError(ValueError):
    """Isi atau metadata paket telah diubah (tag/hash tidak cocok)."""


@dataclass
class ParsedPackage:
    info: dict
    header: dict
    encrypted_aes_key: bytes
    nonce: bytes
    ciphertext: bytes
    tag: bytes
    metadata_nonce: bytes | None
    encrypted_metadata: bytes | None

    @property
    def version(self) -> int:
        return self.info["version"]


@dataclass
class DecryptionResult:
    plaintext: bytes
    filename: str
    info: dict
    stages: dict
    sha256: str
    expected_sha256: str | None
    integrity: str  # "verified" (v2: tag + hash) atau "tag_only" (v1)

    @property
    def total_seconds(self) -> float:
        return sum(self.stages.values())


def _decode_field(package: dict, name: str) -> bytes:
    if name not in package:
        raise PackageError(f"Field '{name}' tidak ada di paket.")
    try:
        return b64decode(package[name])
    except ValueError as error:
        raise PackageError(f"Field '{name}' bukan Base64 yang valid.") from error


def parse_package(data: bytes) -> ParsedPackage:
    """Validasi struktur paket .rsadoc dan decode komponen Base64."""

    if len(data) > MAX_PACKAGE_SIZE_BYTES:
        raise PackageError(
            f"Ukuran file terenkripsi melebihi batas {MAX_PACKAGE_SIZE_MB} MB."
        )

    try:
        package = json.loads(data.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise PackageError("Paket terenkripsi tidak valid (bukan JSON .rsadoc).") from error

    if not isinstance(package, dict):
        raise PackageError("Paket terenkripsi tidak valid.")

    version = package.get("version")
    if isinstance(version, bool) or version not in SUPPORTED_VERSIONS:
        raise PackageError("Versi paket tidak didukung.")
    if package.get("algorithm") != ALGORITHM:
        raise PackageError("Algoritma enkripsi tidak dikenali.")
    if package.get("key_encryption") != KEY_ENCRYPTION:
        raise PackageError("Metode pengamanan kunci tidak dikenali.")

    raw_filename = package.get("original_filename")
    if not isinstance(raw_filename, str):
        raise PackageError("Nama dokumen pada paket tidak valid.")
    filename = Path(raw_filename.replace("\\", "/")).name
    if not filename:
        raise PackageError("Nama dokumen pada paket tidak valid.")

    original_size = package.get("original_size_bytes")
    if (
        isinstance(original_size, bool)
        or not isinstance(original_size, int)
        or original_size < 0
    ):
        original_size = None

    key_id = package.get("key_id")
    if key_id is not None and not isinstance(key_id, str):
        raise PackageError("Identitas RSA Key pada paket tidak valid.")

    encrypted_at = package.get("encrypted_at")
    category = package.get("file_category")
    package_id = package.get("package_id")

    info = {
        "version": version,
        "package_id": package_id if isinstance(package_id, str) else None,
        "key_id": key_id,
        "original_filename": filename,
        "original_size_bytes": original_size,
        "file_category": category if isinstance(category, str) else None,
        "encrypted_at": encrypted_at if isinstance(encrypted_at, str) else None,
    }

    metadata_nonce = None
    encrypted_metadata = None
    if version >= 2:
        metadata_nonce = _decode_field(package, "metadata_nonce")
        encrypted_metadata = _decode_field(package, "encrypted_metadata")
        if len(encrypted_metadata) <= TAG_SIZE:
            raise PackageError("Metadata terenkripsi tidak valid.")

    return ParsedPackage(
        info=info,
        header=package,
        encrypted_aes_key=_decode_field(package, "encrypted_aes_key"),
        nonce=_decode_field(package, "nonce"),
        ciphertext=_decode_field(package, "ciphertext"),
        tag=_decode_field(package, "authentication_tag"),
        metadata_nonce=metadata_nonce,
        encrypted_metadata=encrypted_metadata,
    )


def read_package_info(data: bytes) -> dict:
    """Metadata paket untuk ditampilkan sebelum dekripsi."""
    return parse_package(data).info


def decrypt_package(package: ParsedPackage | bytes, private_key) -> DecryptionResult:
    """
    Membuka paket .rsadoc:
    1. Parsing paket (jika masih berupa bytes).
    2. Membuka AES key dengan RSA Private Key (RSA-OAEP).
    3. Dekripsi AES-256-GCM sekaligus verifikasi authentication tag.
    4. Bandingkan SHA-256 hasil dengan SHA-256 asli (paket versi 2).

    Waktu setiap tahap dicatat di DecryptionResult.stages (detik).
    """

    stages = {}
    if not isinstance(package, ParsedPackage):
        started = time.perf_counter()
        package = parse_package(package)
        stages["parse"] = time.perf_counter() - started

    started = time.perf_counter()
    try:
        aes_key = private_key.decrypt(package.encrypted_aes_key, oaep_padding())
    except ValueError as error:
        raise KeyMismatchError(
            "AES key tidak dapat dibuka: Private Key tidak cocok dengan paket ini."
        ) from error
    stages["rsa_unwrap"] = time.perf_counter() - started

    associated_data = (
        build_associated_data(package.header) if package.version >= 2 else None
    )

    started = time.perf_counter()
    try:
        plaintext = decrypt_data(
            package.nonce,
            package.ciphertext,
            package.tag,
            aes_key,
            associated_data,
        )
        expected_sha256 = None
        if package.version >= 2:
            metadata = decrypt_data(
                package.metadata_nonce,
                package.encrypted_metadata[:-TAG_SIZE],
                package.encrypted_metadata[-TAG_SIZE:],
                aes_key,
                associated_data,
            )
            expected_sha256 = json.loads(metadata.decode("ascii"))["sha256"]
    except InvalidTag as error:
        raise IntegrityError(
            "Verifikasi tag AES-GCM gagal: isi atau metadata paket telah diubah."
        ) from error
    stages["aes_decrypt"] = time.perf_counter() - started

    started = time.perf_counter()
    sha256 = hashlib.sha256(plaintext).hexdigest()
    if expected_sha256 is not None and sha256 != expected_sha256:
        raise IntegrityError("Hash SHA-256 hasil dekripsi tidak sama dengan dokumen asli.")
    expected_size = package.info["original_size_bytes"]
    if package.version >= 2 and expected_size != len(plaintext):
        raise IntegrityError("Ukuran hasil dekripsi tidak sama dengan dokumen asli.")
    stages["verify"] = time.perf_counter() - started

    return DecryptionResult(
        plaintext=plaintext,
        filename=package.info["original_filename"],
        info=package.info,
        stages=stages,
        sha256=sha256,
        expected_sha256=expected_sha256,
        integrity="verified" if expected_sha256 else "tag_only",
    )


# =========================================================
# FILE-BASED API (dipakai oleh tes dan skrip)
# =========================================================

def _read_package_file(encrypted_path: str | Path) -> bytes:
    encrypted_path = Path(encrypted_path)
    if not encrypted_path.is_file():
        raise FileNotFoundError(
            f"File terenkripsi tidak ditemukan: {encrypted_path}"
        )
    if encrypted_path.stat().st_size > MAX_PACKAGE_SIZE_BYTES:
        raise PackageError(
            f"Ukuran file terenkripsi melebihi batas {MAX_PACKAGE_SIZE_MB} MB."
        )
    return encrypted_path.read_bytes()


def get_encrypted_document_info(encrypted_path: str | Path) -> dict:
    return read_package_info(_read_package_file(encrypted_path))


def get_encrypted_key_id(encrypted_path: str | Path) -> str | None:
    """
    Mengambil identitas RSA Key dari paket terenkripsi.
    """

    return get_encrypted_document_info(encrypted_path)["key_id"]


def decrypt_document(
    encrypted_path: str | Path,
    output_dir: str | Path,
    private_key,
) -> Path:
    """
    Mendekripsi paket .rsadoc di disk ke output_dir.
    """

    result = decrypt_package(_read_package_file(encrypted_path), private_key)

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / result.filename

    if output_path.exists():
        raise FileExistsError(
            f"File tujuan sudah tersedia: {output_path}"
        )

    output_path.write_bytes(result.plaintext)

    return output_path
