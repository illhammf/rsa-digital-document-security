"""Ringkasan statistik, rekap per kategori, dan kesimpulan dari hasil batch.

Semua fungsi di sini murni (tanpa Streamlit) agar mudah diuji dan dipakai
ulang oleh UI maupun laporan PDF/CSV.

Status file: "success" (berhasil), "failed" (gagal saat diproses), dan
"rejected" (ditolak sebelum diproses, misalnya lebih dari 10 MB).
"""

from collections import Counter, defaultdict

from src.services.document_limits import (
    CATEGORIES,
    format_duration,
    format_file_size,
    format_throughput,
)
from src.services.upload_rules import SHORT_GUIDANCE, group_rejections


# Tahap yang terjadi sekali per batch (bukan per file), sehingga tidak
# dimasukkan ke rekap per kategori agar perbandingan antar kategori adil.
SHARED_STAGES = ("key_unlock",)

STAGE_EXPLANATIONS = {
    "read": (
        "Membaca isi file dan menghitung SHA-256 sebanding dengan ukuran file."
    ),
    "aes_keygen": "Pembuatan AES key acak hampir tidak memakan waktu.",
    "aes_encrypt": (
        "AES-256-GCM memproses seluruh isi file, sehingga waktunya naik "
        "seiring ukuran file."
    ),
    "rsa_wrap": (
        "Operasi RSA biayanya tetap (tidak bergantung ukuran file), sehingga "
        "mendominasi pada file kecil."
    ),
    "packaging": (
        "Encoding Base64 dan penyusunan JSON memproses seluruh ciphertext, "
        "sehingga menjadi tahap terberat untuk file besar."
    ),
    "parse": (
        "Membaca JSON dan decode Base64 memproses seluruh paket, sehingga "
        "berat untuk paket besar."
    ),
    "key_unlock": (
        "Membuka Private Key memerlukan derivasi kunci dari password (KDF) "
        "yang sengaja dibuat lambat untuk menahan brute force. Key hanya "
        "dibuka sekali per batch lalu dipakai ulang."
    ),
    "rsa_unwrap": (
        "Dekripsi RSA (private key) jauh lebih berat daripada enkripsi RSA "
        "(public key), tetapi biayanya tetap per file."
    ),
    "aes_decrypt": (
        "AES-256-GCM mendekripsi seluruh isi file sekaligus memverifikasi "
        "authentication tag."
    ),
    "verify": "Menghitung ulang SHA-256 hasil dekripsi untuk dicocokkan.",
}

# Apa yang dikerjakan setiap tahap (untuk tabel penjelasan di laporan)
STAGE_DESCRIPTIONS = {
    "read": "Membaca isi file dan menghitung sidik jari SHA-256 dokumen asli.",
    "aes_keygen": "Membuat kunci AES-256 acak yang hanya dipakai untuk file ini.",
    "aes_encrypt": "Mengenkripsi isi file dengan AES-256-GCM dan membuat tag integritas.",
    "rsa_wrap": "Mengunci kunci AES dengan RSA Public Key (RSA-OAEP-SHA256).",
    "packaging": "Mengubah ciphertext ke Base64 dan menyusun paket .rsadoc (JSON).",
    "parse": "Membaca paket .rsadoc dan mengubah Base64 kembali menjadi data biner.",
    "key_unlock": "Membuka Private Key yang tersimpan terenkripsi memakai password.",
    "rsa_unwrap": "Membuka kunci AES dengan RSA Private Key (RSA-OAEP-SHA256).",
    "aes_decrypt": "Mendekripsi isi file dengan AES-256-GCM sambil memeriksa tag.",
    "verify": "Menghitung SHA-256 hasil dekripsi dan mencocokkannya dengan aslinya.",
}


# Arahan untuk file yang gagal saat diproses, dicocokkan dari pesan error
_FAILURE_GUIDANCE = (
    ("password", "Periksa kembali password Private Key (huruf besar dan kecil berpengaruh), lalu dekripsi ulang."),
    ("tag aes-gcm", "Paket sudah diubah atau rusak. Gunakan salinan asli dari ZIP hasil enkripsi."),
    ("tidak tersedia", "Paket dikunci dengan RSA Key yang tidak ada di aplikasi ini. Buka dari perangkat yang menyimpan key tersebut."),
    ("tidak cocok", "Paket ini dikunci dengan RSA Key lain. Pilih key yang dipakai saat enkripsi."),
    ("belum dipilih", "Pilih RSA Key untuk paket lama (v1) sebelum dekripsi."),
    ("tidak valid", "File bukan paket .rsadoc yang utuh. Ambil ulang dari folder hasil/ di ZIP enkripsi."),
    ("versi paket", "Paket dibuat oleh versi aplikasi yang tidak dikenali. Enkripsi ulang dokumen aslinya."),
)


def failure_guidance(error: str | None) -> str:
    text = (error or "").lower()
    for keyword, advice in _FAILURE_GUIDANCE:
        if keyword in text:
            return advice
    return "Coba proses ulang file ini. Jika tetap gagal, periksa apakah file bisa dibuka normal."


# =========================================================
# PEMILAHAN RECORD
# =========================================================

def successful_records(result: dict) -> list[dict]:
    return [r for r in result.get("records", []) if r.get("status") == "success"]


def rejected_records(result: dict) -> list[dict]:
    return [r for r in result.get("records", []) if r.get("status") == "rejected"]


def failed_records(result: dict) -> list[dict]:
    """Gagal saat diproses (tidak termasuk yang ditolak sebelum diproses)."""
    return [
        r for r in result.get("records", [])
        if r.get("status") not in ("success", "rejected")
    ]


def unsuccessful_records(result: dict) -> list[dict]:
    return [r for r in result.get("records", []) if r.get("status") != "success"]


def status_label(record: dict) -> str:
    status = record.get("status")
    if status == "success":
        return "Berhasil"
    if status == "rejected":
        return "Ditolak"
    return "Gagal"


def category_order(names) -> list[str]:
    """Urutan tetap: Dokumen, Gambar, Audio, Video, lalu kategori lain."""
    names = set(names)
    return [c for c in CATEGORIES if c in names] + sorted(names - set(CATEGORIES))


def _per_file_seconds(record: dict, stage_names) -> float:
    stages = record.get("stages") or {}
    return sum(stages.get(name, 0.0) for name in stage_names)


def _join_limited(names: list[str], limit: int = 5) -> str:
    if len(names) <= limit:
        return ", ".join(names)
    return f"{', '.join(names[:limit])}, dan {len(names) - limit} file lain"


def _mb_per_second(bytes_per_second: float) -> str:
    return f"{bytes_per_second / (1024 * 1024):.2f} MB/s"


# =========================================================
# RINGKASAN
# =========================================================

def summarize(result: dict) -> dict:
    records = result.get("records", [])
    ok = successful_records(result)
    stage_labels = result.get("stage_labels", {})

    total_input = sum(r.get("input_size_bytes") or 0 for r in ok)
    total_output = sum(r.get("output_size_bytes") or 0 for r in ok)
    processing = sum(r.get("duration_seconds") or 0 for r in ok)

    stage_totals = {
        name: sum((r.get("stages") or {}).get(name, 0.0) for r in ok)
        for name in stage_labels
    }
    stage_sum = sum(stage_totals.values())
    stage_shares = {
        name: (value / stage_sum if stage_sum else 0.0)
        for name, value in stage_totals.items()
    }
    dominant_stage = (
        max(stage_totals, key=stage_totals.get) if stage_sum else None
    )

    fastest = min(ok, key=lambda r: r["duration_seconds"]) if ok else None
    slowest = max(ok, key=lambda r: r["duration_seconds"]) if ok else None
    largest = (
        max(records, key=lambda r: r.get("input_size_bytes") or 0)
        if records else None
    )

    if result.get("operation") == "encrypt":
        original_bytes = total_input
    else:
        original_bytes = total_output

    size_change_pct = (
        (total_output - total_input) / total_input * 100 if total_input else None
    )

    integrity = Counter(r.get("integrity") for r in ok if r.get("integrity"))
    compared = [
        r for r in ok
        if isinstance(r.get("encryption_duration_seconds"), (int, float))
        and r["encryption_duration_seconds"] > 0
    ]
    rejected = rejected_records(result)

    return {
        "total_files": len(records),
        "succeeded": len(ok),
        "failed": len(failed_records(result)),
        "rejected": len(rejected),
        "processed": len(records) - len(rejected),
        "success_rate": len(ok) / len(records) if records else 0.0,
        "total_input_bytes": total_input,
        "total_output_bytes": total_output,
        "original_bytes": original_bytes,
        "processing_seconds": processing,
        "wall_seconds": result.get("wall_seconds") or processing,
        "average_seconds": processing / len(ok) if ok else 0.0,
        "throughput_bytes_per_second": (
            original_bytes / processing if processing else 0.0
        ),
        "size_change_pct": size_change_pct,
        "stage_totals": stage_totals,
        "stage_shares": stage_shares,
        "dominant_stage": dominant_stage,
        "fastest": fastest,
        "slowest": slowest,
        "largest": largest,
        "categories": Counter(r.get("category") or "Lainnya" for r in records),
        "success_categories": Counter(r.get("category") or "Lainnya" for r in ok),
        "formats": Counter(r.get("format") or "-" for r in records),
        "integrity_verified": integrity.get("verified", 0),
        "integrity_tag_only": integrity.get("tag_only", 0),
        "compared_records": compared,
        "encryption_seconds_compared": sum(
            r["encryption_duration_seconds"] for r in compared
        ),
        "decryption_seconds_compared": sum(
            r["duration_seconds"] for r in compared
        ),
    }


def _recap_row(label: str, records: list[dict], operation: str, stage_labels: dict) -> dict:
    ok = [r for r in records if r.get("status") == "success"]
    stage_names = [name for name in stage_labels if name not in SHARED_STAGES]
    stage_totals = {
        name: sum((r.get("stages") or {}).get(name, 0.0) for r in ok)
        for name in stage_names
    }
    processing = sum(stage_totals.values())
    input_bytes = sum(r.get("input_size_bytes") or 0 for r in ok)
    output_bytes = sum(r.get("output_size_bytes") or 0 for r in ok)
    original_bytes = input_bytes if operation == "encrypt" else output_bytes
    dominant = max(stage_totals, key=stage_totals.get) if processing else None
    return {
        "category": label,
        "total": len(records),
        "succeeded": len(ok),
        "failed": sum(1 for r in records if r.get("status") not in ("success", "rejected")),
        "rejected": sum(1 for r in records if r.get("status") == "rejected"),
        "formats": Counter(r.get("format") or "-" for r in records),
        "input_bytes": input_bytes,
        "output_bytes": output_bytes,
        "original_bytes": original_bytes,
        "average_bytes": original_bytes / len(ok) if ok else 0.0,
        "processing_seconds": processing,
        "average_seconds": processing / len(ok) if ok else 0.0,
        "throughput_bytes_per_second": original_bytes / processing if processing else 0.0,
        "size_change_pct": (
            (output_bytes - input_bytes) / input_bytes * 100 if input_bytes else None
        ),
        "stage_totals": stage_totals,
        "dominant_stage": dominant,
        "dominant_share": stage_totals[dominant] / processing if dominant else 0.0,
        "fastest": min(ok, key=lambda r: _per_file_seconds(r, stage_names)) if ok else None,
        "slowest": max(ok, key=lambda r: _per_file_seconds(r, stage_names)) if ok else None,
        "integrity_verified": sum(1 for r in ok if r.get("integrity") == "verified"),
    }


def category_recap(result: dict) -> dict:
    """Rekap per kategori + baris total.

    Waktu proses per kategori tidak memasukkan tahap yang terjadi sekali per
    batch (buka Private Key); totalnya disediakan terpisah di shared_seconds.
    """
    records = result.get("records", [])
    operation = result.get("operation")
    stage_labels = result.get("stage_labels", {})
    groups = defaultdict(list)
    for record in records:
        groups[record.get("category") or "Lainnya"].append(record)

    shared = {
        name: sum(
            (r.get("stages") or {}).get(name, 0.0) for r in successful_records(result)
        )
        for name in stage_labels if name in SHARED_STAGES
    }
    return {
        "rows": [
            _recap_row(name, groups[name], operation, stage_labels)
            for name in category_order(groups)
        ],
        "total": _recap_row("Total", records, operation, stage_labels),
        "shared_stage_totals": shared,
        "shared_seconds": sum(shared.values()),
    }


def format_recap(result: dict) -> list[dict]:
    """Rekap per format file (misalnya JPG, PDF), urut per kategori."""
    stage_names = [
        name for name in result.get("stage_labels", {}) if name not in SHARED_STAGES
    ]
    operation = result.get("operation")
    groups = defaultdict(list)
    for record in result.get("records", []):
        groups[(record.get("category") or "Lainnya", record.get("format") or "-")].append(record)

    rows = []
    for category in category_order({category for category, _ in groups}):
        for file_format in sorted(fmt for cat, fmt in groups if cat == category):
            records = groups[(category, file_format)]
            ok = [r for r in records if r.get("status") == "success"]
            size_field = "input_size_bytes" if operation == "encrypt" else "output_size_bytes"
            seconds = sum(_per_file_seconds(r, stage_names) for r in ok)
            rows.append(
                {
                    "format": file_format,
                    "category": category,
                    "total": len(records),
                    "succeeded": len(ok),
                    "original_bytes": sum(r.get(size_field) or 0 for r in ok),
                    "processing_seconds": seconds,
                    "average_seconds": seconds / len(ok) if ok else 0.0,
                }
            )
    return rows


# =========================================================
# KESIMPULAN
# =========================================================

def verdict(result: dict, summary: dict | None = None) -> dict:
    summary = summary or summarize(result)
    label = result.get("operation_label", "Proses").lower()
    total = summary["total_files"]
    ok = summary["succeeded"]
    if total and ok == total:
        tone = "good"
        title = f"Semua {total} file berhasil di{label}."
    elif ok:
        tone = "warn"
        parts = []
        if summary["failed"]:
            parts.append(f"{summary['failed']} gagal")
        if summary["rejected"]:
            parts.append(f"{summary['rejected']} ditolak")
        title = f"{ok} dari {total} file berhasil di{label}, {' dan '.join(parts)}."
    else:
        tone = "bad"
        title = f"Tidak ada file yang berhasil di{label}."
    categories = len(summary["success_categories"])
    detail = (
        f"Total waktu proses {format_duration(summary['processing_seconds'])} "
        f"untuk {format_file_size(summary['original_bytes'])} data dokumen"
        + (f" dari {categories} kategori." if categories > 1 else ".")
    )
    return {"tone": tone, "title": title, "detail": detail}


def category_points(result: dict, recap: dict | None = None) -> list[dict]:
    """Poin kesimpulan yang membandingkan kategori."""
    recap = recap or category_recap(result)
    rows = [row for row in recap["rows"] if row["succeeded"]]
    if not rows:
        return []

    points = [
        {
            "tone": "info",
            "text": "Rekap per kategori: " + "; ".join(
                f"{row['category']} {row['succeeded']} file "
                f"({format_file_size(row['original_bytes'])}, "
                f"{format_duration(row['processing_seconds'])})"
                for row in rows
            ) + ".",
        }
    ]
    if len(rows) < 2:
        return points

    slow = max(rows, key=lambda row: row["average_seconds"])
    fast = min(rows, key=lambda row: row["average_seconds"])
    text = (
        f"Rata-rata waktu per file paling lama ada di kategori {slow['category']} "
        f"({format_duration(slow['average_seconds'])} per file, rata-rata ukuran "
        f"{format_file_size(int(slow['average_bytes']))}) dan paling cepat di "
        f"{fast['category']} ({format_duration(fast['average_seconds'])} per file, "
        f"rata-rata ukuran {format_file_size(int(fast['average_bytes']))})."
    )
    speeds = [row for row in rows if row["throughput_bytes_per_second"] > 0]
    if len(speeds) >= 2:
        low = min(speeds, key=lambda row: row["throughput_bytes_per_second"])
        high = max(speeds, key=lambda row: row["throughput_bytes_per_second"])
        low_speed = low["throughput_bytes_per_second"]
        high_speed = high["throughput_bytes_per_second"]
        if high_speed / low_speed < 1.5:
            text += (
                f" Throughput tiap kategori mirip ({_mb_per_second(low_speed)} sampai "
                f"{_mb_per_second(high_speed)}), jadi lama proses ditentukan oleh "
                "ukuran file, bukan jenis atau format file."
            )
        elif low["average_bytes"] < high["average_bytes"]:
            text += (
                f" Throughput {low['category']} paling rendah ({_mb_per_second(low_speed)}) "
                "karena rata-rata filenya lebih kecil. Setiap file punya biaya tetap, "
                "misalnya operasi RSA dan penyusunan paket, yang tidak ikut mengecil "
                "walaupun filenya kecil, sehingga data yang diproses per detik lebih sedikit."
            )
        else:
            text += (
                f" Throughput antar kategori berbeda ({_mb_per_second(low_speed)} "
                f"sampai {_mb_per_second(high_speed)}). Algoritma memperlakukan semua "
                "jenis file sama (semuanya hanya deretan byte), jadi selisih ini "
                "kemungkinan berasal dari kondisi komputer saat proses, misalnya cache "
                "disk atau program lain yang berjalan. Ulangi pengujian untuk memastikan polanya."
            )
    points.append({"tone": "info", "text": text})
    return points


def build_conclusion(result: dict, summary: dict | None = None) -> list[dict]:
    """Daftar poin kesimpulan: [{"tone": good|info|warn|bad, "text": ...}]."""

    summary = summary or summarize(result)
    stage_labels = result.get("stage_labels", {})
    operation = result.get("operation")
    points = []

    head = verdict(result, summary)
    points.append({"tone": head["tone"], "text": head["title"]})

    if summary["succeeded"]:
        categories = summary["success_categories"]
        points.append(
            {
                "tone": "info",
                "text": (
                    f"{summary['succeeded']} file dari {len(categories)} kategori "
                    f"({', '.join(f'{name} {categories[name]}' for name in category_order(categories))}) "
                    f"dengan {len({r.get('format') for r in successful_records(result)})} "
                    f"format berbeda berhasil diproses. Data dokumen sebesar "
                    f"{format_file_size(summary['original_bytes'])} selesai dalam "
                    f"{format_duration(summary['processing_seconds'])} "
                    f"(rata-rata {format_duration(summary['average_seconds'])} per "
                    f"file, throughput "
                    f"{format_throughput(summary['original_bytes'], summary['processing_seconds'])})."
                ),
            }
        )
        points.extend(category_points(result))

    if operation == "decrypt" and summary["succeeded"]:
        verified = summary["integrity_verified"]
        tag_only = summary["integrity_tag_only"]
        if verified:
            points.append(
                {
                    "tone": "good",
                    "text": (
                        f"Integritas terbukti: {verified} file lolos verifikasi "
                        "tag AES-GCM dan hash SHA-256 hasil dekripsi identik "
                        "dengan hash dokumen asli. Isi dokumen tidak berubah "
                        "sedikit pun."
                    ),
                }
            )
        if tag_only:
            points.append(
                {
                    "tone": "info",
                    "text": (
                        f"{tag_only} paket versi lama (v1) hanya diverifikasi "
                        "dengan tag AES-GCM karena belum menyimpan hash SHA-256."
                    ),
                }
            )

    dominant = summary["dominant_stage"]
    if dominant:
        share = summary["stage_shares"][dominant] * 100
        explanation = STAGE_EXPLANATIONS.get(dominant, "")
        points.append(
            {
                "tone": "info",
                "text": (
                    f"Tahap paling berat: {stage_labels.get(dominant, dominant)} "
                    f"({share:.1f}% dari total waktu proses). {explanation}"
                ).strip(),
            }
        )

    fastest, slowest = summary["fastest"], summary["slowest"]
    if fastest and slowest and fastest is not slowest:
        size_field = (
            "input_size_bytes" if operation == "encrypt" else "output_size_bytes"
        )
        points.append(
            {
                "tone": "info",
                "text": (
                    f"File tercepat: {fastest['filename']} "
                    f"({format_file_size(fastest[size_field] or 0)}, "
                    f"{format_duration(fastest['duration_seconds'])}). "
                    f"File terlama: {slowest['filename']} "
                    f"({format_file_size(slowest[size_field] or 0)}, "
                    f"{format_duration(slowest['duration_seconds'])})."
                ),
            }
        )

    change = summary["size_change_pct"]
    if change is not None and summary["succeeded"]:
        if operation == "encrypt":
            text = (
                f"Paket .rsadoc rata-rata {change:.1f}% lebih besar dari file "
                "asli karena ciphertext di-encode Base64 (+33%) dan ditambah "
                "metadata serta AES key terenkripsi."
            )
        else:
            text = (
                f"Ukuran kembali ke ukuran asli: hasil dekripsi {abs(change):.1f}% "
                "lebih kecil dari paket .rsadoc karena Base64 dan metadata dilepas."
            )
        points.append({"tone": "info", "text": text})

    if operation == "decrypt" and summary["compared_records"]:
        encryption_seconds = summary["encryption_seconds_compared"]
        decryption_seconds = summary["decryption_seconds_compared"]
        count = len(summary["compared_records"])
        if encryption_seconds and decryption_seconds:
            ratio = decryption_seconds / encryption_seconds
            comparison = (
                f"{ratio:.2f}x lebih lama" if ratio >= 1 else f"{1 / ratio:.2f}x lebih cepat"
            )
            points.append(
                {
                    "tone": "info",
                    "text": (
                        f"Dibanding saat dienkripsi ({count} file tercatat di "
                        f"activity log): enkripsi "
                        f"{format_duration(encryption_seconds)}, dekripsi "
                        f"{format_duration(decryption_seconds)}. Dekripsi "
                        f"{comparison}, termasuk waktu membuka Private Key."
                    ),
                }
            )

    for group in rejection_groups(result):
        codes = group["codes"]
        advice = " ".join(dict.fromkeys(SHORT_GUIDANCE.get(code, "") for code in codes)).strip()
        names = [name for name, _ in group["files"]]
        points.append(
            {
                # Ditolak = dicegah sebelum diproses, bukan kesalahan proses.
                "tone": "warn",
                "text": (
                    f"{len(names)} file ditolak ({group['title']}): "
                    f"{_join_limited(names)}. {advice}"
                ).strip(),
            }
        )

    by_error = defaultdict(list)
    for record in failed_records(result):
        by_error[record.get("error") or "alasan tidak diketahui"].append(record["filename"])
    for error, names in by_error.items():
        points.append({"tone": "bad", "text": f"{_join_limited(names)} gagal: {error}"})

    return points


def rejection_groups(result: dict) -> list[dict]:
    """File yang ditolak, dikelompokkan per alasan (judul, penjelasan, arahan)."""
    items = [
        (record.get("filename") or record.get("source_name") or "-", record["rejection"])
        for record in rejected_records(result)
        if isinstance(record.get("rejection"), dict)
    ]
    groups = group_rejections(items)
    by_title = defaultdict(set)
    for _, rejection in items:
        by_title[rejection["title"]].add(rejection["code"])
    for group in groups:
        group["codes"] = sorted(by_title[group["title"]])
    return groups
