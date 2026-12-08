
import base64
import json

from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

from src.aes_manager import (
    NONCE_SIZE,
    TAG_SIZE,
    generate_aes_key,
    encrypt_data,
)
from src.services.document_limits import MAX_UPLOAD_SIZE_BYTES


def estimate_encrypted_package_size(
    plaintext_size: int,
    original_filename: str,
    public_key,
    key_id: str | None = None,
) -> int:
    if plaintext_size < 0:
        raise ValueError("Ukuran dokumen tidak boleh negatif.")

    encrypted_key_size = (public_key.key_size + 7) // 8
    package_template = {
        "version": 1,
        "algorithm": "AES-256-GCM",
        "key_encryption": "RSA-OAEP-SHA256",
        "key_id": key_id,
        "original_filename": original_filename,
        "original_size_bytes": plaintext_size,
        "encrypted_aes_key": base64.b64encode(
            b"\0" * encrypted_key_size
        ).decode("ascii"),
        "nonce": base64.b64encode(b"\0" * NONCE_SIZE).decode("ascii"),
        "ciphertext": "",
        "authentication_tag": base64.b64encode(
            b"\0" * TAG_SIZE
        ).decode("ascii"),
    }

    fixed_size = len(
        json.dumps(package_template, indent=4).encode("utf-8")
    )
    encoded_ciphertext_size = 4 * ((plaintext_size + 2) // 3)
    return fixed_size + encoded_ciphertext_size


def get_max_plaintext_size(
    original_filename: str,
    public_key,
    key_id: str | None = None,
    package_limit: int = MAX_UPLOAD_SIZE_BYTES,
) -> int:
    """Find the largest plaintext that fits the JSON/Base64 package limit."""
    low = 0
    high = package_limit
    while low < high:
        middle = (low + high + 1) // 2
        if estimate_encrypted_package_size(
            middle,
            original_filename,
            public_key,
            key_id,
        ) <= package_limit:
            low = middle
        else:
            high = middle - 1
    return low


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

    input_size = input_path.stat().st_size
    if input_size > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError("Ukuran dokumen melebihi batas upload 10 MB.")

    estimated_package_size = estimate_encrypted_package_size(
        input_size,
        input_path.name,
        public_key,
        key_id,
    )
    if estimated_package_size > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(
            "Dokumen terlalu besar untuk menghasilkan paket .rsadoc "
            "maksimal 10 MB. Gunakan file yang lebih kecil."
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

    # Identitas RSA Key yang digunakan
    "key_id": key_id,

    "original_filename": input_path.name,
    "original_size_bytes": len(plaintext),

    "encrypted_aes_key": base64.b64encode(
        encrypted_aes_key
    ).decode("ascii"),

    "nonce": base64.b64encode(
        nonce
    ).decode("ascii"),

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

    serialized_package = json.dumps(encrypted_package, indent=4)
    if len(serialized_package.encode("utf-8")) > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(
            "Ukuran paket .rsadoc melebihi batas upload 10 MB."
        )

    output_path.write_bytes(serialized_package.encode("utf-8"))

    return output_path
