
import json
import hashlib
import shutil

from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


# =========================================================
# DIRECTORY CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

KEYS_DIR = BASE_DIR / "keys"
KEY_PAIRS_DIR = KEYS_DIR / "key_pairs"

REGISTRY_PATH = KEYS_DIR / "key_registry.json"

LEGACY_PRIVATE_KEY = KEYS_DIR / "private_key.pem"
LEGACY_PUBLIC_KEY = KEYS_DIR / "public_key.pem"


# =========================================================
# REGISTRY MANAGEMENT
# =========================================================

def create_registry():
    """
    Membuat registry RSA Key jika belum tersedia.
    """

    KEYS_DIR.mkdir(parents=True, exist_ok=True)
    KEY_PAIRS_DIR.mkdir(parents=True, exist_ok=True)

    if not REGISTRY_PATH.exists():

        registry = {
            "version": 1,
            "active_key_id": None,
            "keys": []
        }

        save_registry(registry)


def load_registry() -> dict:
    """
    Membaca registry RSA Key.
    """

    create_registry()

    try:

        registry = json.loads(
            REGISTRY_PATH.read_text(encoding="utf-8")
        )

        if not isinstance(registry, dict):
            raise ValueError("Registry tidak valid.")

        if not isinstance(registry.get("keys"), list):
            raise ValueError("Daftar key tidak valid.")

        changed = False
        for item in registry["keys"]:
            if not isinstance(item, dict):
                raise ValueError("Item RSA Key tidak valid.")
            if "is_archived" not in item:
                item["is_archived"] = False
                changed = True
        if "version" not in registry:
            registry["version"] = 1
            changed = True
        if changed:
            save_registry(registry)

        return registry

    except (json.JSONDecodeError, OSError) as error:

        raise ValueError(
            "Registry RSA Key tidak dapat dibaca."
        ) from error


def save_registry(registry: dict):
    """
    Menyimpan registry secara atomik.
    """

    KEYS_DIR.mkdir(parents=True, exist_ok=True)

    temporary_path = REGISTRY_PATH.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            registry,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    temporary_path.replace(REGISTRY_PATH)


# =========================================================
# FINGERPRINT
# =========================================================

def calculate_fingerprint(public_key) -> str:
    """
    Menghitung SHA-256 fingerprint dari Public Key.
    """

    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )

    fingerprint = hashlib.sha256(
        public_bytes
    ).hexdigest().upper()

    return ":".join(
        fingerprint[index:index + 2]
        for index in range(0, len(fingerprint), 2)
    )


def create_key_id(public_key) -> str:
    """
    Membuat ID berdasarkan fingerprint Public Key.
    """

    fingerprint = calculate_fingerprint(public_key)

    fingerprint_compact = fingerprint.replace(":", "")

    return f"rsa_{fingerprint_compact[:16]}"


# =========================================================
# KEY DIRECTORY
# =========================================================

def get_key_directory(key_id: str) -> Path:
    """
    Mengambil lokasi direktori berdasarkan key ID.
    """

    if not key_id.startswith("rsa_"):
        raise ValueError("Format Key ID tidak valid.")

    if Path(key_id).name != key_id:
        raise ValueError("Key ID tidak valid.")

    return KEY_PAIRS_DIR / key_id


def get_key_paths(key_id: str) -> tuple[Path, Path]:
    """
    Mengambil lokasi Public Key dan Private Key.
    """

    key_directory = get_key_directory(key_id)

    public_path = key_directory / "public_key.pem"
    private_path = key_directory / "private_key.pem"

    return public_path, private_path


# =========================================================
# KEY REGISTRATION
# =========================================================

def register_key(
    key_id: str,
    fingerprint: str,
    created_at: str,
    set_as_active: bool = True,
):
    """
    Mendaftarkan pasangan RSA Key ke registry.
    """

    registry = load_registry()

    existing = next(
        (
            item
            for item in registry["keys"]
            if item["key_id"] == key_id
        ),
        None
    )

    if existing:
        return

    registry["keys"].append(
        {
            "key_id": key_id,
            "fingerprint": fingerprint,
            "created_at": created_at,
            "is_archived": False,
        }
    )

    if set_as_active or not registry.get("active_key_id"):
        registry["active_key_id"] = key_id

    save_registry(registry)


# =========================================================
# GENERATE RSA KEY PAIR
# =========================================================

def generate_key_pair(password: str, set_as_active: bool = True) -> dict:
    """
    Membuat pasangan RSA-2048 baru.

    Private Key dilindungi menggunakan password.
    Pasangan key lama tidak dihapus.
    """

    if len(password) < 8:

        raise ValueError(
            "Password minimal harus 8 karakter."
        )

    create_registry()

    # Generate RSA Private Key
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    # Generate RSA Public Key
    public_key = private_key.public_key()

    # Generate fingerprint dan ID
    fingerprint = calculate_fingerprint(public_key)

    key_id = create_key_id(public_key)

    key_directory = get_key_directory(key_id)

    if key_directory.exists():

        raise FileExistsError(
            "RSA Key dengan identitas tersebut sudah tersedia."
        )

    # Serialize Private Key
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(
            password.encode("utf-8")
        ),
    )

    # Serialize Public Key
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    # Simpan pasangan key
    key_directory.mkdir(
        parents=True,
        exist_ok=False
    )

    try:

        private_path = key_directory / "private_key.pem"
        public_path = key_directory / "public_key.pem"

        private_path.write_bytes(private_pem)
        public_path.write_bytes(public_pem)

        created_at = datetime.now(
            timezone.utc
        ).isoformat()

        register_key(
            key_id=key_id,
            fingerprint=fingerprint,
            created_at=created_at,
            set_as_active=set_as_active,
        )

    except Exception:

        shutil.rmtree(
            key_directory,
            ignore_errors=True
        )

        raise

    return {
        "key_id": key_id,
        "fingerprint": fingerprint,
        "created_at": created_at,
        "public_key_path": str(public_path),
        "private_key_path": str(private_path),
    }


# =========================================================
# LOAD PUBLIC KEY
# =========================================================

def load_public_key(key_id: str):
    """
    Membaca Public Key berdasarkan Key ID.
    """

    public_path, _ = get_key_paths(key_id)

    if not public_path.is_file():

        raise FileNotFoundError(
            "Public Key tidak ditemukan."
        )

    public_key = serialization.load_pem_public_key(
        public_path.read_bytes()
    )

    return public_key


# =========================================================
# LOAD PRIVATE KEY
# =========================================================

def load_private_key(
    key_id: str,
    password: str
):
    """
    Membaca Private Key berdasarkan Key ID.
    """

    _, private_path = get_key_paths(key_id)

    if not private_path.is_file():

        raise FileNotFoundError(
            "Private Key tidak ditemukan."
        )

    try:
        private_key = serialization.load_pem_private_key(
            private_path.read_bytes(),
            password=password.encode("utf-8")
        )
    except (ValueError, TypeError) as error:
        raise ValueError(
            f"Password Private Key untuk {key_id} salah."
        ) from error

    return private_key


# =========================================================
# LIST KEY PAIRS
# =========================================================

def list_key_pairs() -> list[dict]:
    """
    Mengambil seluruh pasangan RSA Key.

    Key aktif ditandai menggunakan is_active.
    """

    registry = load_registry()

    active_key_id = registry.get("active_key_id")

    results = []

    for item in registry["keys"]:

        key_id = item["key_id"]

        public_path, private_path = get_key_paths(
            key_id
        )

        results.append(
            {
                "key_id": key_id,
                "fingerprint": item["fingerprint"],
                "created_at": item["created_at"],
                "is_active": key_id == active_key_id,
                "is_archived": bool(item.get("is_archived", False)),
                "available": (
                    public_path.is_file()
                    and private_path.is_file()
                ),
            }
        )

    results.sort(
        key=lambda item: item["created_at"],
        reverse=True
    )

    return results


# =========================================================
# GET ACTIVE KEY
# =========================================================

def get_active_key_id():
    """
    Mengambil ID RSA Key yang sedang aktif.
    """

    registry = load_registry()

    active_key_id = registry.get("active_key_id")

    if not active_key_id:
        return None

    active_key = next(
        (
            item
            for item in registry["keys"]
            if item["key_id"] == active_key_id
        ),
        None
    )

    if not active_key:
        raise ValueError(
            "RSA Key aktif tidak terdaftar."
        )
    if active_key.get("is_archived", False):
        return None

    return active_key_id


# =========================================================
# SET ACTIVE KEY
# =========================================================

def set_active_key(key_id: str):
    """
    Mengubah RSA Key yang digunakan untuk enkripsi baru.
    """

    registry = load_registry()

    available_key = next(
        (
            item
            for item in registry["keys"]
            if item["key_id"] == key_id
        ),
        None
    )

    if not available_key:

        raise ValueError(
            "RSA Key tidak ditemukan dalam registry."
        )
    if available_key.get("is_archived", False):
        raise ValueError(
            "RSA Key yang diarsipkan tidak dapat dijadikan Active Key."
        )

    public_path, private_path = get_key_paths(
        key_id
    )

    if not public_path.is_file() or not private_path.is_file():

        raise FileNotFoundError(
            "Pasangan RSA Key tidak lengkap."
        )

    registry["active_key_id"] = key_id

    save_registry(registry)


def archive_key(key_id: str, replacement_active_key_id: str | None = None):
    """Archive a key while keeping it available for existing documents."""
    registry = load_registry()
    target = next(
        (item for item in registry["keys"] if item.get("key_id") == key_id),
        None,
    )
    if target is None:
        raise ValueError("RSA Key tidak ditemukan dalam registry.")

    if registry.get("active_key_id") == key_id:
        if not replacement_active_key_id or replacement_active_key_id == key_id:
            raise ValueError("Pilih RSA Key aktif pengganti sebelum mengarsipkan.")
        replacement = next(
            (item for item in registry["keys"]
             if item.get("key_id") == replacement_active_key_id),
            None,
        )
        if replacement is None:
            raise ValueError("RSA Key pengganti tidak ditemukan.")
        if replacement.get("is_archived", False):
            raise ValueError("RSA Key pengganti tidak boleh diarsipkan.")
        public_path, private_path = get_key_paths(replacement_active_key_id)
        if not public_path.is_file() or not private_path.is_file():
            raise FileNotFoundError("Pasangan RSA Key pengganti tidak lengkap.")

    target["is_archived"] = True
    if registry.get("active_key_id") == key_id:
        registry["active_key_id"] = replacement_active_key_id
    save_registry(registry)


def unarchive_key(key_id: str):
    """Make an available key eligible for selection and decryption."""
    registry = load_registry()
    target = next(
        (item for item in registry["keys"] if item.get("key_id") == key_id),
        None,
    )
    if target is None:
        raise ValueError("RSA Key tidak ditemukan dalam registry.")

    public_path, private_path = get_key_paths(key_id)
    if not public_path.is_file() or not private_path.is_file():
        raise FileNotFoundError("Pasangan RSA Key tidak lengkap.")

    target["is_archived"] = False
    save_registry(registry)


def delete_key_pair(key_id: str, replacement_active_key_id: str | None = None):
    """Delete one explicitly selected key pair and registry entry.

    Active keys must first be replaced with another available key. This
    operation never touches encrypted/decrypted documents or legacy files.
    """
    registry = load_registry()
    target = next(
        (item for item in registry["keys"] if item.get("key_id") == key_id),
        None,
    )
    if target is None:
        raise ValueError("RSA Key tidak ditemukan dalam registry.")

    active_key_id = registry.get("active_key_id")
    if key_id == active_key_id:
        if not replacement_active_key_id or replacement_active_key_id == key_id:
            raise ValueError("Pilih RSA Key pengganti sebelum menghapus key aktif.")
        replacement = next(
            (item for item in registry["keys"]
             if item.get("key_id") == replacement_active_key_id),
            None,
        )
        if replacement is None:
            raise ValueError("RSA Key pengganti tidak ditemukan.")
        if replacement.get("is_archived", False):
            raise ValueError("RSA Key pengganti tidak boleh diarsipkan.")
        public_path, private_path = get_key_paths(replacement_active_key_id)
        if not public_path.is_file() or not private_path.is_file():
            raise FileNotFoundError("Pasangan RSA Key pengganti tidak lengkap.")

    key_directory = get_key_directory(key_id)
    if key_directory.exists():
        shutil.rmtree(key_directory)

    registry["keys"] = [item for item in registry["keys"] if item.get("key_id") != key_id]
    if key_id == active_key_id:
        registry["active_key_id"] = replacement_active_key_id
    save_registry(registry)


# =========================================================
# LEGACY KEY MIGRATION
# =========================================================

def migrate_legacy_key():
    """
    Memindahkan pasangan RSA Key lama ke sistem multi-key.

    Migrasi hanya dijalankan SEKALI, dan hanya jika registry masih kosong.
    Status migrasi dicatat di registry ("legacy_migration_done") sehingga
    key yang sudah dihapus pengguna tidak muncul kembali setiap kali
    halaman dimuat ulang. File lama tetap dipertahankan sebagai cadangan.
    """

    if (
        not LEGACY_PUBLIC_KEY.is_file()
        or not LEGACY_PRIVATE_KEY.is_file()
    ):

        return None

    registry = load_registry()

    if registry.get("legacy_migration_done"):
        return None

    if registry["keys"]:
        # Registry sudah dipakai: jangan impor ulang key lama.
        registry["legacy_migration_done"] = True
        save_registry(registry)
        return None

    legacy_public_key = serialization.load_pem_public_key(
        LEGACY_PUBLIC_KEY.read_bytes()
    )

    fingerprint = calculate_fingerprint(
        legacy_public_key
    )

    key_id = create_key_id(
        legacy_public_key
    )

    key_directory = get_key_directory(key_id)

    if not key_directory.exists():

        key_directory.mkdir(
            parents=True,
            exist_ok=False
        )

        shutil.copy2(
            LEGACY_PUBLIC_KEY,
            key_directory / "public_key.pem"
        )

        shutil.copy2(
            LEGACY_PRIVATE_KEY,
            key_directory / "private_key.pem"
        )

    created_at = datetime.now(
        timezone.utc
    ).isoformat()

    registry = load_registry()

    existing = next(
        (
            item
            for item in registry["keys"]
            if item["key_id"] == key_id
        ),
        None
    )

    if not existing:

        registry["keys"].append(
            {
                "key_id": key_id,
                "fingerprint": fingerprint,
                "created_at": created_at,
                "is_archived": False,
            }
        )

    if not registry.get("active_key_id"):

        registry["active_key_id"] = key_id

    registry["legacy_migration_done"] = True

    save_registry(registry)

    return key_id
