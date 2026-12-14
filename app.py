from html import escape
from pathlib import Path

import streamlit as st

from src.key_manager import get_active_key_id, migrate_legacy_key
from src.navigation import build_pages
from src.ui.styles import load_custom_css
from src.ui.theme import apply_mode, current_mode


ASSETS_DIR = Path(__file__).resolve().parent / "assets"
LOGOS = {"light": "logo.svg", "dark": "logo-dark.svg"}
THEME_MODES = {"Terang": "light", "Gelap": "dark"}
THEME_ICONS = {"Terang": ":material/light_mode:", "Gelap": ":material/dark_mode:"}


def _change_theme():
    apply_mode(THEME_MODES[st.session_state["theme_choice"]])
    st.session_state["theme_changed"] = True


st.set_page_config(
    page_title="RSA Digital Document Security",
    page_icon=":material/shield_lock:",
    layout="wide",
    initial_sidebar_state="auto",
)

# Browser baru menerima warna tema di awal setiap run, jadi perlu satu rerun lagi
if st.session_state.pop("theme_changed", False):
    st.rerun()

load_custom_css()
st.logo(str(ASSETS_DIR / LOGOS[current_mode()]), size="large")

try:
    migrate_legacy_key()
except Exception as error:
    st.error(f"Migrasi RSA Key lama gagal: {error}")

navigation = st.navigation(build_pages())

with st.sidebar:
    st.session_state["theme_choice"] = next(
        label for label, mode in THEME_MODES.items() if mode == current_mode()
    )
    st.segmented_control(
        "Tampilan",
        options=list(THEME_MODES),
        format_func=lambda label: f"{THEME_ICONS[label]} {label}",
        key="theme_choice",
        required=True,
        on_change=_change_theme,
        width="stretch",
    )

    try:
        active_key = get_active_key_id()
    except Exception:
        active_key = None
    tone, key_text = (
        ("good", active_key) if active_key else ("warn", "Belum ada")
    )
    st.markdown(
        '<div class="sidebar-card">'
        "RSA Key aktif<br>"
        f'<span class="status-dot" style="background:var(--{tone})"></span>'
        f"<b>{escape(key_text)}</b>"
        "</div>",
        unsafe_allow_html=True,
    )

navigation.run()
