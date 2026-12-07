
import base64
import json

from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

from src.aes_manager import generate_aes_key, encrypt_data


def encrypt_document(
    input_path: str | Path,
    output_path: str | Path,
    public_key,
    key_id: str | None = None
) -> Path:
    """
    Mengenkripsi dokumen menggunakan AES-256-GCM.
    Kunci AES diamankan menggunakan RSA-OAEP.
    """

    input_path = Path(input_path)
    output_path = Path(output_path)

    if not input_path.is_file():
        raise FileNotFoundError(
            f"Dokumen tidak ditemukan: {input_path}"
        )

    if input_path.resolve() == output_path.resolve():
        raise ValueError(
            "File output tidak boleh sama dengan file input."
        )

    # Membaca seluruh isi dokumen sebagai bytes
    plaintext = input_path.read_bytes()

    # Membuat kunci AES acak
    aes_key = generate_aes_key()

    # Mengenkripsi isi dokumen dengan AES
    nonce, ciphertext, tag = encrypt_data(
        plaintext,
        aes_key
    )

    # Mengamankan kunci AES menggunakan RSA Public Key
    encrypted_aes_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    # Menyusun paket dokumen terenkripsi
    encrypted_package = {
        "version": 1,
        "algorithm": "AES-256-GCM",
        
        "key_encryption": "RSA-OAEP-SHA256",
        "key_id": key_id,
        "original_filename": input_path.name,
        "encrypted_aes_key": base64.b64encode(
            encrypted_aes_key
        ).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(
            ciphertext
        ).decode("ascii"),
        "authentication_tag": base64.b64encode(
            tag
        ).decode("ascii")
    }

    # Menyimpan paket dalam format JSON
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    output_path.write_text(
        json.dumps(encrypted_package, indent=4),
        encoding="utf-8"
    )

    return output_path
