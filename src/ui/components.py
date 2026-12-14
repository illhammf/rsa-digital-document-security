"""Komponen HTML kecil yang dipakai di semua halaman.

Semua teks dari pengguna/data di-escape sebelum dimasukkan ke HTML.
"""

from html import escape

import streamlit as st


# Palet kategori mode gelap (tervalidasi CVD terhadap surface #0F1626)
STAGE_COLORS = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"]

_TONE_ICONS = {"good": "&#10003;", "warn": "!", "bad": "&#10005;", "info": "i"}
_TONE_LABELS = {"good": "BERHASIL", "warn": "PERHATIAN", "bad": "GAGAL", "info": "ANALISIS"}
_TONE_COLORS = {
    "good": "var(--good)",
    "warn": "var(--warn)",
    "bad": "var(--bad)",
    "info": "var(--info)",
}


def _html(markup: str):
    st.markdown(markup, unsafe_allow_html=True)


def render_page_header(
    kicker: str,
    title: str,
    description: str,
    highlight: str | None = None,
    chips: list[str] | None = None,
):
    """Hero header. highlight = bagian judul yang diberi gradien."""
    title_html = escape(title)
    if highlight and highlight in title:
        title_html = escape(title).replace(
            escape(highlight), f'<span class="grad">{escape(highlight)}</span>', 1
        )
    chips_html = ""
    if chips:
        chips_html = '<div class="chip-row">' + "".join(
            f'<span class="chip">{chip}</span>' for chip in chips
        ) + "</div>"
    _html(
        '<div class="hero">'
        f'<div class="hero-kicker"><span class="dot"></span>{escape(kicker)}</div>'
        f'<div class="hero-title">{title_html}</div>'
        f'<p class="hero-desc">{escape(description)}</p>'
        f"{chips_html}"
        "</div>"
    )


def section_heading(number: str | None, title: str, subtitle: str | None = None):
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
    """Alur proses: [(judul, keterangan), ...]"""
    blocks = "".join(
        '<div class="pipe-step">'
        f'<div class="pipe-index">{index:02d}</div>'
        f'<div class="pipe-title">{escape(title)}</div>'
        f'<div class="pipe-sub">{escape(subtitle)}</div>'
        "</div>"
        for index, (title, subtitle) in enumerate(steps, start=1)
    )
    _html(f'<div class="pipeline" style="--steps:{len(steps)}">{blocks}</div>')


def verdict_banner(tone: str, title: str, detail: str):
    _html(
        f'<div class="verdict" style="--tone:{_TONE_COLORS.get(tone, "var(--info)")}">'
        f'<div class="verdict-icon">{_TONE_ICONS.get(tone, "i")}</div>'
        f'<div><div class="verdict-title">{escape(title)}</div>'
        f'<div class="verdict-detail">{escape(detail)}</div></div>'
        "</div>"
    )


def conclusion_card(points: list[dict]):
    items = "".join(
        '<div class="conclusion-item">'
        f'<span class="c-badge c-{escape(point["tone"])}">'
        f'{_TONE_LABELS.get(point["tone"], "INFO")}</span>'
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
        f'<div class="seg" style="flex:{share:.6f} 1 0;background:{color}" '
        f'title="{escape(name)}: {share * 100:.1f}%">'
        + (f"{share * 100:.0f}%" if share >= 0.12 else "")
        + "</div>"
        for name, share, color in visible
    )
    legend = "".join(
        f'<span><span class="sw" style="background:{color}"></span>'
        f"{escape(name)} &middot; {share * 100:.1f}%</span>"
        for name, share, color in parts
    )
    _html(
        f'<div class="segbar" role="img" aria-label="Porsi waktu per tahap">{segments}</div>'
        f'<div class="seg-legend">{legend}</div>'
    )


def empty_state(title: str, text: str):
    _html(
        f'<div class="empty-state"><div class="big">{escape(title)}</div>'
        f"{escape(text)}</div>"
    )


def info_card(title: str, body_html: str):
    """body_html harus sudah aman (dibuat oleh kode, bukan input pengguna)."""
    _html(f'<div class="info-card"><h4>{escape(title)}</h4>{body_html}</div>')


def render_status(label: str, active: bool = False):
    tone = "good" if active else "info"
    _html(f'<span class="chip"><span class="status-dot" style="background:var(--{tone})"></span>{escape(label)}</span>')


def render_footer():
    st.divider()
    st.caption(
        "RSA DIGITAL DOCUMENT SECURITY  |  "
        "RSA-2048  /  RSA-OAEP-SHA256  /  AES-256-GCM"
    )
