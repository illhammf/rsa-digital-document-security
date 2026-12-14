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
                encrypt_document.render, title="Enkripsi", icon=":material/lock:",
                url_path="encrypt",
            ),
            "decrypt": st.Page(
                decrypt_document.render, title="Dekripsi", icon=":material/lock_open:",
                url_path="decrypt",
            ),
            "keys": st.Page(
                key_management.render, title="RSA Key", icon=":material/key:",
                url_path="key-management",
            ),
            "activity": st.Page(
                activity_logs.render, title="Riwayat & Laporan", icon=":material/monitoring:",
                url_path="activity",
            ),
            "about": st.Page(
                about.render, title="Tentang", icon=":material/info:", url_path="about",
            ),
        }
    )
    return {
        "Menu utama": [_PAGES["dashboard"], _PAGES["encrypt"], _PAGES["decrypt"]],
        "Kelola": [_PAGES["keys"], _PAGES["activity"], _PAGES["about"]],
    }


def get_page(name: str) -> st.Page | None:
    return _PAGES.get(name)
