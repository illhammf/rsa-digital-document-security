from datetime import datetime, timezone

from src.file_manager import SUPPORTED_FILES


# Batas dokumen asli yang boleh dienkripsi (per file)
MAX_FILE_SIZE_MB = 10
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024

# Paket .rsadoc memakai Base64 (+-33% lebih besar), jadi dokumen 10 MB
# menghasilkan paket +-13.4 MB. Batas paket dibuat 15 MB agar selalu muat.
MAX_PACKAGE_SIZE_MB = 15
MAX_PACKAGE_SIZE_BYTES = MAX_PACKAGE_SIZE_MB * 1024 * 1024

# Satu batch: maksimal 10 file per kategori, jadi 4 kategori = 40 file.
CATEGORIES = tuple(SUPPORTED_FILES)  # Dokumen, Gambar, Audio, Video
MAX_FILES_PER_CATEGORY = 10
MAX_BATCH_FILES = MAX_FILES_PER_CATEGORY * len(CATEGORIES)

# Batas keras unggahan di browser (harus sama dengan server.maxUploadSize di
# .streamlit/config.toml). File di atas batas aplikasi (10 MB dokumen, 15 MB
# paket) tetap diterima sampai batas ini, supaya aplikasi bisa menjelaskan
# kenapa file ditolak dan apa yang bisa dilakukan.
UPLOAD_CEILING_MB = 200

# Nama lama, dipertahankan agar kode lama tetap berjalan
MAX_UPLOAD_SIZE_MB = MAX_FILE_SIZE_MB
MAX_UPLOAD_SIZE_BYTES = MAX_FILE_SIZE_BYTES

_MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun",
    "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
]


def utc_now_iso() -> str:
    """Timestamp UTC dengan panjang tetap (presisi milidetik)."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def format_file_size(size_bytes: int) -> str:
    if size_bytes < 0:
        raise ValueError("Ukuran file tidak boleh negatif.")
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def format_duration(seconds: float | None) -> str:
    """0.000412 -> '0.41 ms', 0.25 -> '250.00 ms', 3.2 -> '3.20 s'."""
    if seconds is None:
        return "-"
    if seconds < 1:
        return f"{seconds * 1000:.2f} ms"
    return f"{seconds:.2f} s"


def format_throughput(size_bytes: int, seconds: float) -> str:
    if seconds <= 0 or size_bytes <= 0:
        return "-"
    return f"{size_bytes / (1024 * 1024) / seconds:.2f} MB/s"


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        timestamp = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.astimezone()
    return timestamp.astimezone()


def format_local_timestamp(
    value: str | None,
    precision: str = "seconds",
) -> str:
    """ISO timestamp -> waktu lokal 'YYYY-MM-DD HH:MM:SS[.mmm]'."""
    if not value:
        return "Tidak tersedia"
    timestamp = _parse_timestamp(value)
    if timestamp is None:
        return str(value)
    text = timestamp.strftime("%Y-%m-%d %H:%M:%S")
    if precision == "milliseconds":
        text += f".{timestamp.microsecond // 1000:03d}"
    return text


def format_friendly_timestamp(value: str | None) -> str:
    """ISO timestamp -> '14 Des 2026, 21:30:05' (waktu lokal)."""
    timestamp = _parse_timestamp(value)
    if timestamp is None:
        return "Tidak tersedia" if not value else str(value)
    return (
        f"{timestamp.day} {_MONTHS[timestamp.month - 1]} {timestamp.year}, "
        f"{timestamp.strftime('%H:%M:%S')}"
    )
