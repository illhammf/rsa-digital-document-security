"""Aturan penerimaan file dalam satu batch, lengkap dengan alasan dan arahan.

Dipakai oleh halaman (pratinjau antrian sebelum proses) dan oleh batch_service
(saat proses), sehingga keputusan "diterima/ditolak" selalu sama.

Aturan:
- Enkripsi: format harus didukung, ukuran maks. 10 MB, maks. 10 file per
  kategori (Dokumen, Gambar, Audio, Video).
- Dekripsi: harus file .rsadoc, ukuran maks. 15 MB, maks. 10 paket per
  kategori dokumen aslinya.
File yang ditolak tidak diproses, tetapi tetap tercatat di laporan.
"""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from src.file_manager import SUPPORTED_FILES, get_file_category
from src.services.document_limits import (
    CATEGORIES,
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_BYTES,
    MAX_FILE_SIZE_MB,
    MAX_FILES_PER_CATEGORY,
    MAX_PACKAGE_SIZE_BYTES,
    MAX_PACKAGE_SIZE_MB,
    format_file_size,
)


PACKAGE_EXTENSION = ".rsadoc"
OTHER_CATEGORY = "Lainnya"

# Cara mengecilkan file, per kategori
SHRINK_TIPS = {
    "Dokumen": (
        "Dokumen: kompres PDF (fitur \"Reduce File Size\" atau kompres PDF "
        "online), kompres gambar di dalam Word/PowerPoint (File > Compress "
        "Pictures), atau pecah dokumen menjadi beberapa file."
    ),
    "Gambar": (
        "Gambar: kecilkan resolusi (misalnya sisi terpanjang 1920 piksel) atau "
        "simpan ulang sebagai JPG/WEBP dengan kualitas sekitar 80%."
    ),
    "Audio": (
        "Audio: ubah ke MP3 128-192 kbps (WAV dan FLAC jauh lebih besar), atau "
        "potong rekaman menjadi beberapa bagian."
    ),
    "Video": (
        "Video: turunkan resolusi ke 720p atau kecilkan bitrate (misalnya dengan "
        "HandBrake), atau potong video menjadi beberapa bagian di bawah "
        f"{MAX_FILE_SIZE_MB} MB."
    ),
}


# Arahan singkat untuk kesimpulan (arahan lengkap ada di Rejection.guidance)
SHORT_GUIDANCE = {
    "too_large": "Kecilkan atau pecah file tersebut, lalu unggah ulang.",
    "category_full": "Proses sisanya sebagai batch berikutnya.",
    "unsupported_format": "Ubah ke format yang didukung, lalu unggah ulang.",
    "already_encrypted": "Buka paket tersebut lewat halaman Dekripsi.",
    "not_package": "Unggah file .rsadoc dari folder hasil/ di ZIP enkripsi.",
    "package_too_large": "Pastikan paket berasal dari aplikasi ini.",
}


@dataclass(frozen=True)
class Rejection:
    """Alasan sebuah file ditolak sebelum diproses."""

    code: str
    title: str
    reason: str
    why: str
    guidance: tuple[str, ...]

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "title": self.title,
            "reason": self.reason,
            "why": self.why,
            "guidance": list(self.guidance),
        }


@dataclass(frozen=True)
class Decision:
    category: str
    rejection: Rejection | None = None

    @property
    def accepted(self) -> bool:
        return self.rejection is None


def category_of(filename: str) -> str | None:
    try:
        return get_file_category(filename)
    except ValueError:
        return None


def package_category(info: dict) -> str:
    """Kategori dokumen asli di dalam paket (dipakai untuk kuota dekripsi)."""
    return (
        info.get("file_category")
        or category_of(info.get("original_filename") or "")
        or OTHER_CATEGORY
    )


def _extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def supported_formats_text() -> str:
    return "; ".join(
        f"{category}: "
        + ", ".join(ext.lstrip(".").upper() for ext in sorted(extensions))
        for category, extensions in SUPPORTED_FILES.items()
    )


# =========================================================
# JENIS PENOLAKAN
# =========================================================

def too_large(size: int, category: str | None) -> Rejection:
    tips = [SHRINK_TIPS[category]] if category in SHRINK_TIPS else []
    return Rejection(
        code="too_large",
        title=f"Lebih dari {MAX_FILE_SIZE_MB} MB",
        reason=(
            f"Ukuran {format_file_size(size)}, melebihi batas "
            f"{MAX_FILE_SIZE_MB} MB per file."
        ),
        why=(
            f"Batas aplikasi {MAX_FILE_SIZE_MB} MB per file. Seluruh isi file "
            "dienkripsi di memori, lalu ciphertext disimpan sebagai Base64 "
            "sehingga paket .rsadoc sekitar 33% lebih besar dari file asli. "
            f"Dengan batas ini paket terbesar sekitar 13.4 MB, masih di bawah "
            f"batas {MAX_PACKAGE_SIZE_MB} MB untuk dekripsi."
        ),
        guidance=tuple(
            tips
            + [
                "Setelah dikecilkan, hapus file lama dari daftar (klik tanda "
                "silang di samping nama file), lalu unggah versi barunya.",
                "File lain di daftar tetap bisa diproses tanpa menunggu file ini.",
            ]
        ),
    )


def category_full(category: str, limit: int = MAX_FILES_PER_CATEGORY) -> Rejection:
    return Rejection(
        code="category_full",
        title=f"Kuota {category} penuh",
        reason=f"Kategori {category} sudah berisi {limit} file di batch ini.",
        why=(
            f"Satu batch menampung maksimal {limit} file per kategori "
            f"({', '.join(CATEGORIES)}), jadi paling banyak {MAX_BATCH_FILES} "
            "file sekali proses. Batas ini menjaga waktu proses, pemakaian "
            "memori, dan panjang laporan tetap wajar."
        ),
        guidance=(
            "Proses batch ini dulu, lalu klik Kosongkan daftar dan unggah sisa "
            "file sebagai batch berikutnya.",
            f"Atau hapus file {category} lain dari daftar jika file ini lebih penting.",
        ),
    )


def unsupported_format(filename: str) -> Rejection:
    extension = _extension(filename)
    if extension == PACKAGE_EXTENSION:
        return Rejection(
            code="already_encrypted",
            title="Sudah terenkripsi",
            reason="File .rsadoc adalah paket yang sudah terenkripsi.",
            why="Paket .rsadoc tidak perlu dienkripsi lagi.",
            guidance=("Untuk membuka paket ini, gunakan halaman Dekripsi.",),
        )
    return Rejection(
        code="unsupported_format",
        title="Format tidak didukung",
        reason=f"Format {extension or '(tanpa ekstensi)'} tidak didukung.",
        why=(
            "Aplikasi menerima format dokumen, gambar, audio, dan video yang "
            "umum, supaya setiap file masuk ke salah satu kategori analisis."
        ),
        guidance=(
            f"Format yang didukung: {supported_formats_text()}.",
            "Ubah file ke salah satu format tersebut (misalnya HEIC ke JPG). "
            "Untuk file ZIP/RAR, ekstrak dulu lalu unggah isinya.",
        ),
    )


def not_package(filename: str) -> Rejection:
    extension = _extension(filename)
    return Rejection(
        code="not_package",
        title="Bukan paket .rsadoc",
        reason=f"File {extension or '(tanpa ekstensi)'} bukan paket terenkripsi.",
        why=(
            "Halaman Dekripsi hanya membuka paket .rsadoc yang dibuat oleh "
            "halaman Enkripsi aplikasi ini."
        ),
        guidance=(
            "Jika ingin mengenkripsi file ini, buka halaman Enkripsi.",
            "Jika paket ada di dalam ZIP hasil enkripsi, ekstrak ZIP dulu lalu "
            "unggah file .rsadoc dari folder hasil/.",
        ),
    )


def package_too_large(size: int) -> Rejection:
    return Rejection(
        code="package_too_large",
        title=f"Paket lebih dari {MAX_PACKAGE_SIZE_MB} MB",
        reason=(
            f"Ukuran {format_file_size(size)}, melebihi batas "
            f"{MAX_PACKAGE_SIZE_MB} MB per paket."
        ),
        why=(
            "Paket buatan aplikasi ini paling besar sekitar 13.4 MB (dokumen "
            f"{MAX_FILE_SIZE_MB} MB ditambah Base64 dan metadata). Paket di atas "
            f"{MAX_PACKAGE_SIZE_MB} MB bukan berasal dari aplikasi ini atau isinya "
            "sudah diubah."
        ),
        guidance=(
            "Pastikan file berasal dari folder hasil/ di ZIP hasil enkripsi "
            "aplikasi ini.",
            f"Jika dokumen aslinya lebih dari {MAX_FILE_SIZE_MB} MB, kecilkan dulu "
            "lalu enkripsi ulang.",
        ),
    )


# =========================================================
# PEMERIKSAAN
# =========================================================

def check_document(filename: str, size: int) -> Rejection | None:
    """Format dan ukuran dokumen yang akan dienkripsi (tanpa kuota)."""
    category = category_of(filename)
    if category is None:
        return unsupported_format(filename)
    if size > MAX_FILE_SIZE_BYTES:
        return too_large(size, category)
    return None


def check_package(filename: str, size: int) -> Rejection | None:
    """Jenis dan ukuran paket yang akan didekripsi (tanpa kuota)."""
    if _extension(filename) != PACKAGE_EXTENSION:
        return not_package(filename)
    if size > MAX_PACKAGE_SIZE_BYTES:
        return package_too_large(size)
    return None


class CategoryQuota:
    """Menghitung file yang sudah diterima per kategori."""

    def __init__(self, limit: int = MAX_FILES_PER_CATEGORY):
        self.limit = limit
        self.used = Counter()

    def admit(self, category: str) -> Rejection | None:
        if self.used[category] >= self.limit:
            return category_full(category, self.limit)
        self.used[category] += 1
        return None


def plan_documents(files: list[tuple[str, int]]) -> list[Decision]:
    """Keputusan untuk setiap (nama, ukuran) dokumen, sesuai urutan upload.

    File yang ditolak karena format/ukuran tidak memakai kuota kategori.
    """
    quota = CategoryQuota()
    decisions = []
    for filename, size in files:
        category = category_of(filename)
        rejection = check_document(filename, size) or quota.admit(category)
        decisions.append(Decision(category or OTHER_CATEGORY, rejection))
    return decisions


def plan_packages(files: list[tuple[str, int, str | None]]) -> list[Decision]:
    """Keputusan untuk setiap (nama, ukuran, kategori asli) paket.

    Kategori None = metadata paket tidak terbaca; paket itu akan gagal saat
    diproses dan tidak memakai kuota kategori.
    """
    quota = CategoryQuota()
    decisions = []
    for filename, size, category in files:
        rejection = check_package(filename, size)
        if rejection is None and category is not None:
            rejection = quota.admit(category)
        decisions.append(Decision(category or OTHER_CATEGORY, rejection))
    return decisions


def group_rejections(items: list[tuple[str, dict | Rejection]]) -> list[dict]:
    """Kelompokkan (nama file, penolakan) per jenis untuk ditampilkan.

    Arahan dari beberapa kategori digabung tanpa duplikat.
    """
    groups: dict[str, dict] = {}
    for filename, rejection in items:
        data = rejection.as_dict() if isinstance(rejection, Rejection) else rejection
        key = data["title"]
        group = groups.setdefault(
            key,
            {"title": data["title"], "why": data["why"], "guidance": [], "files": []},
        )
        group["files"].append((filename, data["reason"]))
        for step in data["guidance"]:
            if step not in group["guidance"]:
                group["guidance"].append(step)
    for group in groups.values():
        # Tips per kategori lebih dulu, langkah umum di akhir
        group["guidance"].sort(key=lambda step: 0 if step.split(":")[0] in SHRINK_TIPS else 1)
    return list(groups.values())
