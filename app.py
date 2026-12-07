import streamlit as st

from src.key_manager import migrate_legacy_key
from src.pages import (
    about,
    activity_logs,
    dashboard,
    decrypt_document,
    encrypt_document,
    key_management,
)
from src.ui.styles import load_custom_css


st.set_page_config(
    page_title="RSA Digital Document Security",
    page_icon="RS",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_custom_css()

try:
    migrate_legacy_key()
except Exception as error:
    st.error(f"Migrasi RSA Key lama gagal: {error}")

pages = {
    "Workspace": [
        st.Page(dashboard.render, title="Dashboard", icon=":material/grid_view:", default=True),
        st.Page(key_management.render, title="Key Management", icon=":material/key:"),
        st.Page(encrypt_document.render, title="Encrypt Document", icon=":material/lock:"),
        st.Page(decrypt_document.render, title="Decrypt Document", icon=":material/no_encryption:"),
        st.Page(activity_logs.render, title="Activity Logs", icon=":material/history:"),
        st.Page(about.render, title="About", icon=":material/info:"),
    ]
}

navigation = st.navigation(pages)
navigation.run()
