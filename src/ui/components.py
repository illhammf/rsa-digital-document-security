"""Komponen HTML kecil yang dipakai di semua halaman.

Semua teks dari pengguna/data di-escape sebelum dimasukkan ke HTML.
Warna diambil dari variabel CSS tema aktif (lihat styles.py).
"""

from html import escape

import streamlit as st


_TONE_ICONS = {"good": "&#10003;", "warn": "!", "bad": "&#10005;", "info": "i"}
_TONE_LABELS = {"good": "Berhasil", "warn": "Perhatian", "bad": "Gagal", "info": "Analisis"}
_TONE_VARS = {
    "good": ("--good", "--good-soft"),
    "warn": ("--warn", "--warn-soft"),
    "bad": ("--bad", "--bad-soft"),
    "info": ("--accent-text", "--accent-soft"),
}
# Teks di dalam segmen kuning harus gelap agar terbaca
_DARK_TEXT_SEGMENTS = {"#f2a600"}


def _html(markup: str):
    st.markdown(markup, unsafe_allow_html=True)


def render_page_header(title: str, description: str):
    _html(
        '<div class="page-head">'
        f'<div class="page-title">{escape(title)}</div>'
        f'<p class="page-desc">{escape(description)}</p>'
        "</div>"
    )


def section_heading(number: str | None, title: str, subtitle: str | None = None):
    """number diisi hanya untuk langkah yang memang berurutan."""
    number_html = f'<span class="section-num">{escape(number)}</span>' if number else ""
    _html(
        f'<div class="section-head">{number_html}'
        f'<span class="section-title">{escape(title)}</span></div>'
        + (f'<div class="section-sub">{escape(subtitle)}</div>' if subtitle else "")
    )


def stat_grid(items: list[dict]):
    """items: [{"label", "value", "hint"?, "tone"?}]"""
    cards = []
    for item in items:
        tone = item.get("tone", "accent")
        hint = item.get("hint")
        cards.append(
            f'<div class="stat-card tone-{escape(tone)}">'
            f'<div class="stat-label">{escape(str(item["label"]))}</div>'
            f'<div class="stat-value">{escape(str(item["value"]))}</div>'
            + (f'<div class="stat-hint">{escape(str(hint))}</div>' if hint else "")
            + "</div>"
        )
    _html('<div class="stat-grid">' + "".join(cards) + "</div>")


def pipeline(steps: list[tuple[str, str]]):
    """Alur proses berurutan: [(judul, keterangan), ...]"""
    blocks = "".join(
        '<div class="pipe-step">'
        f'<div class="pipe-index">{index}</div>'
        f'<div class="pipe-title">{escape(title)}</div>'
        f'<div class="pipe-sub">{escape(subtitle)}</div>'
        "</div>"
        for index, (title, subtitle) in enumerate(steps, start=1)
    )
    _html(f'<div class="pipeline" style="--steps:{len(steps)}">{blocks}</div>')


def verdict_banner(tone: str, title: str, detail: str):
    color, soft = _TONE_VARS.get(tone, _TONE_VARS["info"])
    _html(
        f'<div class="verdict" style="--tone:var({color});--tone-soft:var({soft})">'
        f'<div class="verdict-icon">{_TONE_ICONS.get(tone, "i")}</div>'
        f'<div><div class="verdict-title">{escape(title)}</div>'
        f'<div class="verdict-detail">{escape(detail)}</div></div>'
        "</div>"
    )


def conclusion_card(points: list[dict]):
    items = "".join(
        '<div class="conclusion-item">'
        f'<span class="c-badge c-{escape(point["tone"])}">'
        f'{_TONE_LABELS.get(point["tone"], "Info")}</span>'
        f'<span>{escape(point["text"])}</span>'
        "</div>"
        for point in points
    )
    _html(f'<div class="conclusion">{items}</div>')


def segmented_bar(parts: list[tuple[str, float, str]]):
    """Satu kesatuan dibagi beberapa bagian: [(nama, porsi 0..1, warna)]."""
    visible = [(name, share, color) for name, share, color in parts if share > 0]
    if not visible:
        return
    segments = "".join(
        f'<div class="seg" style="flex:{share:.6f} 1 0;background:{color};'
        f'color:{"#111111" if color in _DARK_TEXT_SEGMENTS else "#FFFFFF"}" '
        f'title="{escape(name)}: {share * 100:.1f}%">'
        + (f"{share * 100:.0f}%" if share >= 0.12 else "")
        + "</div>"
        for name, share, color in visible
    )
    legend = "".join(
        f'<span><span class="sw" style="background:{color}"></span>'
        f"{escape(name)}: {share * 100:.1f}%</span>"
        for name, share, color in parts
    )
    _html(
        f'<div class="segbar" role="img" aria-label="Porsi waktu per tahap">{segments}</div>'
        f'<div class="seg-legend">{legend}</div>'
    )


def quota_meters(used: dict[str, int], overflow: dict[str, int], limit: int, categories):
    """Isi setiap kategori dibanding kuotanya, misalnya Gambar 7/10.

    used: file yang diterima per kategori, overflow: file yang ditolak karena kuota penuh.
    """
    cards = []
    for category in categories:
        count = used.get(category, 0)
        extra = overflow.get(category, 0)
        if extra:
            note, tone = f"Penuh, {extra} file ditolak", "warn"
        elif count >= limit:
            note, tone = "Penuh", "full"
        elif count:
            note, tone = f"{limit - count} slot tersisa", "open"
        else:
            note, tone = "Belum ada file", "empty"
        cards.append(
            f'<div class="quota quota-{tone}" role="listitem">'
            '<div class="quota-top">'
            f'<span class="quota-name">{escape(category)}</span>'
            f'<span class="quota-count"><b>{count}</b> / {limit}</span>'
            "</div>"
            f'<div class="quota-bar" role="progressbar" aria-label="Kuota {escape(category)}" '
            f'aria-valuemin="0" aria-valuemax="{limit}" aria-valuenow="{count}">'
            f'<span style="width:{min(count / limit, 1) * 100:.0f}%"></span></div>'
            f'<div class="quota-note">{escape(note)}</div>'
            "</div>"
        )
    _html(
        '<div class="quota-grid" role="list" aria-label="Kuota file per kategori">'
        + "".join(cards)
        + "</div>"
    )


def rejection_panel(groups: list[dict], title: str, intro: str):
    """File yang ditolak, dikelompokkan per alasan, lengkap dengan arahan.

    groups: hasil upload_rules.group_rejections / analysis_service.rejection_groups.
    """
    if not groups:
        return
    blocks = []
    for group in groups:
        files = "".join(
            f'<li><span class="fname">{escape(name)}</span>'
            f'<span class="freason">{escape(reason)}</span></li>'
            for name, reason in group["files"]
        )
        steps = "".join(f"<li>{escape(step)}</li>" for step in group["guidance"])
        blocks.append(
            '<div class="reject-group">'
            f'<div class="reject-group-title">{escape(group["title"])}'
            f'<span class="reject-count">{len(group["files"])} file</span></div>'
            f'<ul class="reject-files">{files}</ul>'
            f'<p class="reject-why"><b>Kenapa ditolak?</b> {escape(group["why"])}</p>'
            '<div class="reject-steps"><b>Yang bisa dilakukan</b>'
            f"<ul>{steps}</ul></div>"
            "</div>"
        )
    _html(
        '<div class="reject-panel" role="region" aria-label="File yang ditolak">'
        '<div class="reject-head">'
        '<span class="reject-icon" aria-hidden="true">!</span>'
        f'<div><div class="reject-title">{escape(title)}</div>'
        f'<div class="reject-sub">{escape(intro)}</div></div>'
        "</div>"
        + "".join(blocks)
        + "</div>"
    )


def empty_state(title: str, text: str):
    _html(
        f'<div class="empty-state"><div class="big">{escape(title)}</div>'
        f"{escape(text)}</div>"
    )


def info_card(title: str, body_html: str):
    """body_html harus sudah aman (dibuat oleh kode, bukan input pengguna)."""
    _html(f'<div class="info-card"><h4>{escape(title)}</h4>{body_html}</div>')
