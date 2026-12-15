import csv
import io
import zipfile

import pytest

from src.services.analysis_service import (
    build_conclusion,
    category_recap,
    summarize,
    verdict,
)
from src.services.report_service import (
    create_report_archive,
    generate_category_csv,
    generate_report_csv,
    generate_report_pdf,
)
from src.services.upload_rules import category_full, too_large, unsupported_format
from src.ui.results import _scope_hint


def _record(index, filename, status="success", size=1000, duration=0.01, **extra):
    record = {
        "index": index,
        "filename": filename,
        "source_name": filename,
        "format": filename.rsplit(".", 1)[-1].upper(),
        "category": "Dokumen",
        "status": status,
        "error": None if status == "success" else "Ukuran file melebihi batas 10 MB.",
        "uploaded_at": "2026-12-14T03:00:00.000+00:00",
        "started_at": "2026-12-14T03:00:01.000+00:00",
        "finished_at": "2026-12-14T03:00:01.050+00:00",
        "input_size_bytes": size,
        "output_size_bytes": int(size * 1.34) if status == "success" else None,
        "stages": (
            {"read": duration * 0.1, "aes_keygen": 0.0, "aes_encrypt": duration * 0.2,
             "rsa_wrap": duration * 0.6, "packaging": duration * 0.1}
            if status == "success" else {}
        ),
        "duration_seconds": duration,
        "key_id": "rsa_test",
        "sha256": "ab" * 32 if status == "success" else None,
    }
    record.update(extra)
    return record


@pytest.fixture
def encrypt_result():
    return {
        "batch_id": "batch123",
        "operation": "encrypt",
        "operation_label": "Enkripsi",
        "started_at": "2026-12-14T03:00:00.500+00:00",
        "finished_at": "2026-12-14T03:00:02.000+00:00",
        "wall_seconds": 1.5,
        "stage_labels": {
            "read": "Baca file & hash SHA-256",
            "aes_keygen": "Generate AES-256 key",
            "aes_encrypt": "Enkripsi AES-256-GCM",
            "rsa_wrap": "Enkripsi AES key (RSA-OAEP)",
            "packaging": "Packaging Base64 + JSON",
        },
        "records": [
            _record(1, "laporan.pdf", size=2048, duration=0.02),
            _record(2, "foto.png", size=4096, duration=0.04),
            _record(3, "besar.mp4", status="failed", size=11_000_000, duration=0.0001),
        ],
    }


def test_summary_counts_and_dominant_stage(encrypt_result):
    summary = summarize(encrypt_result)
    assert summary["total_files"] == 3
    assert summary["succeeded"] == 2
    assert summary["failed"] == 1
    assert summary["processing_seconds"] == pytest.approx(0.06)
    assert summary["dominant_stage"] == "rsa_wrap"
    assert summary["fastest"]["filename"] == "laporan.pdf"
    assert summary["slowest"]["filename"] == "foto.png"
    assert summary["stage_shares"]["rsa_wrap"] == pytest.approx(0.6)


def test_verdict_and_conclusion_mention_failures(encrypt_result):
    assert verdict(encrypt_result)["tone"] == "warn"
    points = build_conclusion(encrypt_result)
    texts = " ".join(point["text"] for point in points)
    assert "2 dari 3 file berhasil" in texts
    assert "Tahap paling berat: Enkripsi AES key (RSA-OAEP)" in texts
    assert "besar.mp4 gagal" in texts


def test_decryption_conclusion_reports_integrity(encrypt_result):
    result = dict(encrypt_result, operation="decrypt", operation_label="Dekripsi")
    result["records"] = [
        _record(1, "laporan.pdf", integrity="verified", encryption_duration_seconds=0.01),
        _record(2, "lama.txt", integrity="tag_only"),
    ]
    texts = " ".join(point["text"] for point in build_conclusion(result))
    assert "Integritas terbukti: 1 file" in texts
    assert "1 paket versi lama" in texts
    assert "Dibanding saat dienkripsi" in texts


def test_pdf_report_is_generated(encrypt_result):
    pdf = generate_report_pdf(encrypt_result)
    assert pdf.startswith(b"%PDF")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_csv_contains_one_row_per_file_with_stage_columns(encrypt_result):
    data = generate_report_csv(encrypt_result)
    assert data.startswith(b"\xef\xbb\xbf")  # BOM agar Excel membaca UTF-8
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    assert [row["nama_file"] for row in rows] == ["laporan.pdf", "foto.png", "besar.mp4"]
    assert rows[0]["status"] == "Berhasil"
    assert rows[2]["alasan_gagal"].startswith("Ukuran file")
    assert float(rows[0]["rsa_wrap_ms"]) == pytest.approx(12.0)
    assert rows[0]["waktu_upload"]


def test_archive_contains_reports_and_safe_file_names(encrypt_result):
    archive_data = create_report_archive(
        encrypt_result,
        [("../laporan.pdf.rsadoc", b"first"), ("..\\foto.png.rsadoc", b"second")],
    )
    with zipfile.ZipFile(io.BytesIO(archive_data)) as archive:
        names = archive.namelist()
        assert "laporan_enkripsi_batch123.pdf" in names
        assert "data_enkripsi_batch123.csv" in names
        assert "ringkasan.txt" in names
        assert "rekap_kategori_enkripsi_batch123.csv" in names
        # File hasil dikelompokkan per kategori, nomor sama dengan kolom No di laporan
        assert archive.read("hasil/Dokumen/01_laporan.pdf.rsadoc") == b"first"
        assert archive.read("hasil/Dokumen/02_foto.png.rsadoc") == b"second"
        assert all(".." not in name for name in names)


def _rejected(index, filename, category, rejection):
    record = _record(index, filename, status="failed", category=category, duration=0.0)
    record.update(status="rejected", error=rejection.reason, rejection=rejection.as_dict())
    return record


@pytest.fixture
def mixed_result(encrypt_result):
    """Batch campuran: 4 kategori, termasuk file yang ditolak dan gagal."""
    records = [
        _record(1, "laporan.pdf", size=2048, duration=0.02),
        _record(2, "foto.png", category="Gambar", size=4096, duration=0.04),
        _record(3, "lagu.mp3", category="Audio", size=8192, duration=0.05),
        _record(4, "klip.mp4", category="Video", size=9000, duration=0.06),
        _rejected(5, "film.mp4", "Video", too_large(23 * 1024 * 1024, "Video")),
        _rejected(6, "foto_11.png", "Gambar", category_full("Gambar")),
        _record(7, "rusak.pdf", status="failed", size=10, duration=0.001,
                error="Paket tidak valid."),
    ]
    return dict(encrypt_result, records=records)


def test_category_recap_groups_records_in_fixed_order(mixed_result):
    recap = category_recap(mixed_result)
    rows = {row["category"]: row for row in recap["rows"]}

    assert [row["category"] for row in recap["rows"]] == ["Dokumen", "Gambar", "Audio", "Video"]
    assert (rows["Dokumen"]["total"], rows["Dokumen"]["succeeded"], rows["Dokumen"]["failed"]) == (2, 1, 1)
    assert (rows["Video"]["succeeded"], rows["Video"]["rejected"]) == (1, 1)
    assert rows["Gambar"]["rejected"] == 1
    assert rows["Audio"]["processing_seconds"] == pytest.approx(0.05)
    total = recap["total"]
    assert (total["total"], total["succeeded"], total["failed"], total["rejected"]) == (7, 4, 1, 2)
    assert total["processing_seconds"] == pytest.approx(0.17)


def test_verdict_and_conclusion_explain_rejections(mixed_result):
    head = verdict(mixed_result)
    assert head["title"] == "4 dari 7 file berhasil dienkripsi, 1 gagal dan 2 ditolak."
    assert "dari 4 kategori" in head["detail"]

    points = build_conclusion(mixed_result)
    texts = " ".join(point["text"] for point in points)
    assert "Rekap per kategori: Dokumen 1 file" in texts
    assert "1 file ditolak (Lebih dari 10 MB): film.mp4. Kecilkan atau pecah file" in texts
    assert "1 file ditolak (Kuota Gambar penuh): foto_11.png" in texts
    assert "rusak.pdf gagal: Paket tidak valid." in texts
    # Ditolak bukan kesalahan proses: nadanya peringatan, bukan gagal
    assert {p["tone"] for p in points if "ditolak (" in p["text"]} == {"warn"}


def test_scope_hint_does_not_count_unsupported_files_as_a_category(mixed_result):
    assert _scope_hint(mixed_result["records"]) == "4 kategori, 4 format"

    archive = _rejected(8, "arsip.zip", "Lainnya", unsupported_format("arsip.zip"))
    records = mixed_result["records"] + [archive]
    assert _scope_hint(records) == "4 kategori, 4 format, 1 di luar kategori"


def test_csv_marks_rejected_files_with_guidance(mixed_result):
    rows = list(csv.DictReader(io.StringIO(generate_report_csv(mixed_result).decode("utf-8-sig"))))
    film = next(row for row in rows if row["nama_file"] == "film.mp4")
    assert film["status"] == "Ditolak"
    assert "23.00 MB" in film["alasan_gagal"]
    assert film["arahan"].startswith("Video:")
    assert film["total_ms"] == "" and film["mulai_proses"] == ""


def test_category_csv_has_one_row_per_category_and_total(mixed_result):
    rows = list(csv.reader(io.StringIO(generate_category_csv(mixed_result).decode("utf-8-sig"))))
    assert [row[0] for row in rows[1:]] == ["Dokumen", "Gambar", "Audio", "Video", "Total"]


def test_pdf_report_handles_forty_files_and_rejections(mixed_result):
    categories = ["Dokumen", "Gambar", "Audio", "Video"]
    extensions = {"Dokumen": "pdf", "Gambar": "jpg", "Audio": "mp3", "Video": "mp4"}
    records = [
        _record(i + 1, f"file_{i:02d}.{extensions[categories[i % 4]]}",
                category=categories[i % 4], size=1000 + i, duration=0.01 + i / 1000)
        for i in range(40)
    ]
    records += mixed_result["records"][4:]
    pdf = generate_report_pdf(dict(mixed_result, records=records))
    assert pdf.startswith(b"%PDF")
    assert pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page\r") + pdf.count(b"/Type /Page ") >= 3
