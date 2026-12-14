from html import escape

import streamlit as st

from src.key_manager import (
    archive_key,
    delete_key_pair,
    generate_key_pair,
    list_key_pairs,
    set_active_key,
    unarchive_key,
)
from src.services.activity_service import (
    get_activity_summary,
    log_activity,
)
from src.services.document_limits import format_local_timestamp
from src.ui.components import empty_state, render_page_header, section_heading


FLASH_KEY = "key_flash"


def _finish(message: str):
    """Simpan pesan sukses lalu muat ulang agar daftar key ikut terbarui."""
    st.session_state[FLASH_KEY] = message
    st.rerun()


def _apply(operation, action: str, key_id: str, message: str):
    try:
        operation()
        log_activity(action, {"key_id": key_id})
    except Exception as error:
        st.error(str(error))
        return
    _finish(message)


@st.dialog("Arsipkan RSA Key aktif")
def _archive_active_dialog(key_id: str, replacements: list[str]):
    st.write(f"**{key_id}** sedang dipakai untuk enkripsi. Pilih penggantinya dulu.")
    replacement_id = st.selectbox("RSA Key pengganti", options=replacements)
    if st.button("Arsipkan", type="primary", width="stretch"):
        _apply(
            lambda: archive_key(key_id, replacement_id),
            "rsa_key_archived",
            key_id,
            f"{key_id} diarsipkan. Key aktif sekarang {replacement_id}.",
        )


@st.dialog("Hapus RSA Key")
def _delete_dialog(key_id: str, is_active: bool, replacements: list[str], usage_count: int):
    st.write(
        f"**{key_id}** akan dihapus permanen. Paket .rsadoc yang dienkripsi "
        "dengan key ini tidak akan bisa didekripsi lagi."
    )
    if usage_count:
        st.warning(f"Tercatat {usage_count} enkripsi memakai key ini.")
    else:
        st.caption(
            "Log aplikasi tidak mencatat pemakaian key ini, tetapi itu belum "
            "tentu berarti key ini tidak pernah dipakai."
        )
    replacement_id = (
        st.selectbox("RSA Key aktif pengganti", options=replacements)
        if is_active else None
    )
    confirmed = st.checkbox("Saya mengerti dan tetap ingin menghapus")
    if st.button("Hapus permanen", type="primary", width="stretch", disabled=not confirmed):
        _apply(
            lambda: delete_key_pair(key_id, replacement_id),
            "rsa_key_deleted",
            key_id,
            f"{key_id} sudah dihapus.",
        )


def _create_form():
    section_heading(None, "Buat RSA Key baru")
    with st.form("generate_rsa_key", clear_on_submit=True):
        password = st.text_input(
            "Password Private Key",
            type="password",
            help="Minimal 8 karakter.",
        )
        confirm_password = st.text_input("Ulangi password", type="password")
        make_active = st.checkbox("Langsung jadikan key aktif", value=True)
        submitted = st.form_submit_button(
            "Buat RSA Key",
            width="stretch",
            type="primary",
            icon=":material/add:",
        )
    st.caption("Password tidak bisa dipulihkan, jadi simpan baik-baik.")

    if not submitted:
        return
    if len(password) < 8:
        st.error("Password minimal 8 karakter.")
    elif password != confirm_password:
        st.error("Kedua password tidak sama.")
    else:
        try:
            result = generate_key_pair(password, set_as_active=make_active)
            log_activity("rsa_key_created", {"key_id": result["key_id"]})
        except Exception as error:
            log_activity("operation_failed", {"operation": "rsa_key_create"})
            st.error(f"Gagal membuat RSA Key: {error}")
            return
        _finish(f"RSA Key berhasil dibuat: {result['key_id']}")


def _key_card(item: dict, keys: list[dict], usage_count: int):
    key_id = item["key_id"]
    replacements = [
        key["key_id"]
        for key in keys
        if key["key_id"] != key_id and key["available"] and not key["is_archived"]
    ]

    with st.container(border=True, key=f"card_{key_id}"):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{key_id}**", width="content")
            if item["is_active"]:
                st.badge("Aktif", icon=":material/check_circle:", color="green")
            elif item["is_archived"]:
                st.badge("Diarsipkan", icon=":material/archive:", color="gray")
            else:
                st.badge("Siap dipakai", icon=":material/key:", color="blue")

        st.caption(
            f"Dibuat {format_local_timestamp(item['created_at'])}. "
            f"Tercatat dipakai {usage_count} kali untuk enkripsi."
        )
        st.caption("Sidik jari Public Key (SHA-256)")
        st.markdown(
            f'<div class="fingerprint">{escape(item["fingerprint"])}</div>',
            unsafe_allow_html=True,
        )
        if not item["available"]:
            st.error("File key tidak lengkap, sehingga key ini tidak bisa dipakai.")

        activate, archive, delete = st.columns(3)

        if activate.button(
            "Jadikan aktif",
            key=f"active_{key_id}",
            width="stretch",
            icon=":material/check:",
            disabled=item["is_active"] or item["is_archived"] or not item["available"],
        ):
            _apply(
                lambda: set_active_key(key_id),
                "active_key_changed",
                key_id,
                f"{key_id} sekarang dipakai untuk enkripsi.",
            )

        if item["is_archived"]:
            if archive.button(
                "Pulihkan",
                key=f"unarchive_{key_id}",
                width="stretch",
                icon=":material/unarchive:",
                disabled=not item["available"],
            ):
                _apply(
                    lambda: unarchive_key(key_id),
                    "rsa_key_unarchived",
                    key_id,
                    f"{key_id} dipulihkan dari arsip.",
                )
        elif archive.button(
            "Arsipkan",
            key=f"archive_{key_id}",
            width="stretch",
            icon=":material/archive:",
            disabled=not item["available"] or (item["is_active"] and not replacements),
            help=(
                "Buat RSA Key lain dulu sebagai pengganti."
                if item["is_active"] and not replacements
                else "Key tidak dipakai untuk enkripsi baru, tetapi masih bisa mendekripsi."
            ),
        ):
            if item["is_active"]:
                _archive_active_dialog(key_id, replacements)
            else:
                _apply(
                    lambda: archive_key(key_id),
                    "rsa_key_archived",
                    key_id,
                    f"{key_id} diarsipkan.",
                )

        if delete.button(
            "Hapus",
            key=f"delete_{key_id}",
            width="stretch",
            icon=":material/delete:",
            disabled=item["is_active"] and not replacements,
            help=(
                "Buat RSA Key lain dulu sebagai pengganti."
                if item["is_active"] and not replacements else None
            ),
        ):
            _delete_dialog(key_id, item["is_active"], replacements, usage_count)


def render():
    render_page_header(
        "RSA Key",
        "Buat dan kelola pasangan key RSA-2048. Private Key selalu disimpan "
        "terenkripsi dengan password.",
    )

    message = st.session_state.pop(FLASH_KEY, None)
    if message:
        st.success(message, icon=":material/check_circle:")

    left, right = st.columns([1, 1.35], gap="large")
    with left:
        _create_form()

    with right:
        section_heading(None, "Daftar RSA Key")
        keys = list_key_pairs()
        if not keys:
            empty_state("Belum ada RSA Key", "Isi password di formulir untuk membuat key pertama.")
            return
        usage = get_activity_summary()["key_usage"]
        for item in keys:
            _key_card(item, keys, usage.get(item["key_id"], 0))
