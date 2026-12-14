from pathlib import Path

import streamlit as st

from src.key_manager import get_active_key_id, migrate_legacy_key
from src.navigation import build_pages
from src.ui.styles import load_custom_css


ASSETS_DIR = Path(__file__).resolve().parent / "assets"

st.set_page_config(
    page_title="RSA Digital Document Security",
    page_icon=":material/shield_lock:",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_custom_css()
st.logo(str(ASSETS_DIR / "logo.svg"), size="large")

try:
    migrate_legacy_key()
except Exception as error:
    st.error(f"Migrasi RSA Key lama gagal: {error}")

navigation = st.navigation(build_pages())

with st.sidebar:
    try:
        active_key = get_active_key_id()
    except Exception:
        active_key = None
    key_line = (
        f'<span class="status-dot" style="background:var(--good)"></span>'
        f"<b>{active_key}</b>"
        if active_key
        else '<span class="status-dot" style="background:var(--warn)"></span>'
        "<b>Belum ada Active Key</b>"
    )
    st.markdown(
        '<div class="sidebar-card">'
        f"Active Key<br>{key_line}<br><br>"
        "RSA-2048 &middot; OAEP-SHA256<br>AES-256-GCM &middot; SHA-256"
        "</div>",
        unsafe_allow_html=True,
    )

navigation.run()
