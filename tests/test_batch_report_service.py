import io
import zipfile

from src.services.batch_report_service import (
    create_batch_archive,
    generate_batch_report_pdf,
)


def test_batch_report_is_a_pdf_with_success_and_failure_rows():
    pdf = generate_batch_report_pdf(
        "batch123",
        "Enkripsi",
        [
            {
                "filename": "dokumen.pdf",
                "status": "success",
                "timestamp": "2026-12-08T03:00:00+00:00",
                "input_size_bytes": 2048,
                "output_size_bytes": 3200,
                "duration_seconds": 0.125,
                "key_id": "rsa_test",
            },
            {
                "filename": "gambar.png",
                "status": "failed",
                "timestamp": "2026-12-08T03:01:00+00:00",
                "input_size_bytes": 4096,
                "output_size_bytes": None,
                "duration_seconds": 0.25,
                "key_id": None,
            },
        ],
    )

    assert pdf.startswith(b"%PDF")
    assert pdf.endswith(b"%%EOF\n")


def test_batch_archive_uses_safe_unique_names():
    archive_data = create_batch_archive(
        [
            ("../dokumen.pdf", b"first"),
            ("..\\dokumen.pdf", b"second"),
        ]
    )

    with zipfile.ZipFile(io.BytesIO(archive_data)) as archive:
        assert archive.namelist() == [
            "01_dokumen.pdf",
            "02_dokumen.pdf",
        ]
        assert archive.read("01_dokumen.pdf") == b"first"
        assert archive.read("02_dokumen.pdf") == b"second"
