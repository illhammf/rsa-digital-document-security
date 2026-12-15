"""Tampilan hasil batch: status, rekap per kategori, kesimpulan, file yang
ditolak/gagal, detail per file, grafik, dan ekspor."""

from typing import Callable

import streamlit as st

from src.services.analysis_service import (
    build_conclusion,
    category_order,
    category_recap,
    failed_records,
    failure_guidance,
    rejection_groups,
    status_label,
    successful_records,
    summarize,
    verdict,
)
from src.services.document_limits import (
    CATEGORIES,
    format_duration,
    format_file_size,
    format_friendly_timestamp,
    format_local_timestamp,
    format_throughput,
)
from src.services.report_service import (
    create_report_archive,
    generate_category_csv,
    generate_report_csv,
    generate_report_pdf,
    report_basename,
)
from src.ui.charts import category_stage_chart, size_comparison_chart, stage_breakdown_chart
from src.ui.components import (
    conclusion_card,
    rejection_panel,
    section_heading,
    segmented_bar,
    stat_grid,
    verdict_banner,
)
from src.ui.theme import palette


ALL_CATEGORIES = "Semua kategori"
_STATUS_ICONS = {"Berhasil": "✅", "Ditolak": "⛔", "Gagal": "❌"}


def build_exports(result: dict, outputs: list[tuple[str, bytes]] | None) -> dict:
    """Buat semua file ekspor sekali, lalu simpan di session_state."""
    pdf = generate_report_pdf(result)
    csv_data = generate_report_csv(result)
    return {
        "pdf": pdf,
        "csv": csv_data,
        "zip": create_report_archive(result, outputs, pdf=pdf, csv_data=csv_data),
        "has_files": bool(outputs),
    }


def _ms(seconds) -> float | None:
    return seconds * 1000 if isinstance(seconds, (int, float)) else None


def _size(value) -> str:
    return format_file_size(value) if isinstance(value, int) else "-"


def _time(value) -> str:
    return format_local_timestamp(value, precision="milliseconds") if value else "-"


def _status(record: dict) -> str:
    label = status_label(record)
    return f"{_STATUS_ICONS[label]} {label}"


def _category(record: dict) -> str:
    return record.get("category") or "Lainnya"


def _sorted_by_category(records: list[dict]) -> list[dict]:
    """Urut per kategori (Dokumen, Gambar, Audio, Video, lainnya), lalu nomor upload."""
    order = {name: position for position, name in enumerate(category_order(map(_category, records)))}
    return sorted(records, key=lambda r: (order[_category(r)], r.get("index") or 0))


# =========================================================
# TABEL
# =========================================================

def _recap_rows(result: dict, recap: dict) -> list[dict]:
    is_encrypt = result.get("operation") == "encrypt"
    before, after = ("Ukuran awal", "Ukuran .rsadoc") if is_encrypt else ("Ukuran .rsadoc", "Ukuran hasil")

    def row_of(row: dict) -> dict:
        done = row["succeeded"] > 0
        item = {
            "Kategori": row["category"],
            "File": row["total"],
            "Berhasil": row["succeeded"],
            "Gagal": row["failed"],
            "Ditolak": row["rejected"],
            before: format_file_size(row["input_bytes"]) if done else "-",
            after: format_file_size(row["output_bytes"]) if done else "-",
            "Total waktu": format_duration(row["processing_seconds"]) if done else "-",
            "Rata-rata per file": format_duration(row["average_seconds"]) if done else "-",
            "Throughput": (
                format_throughput(row["original_bytes"], row["processing_seconds"]) if done else "-"
            ),
        }
        if not is_encrypt:
            item["Hash cocok"] = f"{row['integrity_verified']}/{row['succeeded']}"
        return item

    # Agar tabel muat tanpa digeser, rincian format dan tahap terberat tidak
    # ditampilkan di sini: tahap terlihat di grafik di bawah tabel, dan keduanya
    # tercantum di laporan PDF serta CSV rekap kategori.
    return [row_of(row) for row in recap["rows"] + [recap["total"]]]


def _detail_rows(result: dict, records: list[dict]) -> list[dict]:
    is_encrypt = result.get("operation") == "encrypt"
    rows = []
    for record in records:
        rejected = record.get("status") == "rejected"
        input_size = record.get("input_size_bytes")
        output_size = record.get("output_size_bytes")
        change = (
            f"{(output_size - input_size) / input_size * 100:+.1f}%"
            if isinstance(input_size, int) and isinstance(output_size, int) and input_size
            else "-"
        )
        row = {
            "No": record.get("index"),
            "Nama file": record.get("filename"),
            "Kategori": _category(record),
            "Format": record.get("format"),
            ("Ukuran awal" if is_encrypt else "Ukuran .rsadoc"): _size(input_size),
            ("Ukuran .rsadoc" if is_encrypt else "Ukuran hasil"): _size(output_size),
            "Perubahan": change,
            "Waktu upload": _time(record.get("uploaded_at")),
            # File yang ditolak tidak pernah diproses, jadi tidak punya waktu proses.
            "Mulai proses": "-" if rejected else _time(record.get("started_at")),
            "Selesai proses": "-" if rejected else _time(record.get("finished_at")),
            "Durasi (ms)": None if rejected else _ms(record.get("duration_seconds")),
            "Status": _status(record),
            "Keterangan": record.get("error") or "-",
        }
        if not is_encrypt:
            row = {"No": row.pop("No"), "File paket": record.get("source_name"), **row}
        rows.append(row)
    return rows


def _stage_rows(result: dict, records: list[dict]) -> list[dict]:
    stage_labels = result.get("stage_labels", {})
    rows = []
    for record in records:
        stages = record.get("stages") or {}
        row = {"No": record["index"], "Nama file": record["filename"], "Kategori": _category(record)}
        for name, label in stage_labels.items():
            row[f"{label} (ms)"] = _ms(stages.get(name, 0.0))
        row["Total (ms)"] = _ms(record.get("duration_seconds"))
        rows.append(row)
    return rows


def _integrity_rows(records: list[dict]) -> list[dict]:
    rows = []
    for record in records:
        verified = record.get("integrity") == "verified"
        rows.append(
            {
                "No": record["index"],
                "Nama file": record["filename"],
                "Kategori": _category(record),
                "Versi paket": f"v{record.get('package_version', '-')}",
                "Dienkripsi pada": _time(record.get("encrypted_at")),
                "Tag AES-GCM": "✅ Valid",
                "Cocok dengan asli": "✅ Identik" if verified else "— (paket v1)",
                "Durasi enkripsi (ms)": _ms(record.get("encryption_duration_seconds")),
                "Durasi dekripsi (ms)": _ms(record.get("duration_seconds")),
                "SHA-256 hasil dekripsi": record.get("sha256") or "-",
            }
        )
    return rows


# =========================================================
# BAGIAN HALAMAN
# =========================================================

def _download_row(result: dict, exports: dict, key_prefix: str):
    basename = report_basename(result)
    section_heading(None, "Unduh hasil")
    st.caption(
        "ZIP berisi file hasil (dikelompokkan per kategori), laporan PDF, data CSV, "
        "dan rekap per kategori."
        if exports.get("has_files")
        else "ZIP berisi laporan PDF, data CSV, dan rekap per kategori."
    )
    columns = st.columns(3)
    columns[0].download_button(
        "Unduh semua (ZIP)",
        data=exports["zip"],
        file_name=f"rsadoc_{basename}.zip",
        mime="application/zip",
        key=f"{key_prefix}_zip",
        on_click="ignore",
        type="primary",
        icon=":material/folder_zip:",
        width="stretch",
    )
    columns[1].download_button(
        "Unduh laporan (PDF)",
        data=exports["pdf"],
        file_name=f"laporan_{basename}.pdf",
        mime="application/pdf",
        key=f"{key_prefix}_pdf",
        on_click="ignore",
        icon=":material/picture_as_pdf:",
        width="stretch",
    )
    columns[2].download_button(
        "Unduh data (CSV)",
        data=exports["csv"],
        file_name=f"data_{basename}.csv",
        mime="text/csv",
        key=f"{key_prefix}_csv",
        on_click="ignore",
        icon=":material/table_view:",
        width="stretch",
    )


def _recap_section(result: dict, recap: dict, key_prefix: str):
    section_heading(
        None,
        "Rekap per kategori",
        "Ringkasan setiap kategori file. Ukuran, waktu, dan throughput hanya "
        "menghitung file yang berhasil. Grafik di bawah tabel menunjukkan tahap "
        "mana yang paling lama di setiap kategori.",
    )
    st.dataframe(_recap_rows(result, recap), hide_index=True, width="stretch")
    chart = category_stage_chart(result, recap)
    if chart is not None:
        st.altair_chart(chart, theme=None, width="stretch")
    notes = []
    if recap["shared_seconds"]:
        notes.append(
            f"Buka Private Key ({format_duration(recap['shared_seconds'])}) terjadi sekali "
            "per RSA Key untuk seluruh batch, jadi tidak dimasukkan ke waktu per kategori."
        )
    notes.append("Arahkan kursor ke batang grafik untuk melihat waktu setiap tahap.")
    st.caption(" ".join(notes))
    st.download_button(
        "Unduh rekap per kategori (CSV)",
        data=lambda: generate_category_csv(result),
        file_name=f"rekap_kategori_{report_basename(result)}.csv",
        mime="text/csv",
        key=f"{key_prefix}_category_csv",
        on_click="ignore",
        icon=":material/download:",
    )


def _problem_section(result: dict, summary: dict):
    groups = rejection_groups(result)
    if groups:
        section_heading(None, "File yang ditolak")
        rejection_panel(
            groups,
            f"{summary['rejected']} file ditolak dan tidak diproses",
            "File lain di batch ini tetap diproses. Baca alasannya, perbaiki filenya, "
            "lalu unggah ulang sebagai batch baru.",
        )

    failed = failed_records(result)
    if failed:
        section_heading(
            None,
            "File yang gagal diproses",
            "File ini sudah diproses tetapi terjadi kesalahan. Kolom Arahan berisi langkah perbaikannya.",
        )
        st.dataframe(
            [
                {
                    "No": record.get("index"),
                    "File": record.get("source_name") or record.get("filename"),
                    "Kategori": _category(record),
                    "Alasan gagal": record.get("error") or "-",
                    "Arahan": failure_guidance(record.get("error")),
                }
                for record in failed
            ],
            hide_index=True,
            width="stretch",
            column_config={
                "No": st.column_config.NumberColumn(width="small", format="%02d"),
                "Alasan gagal": st.column_config.TextColumn(width="large"),
                "Arahan": st.column_config.TextColumn(width="large"),
            },
        )


def _category_filter(result: dict, key_prefix: str) -> str | None:
    categories = category_order(map(_category, result.get("records", [])))
    if len(categories) < 2:
        return None
    choice = st.segmented_control(
        "Tampilkan kategori",
        options=[ALL_CATEGORIES, *categories],
        default=ALL_CATEGORIES,
        key=f"{key_prefix}_category_filter",
        help="Filter ini berlaku untuk tabel dan grafik di bawahnya.",
    )
    return None if choice in (None, ALL_CATEGORIES) else choice


def _detail_tabs(result: dict, key_prefix: str):
    is_encrypt = result.get("operation") == "encrypt"
    section_heading(None, "Rincian per file")
    selected = _category_filter(result, key_prefix)
    records = _sorted_by_category(
        [r for r in result.get("records", []) if selected is None or _category(r) == selected]
    )
    ok = [r for r in records if r.get("status") == "success"]
    view_summary = summarize({**result, "records": records})

    tab_names = ["Daftar file", "Waktu per tahap", "Ukuran file"]
    if not is_encrypt:
        tab_names.append("Verifikasi integritas")
    tabs = st.tabs(tab_names)

    with tabs[0]:
        st.caption(
            "Waktu upload = saat file diterima aplikasi. Mulai/selesai proses "
            "dicatat per file dengan presisi milidetik (waktu lokal). File yang "
            "ditolak tidak diproses, jadi tidak punya waktu proses."
        )
        rows = _detail_rows(result, records)
        max_duration = max((row["Durasi (ms)"] or 0 for row in rows), default=0) or 1
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            column_config={
                "No": st.column_config.NumberColumn(width="small", format="%02d"),
                "Durasi (ms)": st.column_config.ProgressColumn(
                    format="%.2f ms", min_value=0, max_value=max_duration,
                ),
            },
        )

    with tabs[1]:
        chart = stage_breakdown_chart(result, ok)
        if chart is None:
            st.info("Tidak ada file yang berhasil, jadi tidak ada rincian waktu.")
        else:
            st.altair_chart(chart, theme=None, width="stretch")
            st.markdown("**Porsi waktu per tahap**")
            stage_labels = result.get("stage_labels", {})
            segmented_bar(
                [
                    (label, view_summary["stage_shares"].get(name, 0.0), palette()["stages"][i % 5])
                    for i, (name, label) in enumerate(stage_labels.items())
                ]
            )
            st.write("")
            column_config = {
                f"{label} (ms)": st.column_config.NumberColumn(format="%.3f")
                for label in stage_labels.values()
            }
            column_config["Total (ms)"] = st.column_config.NumberColumn(format="%.3f")
            column_config["No"] = st.column_config.NumberColumn(width="small", format="%02d")
            st.dataframe(
                _stage_rows(result, ok),
                hide_index=True,
                width="stretch",
                column_config=column_config,
            )
            if not is_encrypt:
                st.caption(
                    "Buka Private Key hanya terjadi sekali per RSA Key dalam satu batch "
                    "(file berikutnya memakai key yang sudah terbuka, jadi 0 ms)."
                )

    with tabs[2]:
        chart = size_comparison_chart(result, ok)
        if chart is None:
            st.info("Tidak ada file yang berhasil diproses.")
        else:
            st.altair_chart(chart, theme=None, width="stretch")
            st.caption(
                "Paket .rsadoc lebih besar sekitar 33% karena ciphertext di-encode "
                "Base64 agar bisa disimpan sebagai teks JSON."
            )

    if not is_encrypt:
        with tabs[3]:
            st.caption(
                "Tag AES-GCM membuktikan ciphertext dan metadata tidak diubah. "
                "SHA-256 hasil dekripsi dibandingkan dengan SHA-256 dokumen asli "
                "yang disimpan terenkripsi di dalam paket. Durasi enkripsi diambil "
                "dari activity log (kosong jika paket dibuat di perangkat lain)."
            )
            rows = _integrity_rows(ok)
            if rows:
                st.dataframe(
                    rows,
                    hide_index=True,
                    width="stretch",
                    column_config={
                        "No": st.column_config.NumberColumn(width="small", format="%02d"),
                        "SHA-256 hasil dekripsi": st.column_config.TextColumn(width="large"),
                        "Durasi enkripsi (ms)": st.column_config.NumberColumn(format="%.2f"),
                        "Durasi dekripsi (ms)": st.column_config.NumberColumn(format="%.2f"),
                    },
                )
            else:
                st.info("Belum ada file yang berhasil didekripsi.")


def _scope_hint(records: list[dict]) -> str:
    """Jumlah kategori dan format. File di luar 4 kategori aplikasi (misalnya ZIP
    yang ditolak) disebut terpisah agar tidak terhitung sebagai kategori kelima."""
    inside = [record for record in records if record.get("category") in CATEGORIES]
    hint = (
        f"{len({record['category'] for record in inside})} kategori, "
        f"{len({record.get('format') for record in inside})} format"
    )
    outside = len(records) - len(inside)
    return hint + (f", {outside} di luar kategori" if outside else "")


def render_batch_result(
    result: dict,
    exports: dict[str, bytes | Callable[[], bytes] | bool],
    key_prefix: str,
):
    summary = summarize(result)
    recap = category_recap(result)
    is_encrypt = result.get("operation") == "encrypt"
    head = verdict(result, summary)

    section_heading(
        "✓",
        f"Hasil {result.get('operation_label', '').lower()}",
        f"Batch {result.get('batch_id', '-')}, dimulai "
        f"{format_friendly_timestamp(result.get('started_at'))}",
    )
    verdict_banner(head["tone"], head["title"], head["detail"])

    # Baris pertama: jumlah file per status. Baris kedua: ukuran, waktu, kecepatan.
    stat_grid(
        [
            {"label": "Jumlah file", "value": summary["total_files"], "tone": "accent",
             "hint": _scope_hint(result.get("records", []))},
            {"label": "Berhasil", "value": summary["succeeded"], "tone": "good",
             "hint": f"{summary['success_rate'] * 100:.0f}% dari semua file"},
            {"label": "Gagal", "value": summary["failed"],
             "tone": "bad" if summary["failed"] else "info", "hint": "error saat diproses"},
            {"label": "Ditolak", "value": summary["rejected"],
             "tone": "warn" if summary["rejected"] else "info", "hint": "melanggar batas, tidak diproses"},
        ]
    )
    stat_grid(
        [
            {"label": "Total ukuran awal" if is_encrypt else "Total dipulihkan",
             "value": format_file_size(summary["original_bytes"]), "tone": "violet",
             "hint": (f"jadi {format_file_size(summary['total_output_bytes'])} .rsadoc"
                      if is_encrypt else
                      f"dari {format_file_size(summary['total_input_bytes'])} .rsadoc")},
            {"label": "Total waktu proses", "value": format_duration(summary["processing_seconds"]),
             "tone": "info", "hint": f"rata-rata {format_duration(summary['average_seconds'])}/file"},
            {"label": "Throughput",
             "value": format_throughput(summary["original_bytes"], summary["processing_seconds"]),
             "tone": "accent", "hint": "data dokumen per detik"},
        ]
    )

    _download_row(result, exports, key_prefix)
    _recap_section(result, recap, key_prefix)

    section_heading(None, "Kesimpulan")
    conclusion_card(build_conclusion(result, summary))

    _problem_section(result, summary)
    _detail_tabs(result, key_prefix)
