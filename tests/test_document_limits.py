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
