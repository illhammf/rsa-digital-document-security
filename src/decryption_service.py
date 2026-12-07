
import base64
import json

from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

from src.aes_manager import decrypt_data


# =========================================================
# READ ENCRYPTED KEY ID
# =========================================================

def get_encrypted_key_id(
    encrypted_path: str | Path
) -> str | None:
    """
    Mengambil identitas RSA Key dari paket terenkripsi.
    """

    encrypted_path = Path(encrypted_path)

    if not encrypted_path.is_file():
        raise FileNotFoundError(
            "File terenkripsi tidak ditemukan."
        )

    package = json.loads(
        encrypted_path.read_text(encoding="utf-8")
    )

    if package.get("version") != 1:
        raise ValueError(
            "Versi paket tidak didukung."
        )

    return package.get("key_id")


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
