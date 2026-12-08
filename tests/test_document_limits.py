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
