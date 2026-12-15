import pytest

from src.services.document_limits import format_file_size


@pytest.mark.parametrize(
    ("size_bytes", "expected"),
    [
        (512, "512 B"),
        (1536, "1.50 KB"),
        (2 * 1024 * 1024, "2.00 MB"),
    ],
)
def test_format_file_size(size_bytes, expected):
    assert format_file_size(size_bytes) == expected


def test_format_file_size_rejects_negative_size():
    with pytest.raises(ValueError, match="negatif"):
        format_file_size(-1)


@pytest.mark.parametrize(
    ("seconds", "expected"),
    [(0.000412, "0.41 ms"), (0.25, "250.00 ms"), (3.2, "3.20 s"), (None, "-")],
)
def test_format_duration(seconds, expected):
    from src.services.document_limits import format_duration

    assert format_duration(seconds) == expected


def test_batch_limit_is_ten_files_per_category():
    from src.services.document_limits import (
        CATEGORIES,
        MAX_BATCH_FILES,
        MAX_FILES_PER_CATEGORY,
    )

    assert CATEGORIES == ("Dokumen", "Gambar", "Audio", "Video")
    assert MAX_FILES_PER_CATEGORY == 10
    assert MAX_BATCH_FILES == 40


def test_streamlit_upload_ceiling_matches_the_app_constant():
    """File di atas 10 MB harus sampai ke aplikasi agar bisa dijelaskan alasannya."""
    import tomllib
    from pathlib import Path

    from src.services.document_limits import (
        MAX_FILE_SIZE_MB,
        MAX_PACKAGE_SIZE_MB,
        UPLOAD_CEILING_MB,
    )

    config_path = Path(__file__).resolve().parent.parent / ".streamlit" / "config.toml"
    config = tomllib.loads(config_path.read_text(encoding="utf-8"))
    assert config["server"]["maxUploadSize"] == UPLOAD_CEILING_MB
    assert UPLOAD_CEILING_MB > max(MAX_FILE_SIZE_MB, MAX_PACKAGE_SIZE_MB)
