"""Ringkasan statistik dan kesimpulan dari hasil batch.

Semua fungsi di sini murni (tanpa Streamlit) agar mudah diuji dan dipakai
ulang oleh UI maupun laporan PDF/CSV.
"""

from collections import Counter

from src.services.document_limits import (
    format_duration,
    format_file_size,
    format_throughput,
)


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


def successful_records(result: dict) -> list[dict]:
    return [r for r in result.get("records", []) if r.get("status") == "success"]


def failed_records(result: dict) -> list[dict]:
    return [r for r in result.get("records", []) if r.get("status") != "success"]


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

    return {
        "total_files": len(records),
        "succeeded": len(ok),
        "failed": len(records) - len(ok),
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
        title = f"{ok} dari {total} file berhasil di{label}, {total - ok} gagal."
    else:
        tone = "bad"
        title = f"Tidak ada file yang berhasil di{label}."
    detail = (
        f"Total waktu proses {format_duration(summary['processing_seconds'])} "
        f"untuk {format_file_size(summary['original_bytes'])} data dokumen."
    )
    return {"tone": tone, "title": title, "detail": detail}


def _join_names(counter: Counter) -> str:
    return ", ".join(f"{name} ({count})" for name, count in counter.most_common())


def build_conclusion(result: dict, summary: dict | None = None) -> list[dict]:
    """Daftar poin kesimpulan: [{"tone": good|info|warn|bad, "text": ...}]."""

    summary = summary or summarize(result)
    stage_labels = result.get("stage_labels", {})
    operation = result.get("operation")
    points = []

    head = verdict(result, summary)
    points.append({"tone": head["tone"], "text": head["title"]})

    if summary["succeeded"]:
        points.append(
            {
                "tone": "info",
                "text": (
                    f"{summary['total_files']} file dengan format beragam "
                    f"({_join_names(summary['formats'])}) diproses. "
                    f"Data dokumen sebesar "
                    f"{format_file_size(summary['original_bytes'])} selesai dalam "
                    f"{format_duration(summary['processing_seconds'])} "
                    f"(rata-rata {format_duration(summary['average_seconds'])} per "
                    f"file, throughput "
                    f"{format_throughput(summary['original_bytes'], summary['processing_seconds'])})."
                ),
            }
        )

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

    for record in failed_records(result):
        points.append(
            {
                "tone": "bad",
                "text": f"{record['filename']} gagal: {record.get('error') or 'alasan tidak diketahui'}",
            }
        )

    return points
