
from pathlib import Path


# Kategori dokumen dan ekstensi yang didukung
SUPPORTED_FILES = {
    "Teks": {
        ".txt",
        ".pdf",
        ".docx",
        ".doc",
    },
    "Gambar": {
        ".png",
        ".jpg",
        ".jpeg",
        ".bmp",
        ".webp",
    },
    "Audio": {
        ".mp3",
        ".wav",
        ".ogg",
        ".m4a",
        ".flac",
    },
    "Video": {
        ".mp4",
        ".mov",
        ".avi",
        ".mkv",
        ".webm",
    },
}

# Fungsi untuk mengenali kategori dokumen berdasarkan ekstensi file, memvalidasi file, mengambil ekstensi yang didukung, dan mendapatkan informasi dasar dokumen.
def get_file_category(file_path: str | Path) -> str:
    """
    Menentukan kategori dokumen berdasarkan ekstensi file.
    """

    file_path = Path(file_path)
    extension = file_path.suffix.lower()

    for category, extensions in SUPPORTED_FILES.items():
        if extension in extensions:
            return category

    raise ValueError(
        f"Format file {extension or '(tanpa ekstensi)'} "
        "belum didukung."
    )

# Fungsi untuk memvalidasi file, mengambil ekstensi yang didukung, dan mendapatkan informasi dasar dokumen.
def validate_file(file_path: str | Path) -> Path:
    """
    Memastikan file tersedia dan formatnya didukung.
    """

    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(
            f"File tidak ditemukan: {file_path}"
        )

    if not file_path.is_file():
        raise ValueError("Path harus mengarah ke sebuah file.")

    get_file_category(file_path)

    return file_path

# Fungsi untuk mengambil ekstensi yang didukung dan mendapatkan informasi dasar dokumen.
def get_supported_extensions() -> list[str]:
    """
    Mengambil seluruh ekstensi file yang didukung.
    """

    extensions = []

    for file_extensions in SUPPORTED_FILES.values():
        extensions.extend(file_extensions)

    return sorted(extensions)

# Fungsi untuk mendapatkan informasi dasar dokumen.
def get_file_information(file_path: str | Path) -> dict:
    """
    Mengambil informasi dasar dokumen.
    """

    file_path = validate_file(file_path)

    return {
        "filename": file_path.name,
        "extension": file_path.suffix.lower(),
        "category": get_file_category(file_path),
        "size_bytes": file_path.stat().st_size,
        "size_kb": round(file_path.stat().st_size / 1024, 2),
    }
