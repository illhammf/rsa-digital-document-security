"""Daftar halaman aplikasi. Objek halaman disimpan agar bisa ditautkan
dari halaman lain (misalnya tombol pintasan di Dashboard)."""

import streamlit as st

from src.pages import (
    about,
    activity_logs,
    dashboard,
    decrypt_document,
    encrypt_document,
    key_management,
)


_PAGES: dict[str, st.Page] = {}


def build_pages() -> dict[str, list]:
    _PAGES.update(
        {
            "dashboard": st.Page(
                dashboard.render, title="Dashboard", icon=":material/space_dashboard:",
                default=True,
            ),
            "encrypt": st.Page(
                encrypt_document.render, title="Encrypt Documents", icon=":material/lock:",
                url_path="encrypt",
            ),
            "decrypt": st.Page(
                decrypt_document.render, title="Decrypt Documents", icon=":material/lock_open:",
                url_path="decrypt",
            ),
            "keys": st.Page(
                key_management.render, title="Key Management", icon=":material/key:",
                url_path="key-management",
            ),
            "activity": st.Page(
                activity_logs.render, title="Activity & Reports", icon=":material/monitoring:",
                url_path="activity",
            ),
            "about": st.Page(
                about.render, title="About", icon=":material/info:", url_path="about",
            ),
        }
    )
    return {
        "Workspace": [_PAGES["dashboard"], _PAGES["encrypt"], _PAGES["decrypt"]],
        "Kelola": [_PAGES["keys"], _PAGES["activity"], _PAGES["about"]],
    }


def get_page(name: str) -> st.Page | None:
    return _PAGES.get(name)
