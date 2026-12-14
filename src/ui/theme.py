"""Tema terang/gelap: satu sumber warna untuk Streamlit, CSS, dan grafik.

Streamlit mengirim pengaturan tema ke browser di setiap rerun, jadi mengubah
opsi theme.* lalu rerun akan mengganti tampilan tanpa memuat ulang halaman
(file yang sudah diunggah dan hasil batch tidak hilang).

Catatan: opsi ini berlaku untuk seluruh server, cocok untuk aplikasi lokal
satu pengguna seperti ini.
"""

from streamlit import config


DEFAULT_MODE = "light"

PALETTES = {
    "light": {
        "bg": "#F5F7FA",
        "surface": "#FFFFFF",
        "surface-2": "#EEF2F8",
        "border": "#D8DFEA",
        "border-strong": "#B9C4D6",
        "text": "#17233A",
        "muted": "#4A5872",
        "accent": "#1F56CC",
        "accent-hover": "#17429F",
        "accent-text": "#1A4BB5",
        "accent-soft": "#E8EFFD",
        "good": "#12753A",
        "good-soft": "#E3F4E8",
        "warn": "#8A5800",
        "warn-soft": "#FDF0D5",
        "bad": "#B8232A",
        "bad-soft": "#FCE7E8",
        # warna tahap proses di grafik (tervalidasi untuk buta warna)
        "stages": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"],
    },
    "dark": {
        "bg": "#0E1420",
        "surface": "#161E2E",
        "surface-2": "#1F293E",
        "border": "#2B3750",
        "border-strong": "#42527A",
        "text": "#E8EDF7",
        "muted": "#A9B5CB",
        "accent": "#3A68D8",
        "accent-hover": "#4C7AE8",
        "accent-text": "#9BBBFF",
        "accent-soft": "#1C2A4A",
        "good": "#6FD98A",
        "good-soft": "#16301F",
        "warn": "#F5C266",
        "warn-soft": "#33280F",
        "bad": "#FF9497",
        "bad-soft": "#3A1C20",
        "stages": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"],
    },
}


def current_mode() -> str:
    return "dark" if config.get_option("theme.base") == "dark" else "light"


def palette() -> dict:
    return PALETTES[current_mode()]


def theme_options(mode: str) -> dict:
    """Opsi [theme] Streamlit untuk satu mode (sama dengan .streamlit/config.toml)."""
    colors = PALETTES[mode]
    return {
        "base": mode,
        "primaryColor": colors["accent"],
        "backgroundColor": colors["bg"],
        "secondaryBackgroundColor": colors["surface-2"],
        "textColor": colors["text"],
        "linkColor": colors["accent-text"],
        "borderColor": colors["border-strong"],
        "dataframeHeaderBackgroundColor": colors["surface-2"],
    }


def apply_mode(mode: str):
    if mode not in PALETTES:
        raise ValueError(f"Mode tema tidak dikenal: {mode}")
    for name, value in theme_options(mode).items():
        config.set_option(f"theme.{name}", value)
