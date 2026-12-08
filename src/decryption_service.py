
import base64
import json

from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

from src.aes_manager import decrypt_data
from src.services.document_limits import MAX_UPLOAD_SIZE_BYTES


def get_encrypted_document_info(
    encrypted_path: str | Path,
) -> dict:
    encrypted_path = Path(encrypted_path)
    if not encrypted_path.is_file():
        raise FileNotFoundError("File terenkripsi tidak ditemukan.")
    if encrypted_path.stat().st_size > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError("Ukuran file terenkripsi melebihi batas upload 10 MB.")

    try:
        package = json.loads(
            encrypted_path.read_text(encoding="utf-8")
        )
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError("Paket terenkripsi tidak valid.") from error

    if not isinstance(package, dict):
        raise ValueError("Paket terenkripsi tidak valid.")
    if package.get("version") != 1:
        raise ValueError("Versi paket tidak didukung.")

    original_filename = package.get("original_filename")
    if isinstance(original_filename, str):
        original_filename = Path(original_filename).name
    else:
        original_filename = None

    original_size = package.get("original_size_bytes")
    if (
        isinstance(original_size, bool)
        or not isinstance(original_size, int)
        or original_size < 0
    ):
        original_size = None

    key_id = package.get("key_id")
    if key_id is not None and not isinstance(key_id, str):
        raise ValueError("Identitas RSA Key pada paket tidak valid.")

    return {
        "key_id": key_id,
        "original_filename": original_filename,
        "original_size_bytes": original_size,
    }


# =========================================================
# READ ENCRYPTED KEY ID
# =========================================================

def get_encrypted_key_id(
    encrypted_path: str | Path
) -> str | None:
    """
    Mengambil identitas RSA Key dari paket terenkripsi.
    """

    return get_encrypted_document_info(encrypted_path)["key_id"]


# =========================================================
# DECRYPT DOCUMENT
# =========================================================

def decrypt_document(
    encrypted_path: str | Path,
    output_dir: str | Path,
    private_key
) -> Path:
    """
    Membuka kunci AES menggunakan RSA Private Key,
    kemudian mendekripsi dokumen menggunakan AES-GCM.
    """

    encrypted_path = Path(encrypted_path)
    output_dir = Path(output_dir)

    if not encrypted_path.is_file():
        raise FileNotFoundError(
            f"File terenkripsi tidak ditemukan: {encrypted_path}"
        )

    if encrypted_path.stat().st_size > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError("Ukuran file terenkripsi melebihi batas upload 10 MB.")

    # Membaca paket terenkripsi
    package = json.loads(
        encrypted_path.read_text(encoding="utf-8")
    )

    if package.get("version") != 1:
        raise ValueError(
            "Versi paket tidak didukung."
        )

    if package.get("algorithm") != "AES-256-GCM":
        raise ValueError(
            "Algoritma enkripsi tidak dikenali."
        )

    if package.get("key_encryption") != "RSA-OAEP-SHA256":
        raise ValueError(
            "Metode pengamanan kunci tidak dikenali."
        )

    # Mengambil komponen paket
    encrypted_aes_key = base64.b64decode(
        package["encrypted_aes_key"],
        validate=True
    )

    nonce = base64.b64decode(
        package["nonce"],
        validate=True
    )

    ciphertext = base64.b64decode(
        package["ciphertext"],
        validate=True
    )

    tag = base64.b64decode(
        package["authentication_tag"],
        validate=True
    )

    # Membuka AES Key menggunakan RSA Private Key
    aes_key = private_key.decrypt(
        encrypted_aes_key,
        padding.OAEP(
            mgf=padding.MGF1(
                algorithm=hashes.SHA256()
            ),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    # Dekripsi dokumen menggunakan AES-GCM
    plaintext = decrypt_data(
        nonce,
        ciphertext,
        tag,
        aes_key
    )

    # Mengambil nama file saja
    original_filename = Path(
        package["original_filename"]
    ).name

    if not original_filename:
        raise ValueError(
            "Nama dokumen tidak valid."
        )

    output_dir.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path = output_dir / original_filename

    if output_path.exists():
        raise FileExistsError(
            f"File tujuan sudah tersedia: {output_path}"
        )

    output_path.write_bytes(plaintext)

    return output_path
