
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa


# Lokasi penyimpanan RSA keys
KEYS_DIR = Path(__file__).resolve().parent.parent / "keys"

PRIVATE_KEY_PATH = KEYS_DIR / "private_key.pem"
PUBLIC_KEY_PATH = KEYS_DIR / "public_key.pem"


def generate_key_pair(password: str):
    """
    Menghasilkan pasangan RSA Private Key dan Public Key.
    Private Key disimpan menggunakan perlindungan password.
    """

    if len(password) < 8:
        raise ValueError("Password minimal harus 8 karakter.")

    KEYS_DIR.mkdir(parents=True, exist_ok=True)

    # Membuat RSA Private Key
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048
    )

    # Mengambil Public Key dari Private Key
    public_key = private_key.public_key()

    # Mengubah Private Key menjadi format PEM
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            password.encode("utf-8")
        )
    )

    # Mengubah Public Key menjadi format PEM
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    # Menyimpan kedua kunci
    PRIVATE_KEY_PATH.write_bytes(private_pem)
    PUBLIC_KEY_PATH.write_bytes(public_pem)

    return PRIVATE_KEY_PATH, PUBLIC_KEY_PATH


def load_private_key(password: str):
    """Membaca Private Key yang dilindungi password."""

    private_pem = PRIVATE_KEY_PATH.read_bytes()

    return serialization.load_pem_private_key(
        private_pem,
        password=password.encode("utf-8")
    )


def load_public_key():
    """Membaca Public Key."""

    public_pem = PUBLIC_KEY_PATH.read_bytes()

    return serialization.load_pem_public_key(public_pem)


def encrypt_text(plaintext: str, public_key):
    """
    Mengenkripsi teks pendek menggunakan RSA-OAEP SHA-256.
    """

    ciphertext = public_key.encrypt(
        plaintext.encode("utf-8"),
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    return ciphertext


def decrypt_text(ciphertext: bytes, private_key):
    """
    Mendekripsi ciphertext menggunakan RSA-OAEP SHA-256.
    """

    plaintext = private_key.decrypt(
        ciphertext,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None
        )
    )

    return plaintext.decode("utf-8")
