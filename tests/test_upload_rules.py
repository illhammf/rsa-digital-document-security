from src.services.document_limits import (
    MAX_FILE_SIZE_BYTES,
    MAX_FILES_PER_CATEGORY,
    MAX_PACKAGE_SIZE_BYTES,
)
from src.services.upload_rules import (
    group_rejections,
    package_category,
    plan_documents,
    plan_packages,
)


def _codes(decisions):
    return [decision.rejection.code if decision.rejection else None for decision in decisions]


def test_quota_is_per_category_and_oversized_files_do_not_use_it():
    files = [("besar.jpg", MAX_FILE_SIZE_BYTES + 1)]
    files += [(f"foto_{i}.jpg", 100) for i in range(MAX_FILES_PER_CATEGORY + 1)]
    files += [("lagu.mp3", 100), ("video.mp4", MAX_FILE_SIZE_BYTES)]  # tepat 10 MB masih boleh

    decisions = plan_documents(files)

    assert _codes(decisions) == ["too_large"] + [None] * 10 + ["category_full", None, None]
    assert [d.category for d in decisions[-2:]] == ["Audio", "Video"]


def test_unknown_formats_and_packages_are_explained():
    decisions = plan_documents([("data.exe", 10), ("laporan.pdf.rsadoc", 10), ("tanpa_ekstensi", 1)])
    assert _codes(decisions) == ["unsupported_format", "already_encrypted", "unsupported_format"]
    assert decisions[0].category == "Lainnya"
    assert "(tanpa ekstensi)" in decisions[2].rejection.reason
    assert any("halaman Dekripsi" in step for step in decisions[1].rejection.guidance)


def test_packages_follow_the_same_quota_by_original_category():
    files = [("catatan.docx", 10, None), ("besar.rsadoc", MAX_PACKAGE_SIZE_BYTES + 1, None)]
    files += [(f"foto_{i}.png.rsadoc", 100, "Gambar") for i in range(11)]
    files += [("rusak.rsadoc", 100, None)]  # metadata tidak terbaca: akan gagal, bukan ditolak

    codes = _codes(plan_packages(files))

    assert codes[:2] == ["not_package", "package_too_large"]
    assert codes[2:12] == [None] * 10
    assert codes[12:] == ["category_full", None]


def test_group_rejections_merges_guidance_without_duplicates():
    decisions = plan_documents(
        [("film.mp4", MAX_FILE_SIZE_BYTES + 1), ("foto.png", MAX_FILE_SIZE_BYTES + 5),
         ("film2.mp4", MAX_FILE_SIZE_BYTES + 9)]
    )
    groups = group_rejections(
        [(name, d.rejection) for name, d in zip(["film.mp4", "foto.png", "film2.mp4"], decisions)]
    )

    assert len(groups) == 1
    group = groups[0]
    assert group["title"] == "Lebih dari 10 MB"
    assert [name for name, _ in group["files"]] == ["film.mp4", "foto.png", "film2.mp4"]
    # Tips per kategori lebih dulu, masing-masing sekali, lalu langkah umum
    assert [step.split(":")[0] for step in group["guidance"][:2]] == ["Video", "Gambar"]
    assert len(group["guidance"]) == len(set(group["guidance"])) == 4


def test_package_category_prefers_header_then_filename():
    assert package_category({"file_category": "Audio", "original_filename": "x.pdf"}) == "Audio"
    assert package_category({"file_category": None, "original_filename": "x.pdf"}) == "Dokumen"
    assert package_category({"original_filename": "x.zip"}) == "Lainnya"
