from pathlib import Path


# Kategori dokumen dan ekstensi yang didukung
SUPPORTED_FILES = {
    "Dokumen": {
        ".txt",
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".ppt",
        ".pptx",
        ".csv",
        ".rtf",
    },
    "Gambar": {
        ".png",
        ".jpg",
        ".jpeg",
        ".bmp",
        ".webp",
        ".gif",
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


def get_file_category(file_path: str | Path) -> str:
    """
    Menentukan kategori dokumen berdasarkan ekstensi file.
    """

    extension = Path(file_path).suffix.lower()

    for category, extensions in SUPPORTED_FILES.items():
        if extension in extensions:
            return category

    raise ValueError(
        f"Format file {extension or '(tanpa ekstensi)'} "
        "belum didukung."
    )


def get_file_format(file_path: str | Path) -> str:
    """
    Label format singkat, misalnya 'PDF' atau 'MP4'.
    """

    extension = Path(file_path).suffix.lower().lstrip(".")
    return extension.upper() or "-"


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


def get_supported_extensions() -> list[str]:
    """
    Mengambil seluruh ekstensi file yang didukung.
    """

    extensions = []

    for file_extensions in SUPPORTED_FILES.values():
        extensions.extend(file_extensions)

    return sorted(extensions)


def get_file_information(file_path: str | Path) -> dict:
    """
    Mengambil informasi dasar dokumen.
    """

    file_path = validate_file(file_path)
    size_bytes = file_path.stat().st_size

    return {
        "filename": file_path.name,
        "extension": file_path.suffix.lower(),
        "format": get_file_format(file_path),
        "category": get_file_category(file_path),
        "size_bytes": size_bytes,
        "size_kb": round(size_bytes / 1024, 2),
    }
