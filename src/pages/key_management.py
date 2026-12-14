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
from src.ui.components import render_page_header


def render():
    render_page_header(
        "Key Vault",
        "Key Management",
        "Generate, pilih, arsipkan, dan hapus pasangan RSA-2048 secara terkontrol. "
        "Private Key selalu disimpan terenkripsi dengan password.",
        highlight="Management",
    )

    left, right = st.columns([1, 1.35], gap="large")

    with left:
        st.markdown("### Generate RSA Key")
        with st.form("generate_rsa_key"):
            password = st.text_input(
                "Password Private Key",
                type="password",
            )
            confirm_password = st.text_input(
                "Konfirmasi Password",
                type="password",
            )
            make_active = st.checkbox(
                "Jadikan Active Key setelah dibuat",
                value=True,
            )
            submitted = st.form_submit_button(
                "Generate RSA-2048",
                width="stretch",
                type="primary",
            )

        if submitted:
            if len(password) < 8:
                st.error("Password minimal 8 karakter.")
            elif password != confirm_password:
                st.error("Konfirmasi password tidak cocok.")
            else:
                try:
                    result = generate_key_pair(
                        password,
                        set_as_active=make_active,
                    )
                    log_activity(
                        "rsa_key_created",
                        {"key_id": result["key_id"]},
                    )
                    st.success(f"RSA Key berhasil dibuat: {result['key_id']}")
                    st.rerun()
                except Exception as error:
                    log_activity("operation_failed", {"operation": "rsa_key_create"})
                    st.error(f"Gagal membuat RSA Key: {error}")

    with right:
        st.markdown("### Key Vault")
        keys = list_key_pairs()
        if not keys:
            st.info("Belum ada RSA Key.")
            return

        summary = get_activity_summary()

        for item in keys:
            status_parts = []
            if item["is_active"]:
                status_parts.append("ACTIVE")
            elif item["is_archived"]:
                status_parts.append("ARCHIVED")
            else:
                status_parts.append("AVAILABLE")

            status_label = "  ·  ".join(status_parts)
            availability = "Lengkap" if item["available"] else "Tidak lengkap"

            with st.expander(
                f"{item['key_id']}  ·  {status_label}",
                expanded=item["is_active"],
            ):
                st.caption("Key ID")
                st.code(item["key_id"])
                st.caption("SHA-256 Public Key Fingerprint")
                st.markdown(
                    f'<div class="fingerprint">{item["fingerprint"]}</div>',
                    unsafe_allow_html=True,
                )
                st.caption("Created At")
                st.write(item["created_at"])
                st.caption("Ketersediaan File")
                st.write(availability)

                col1, col2 = st.columns(2)

                with col1:
                    if not item["is_active"] and not item["is_archived"] and item["available"]:
                        if st.button(
                            "Set sebagai Active",
                            key=f"active_{item['key_id']}",
                            width="stretch",
                        ):
                            try:
                                set_active_key(item["key_id"])
                                log_activity(
                                    "active_key_changed",
                                    {"key_id": item["key_id"]},
                                )
                                st.success("Active RSA Key berhasil diubah.")
                                st.rerun()
                            except Exception as error:
                                st.error(str(error))

                with col2:
                    if item["is_archived"]:
                        if st.button(
                            "Unarchive",
                            key=f"unarchive_{item['key_id']}",
                            width="stretch",
                        ):
                            try:
                                unarchive_key(item["key_id"])
                                log_activity(
                                    "rsa_key_unarchived",
                                    {"key_id": item["key_id"]},
                                )
                                st.rerun()
                            except Exception as error:
                                st.error(str(error))
                    elif not item["is_active"] and item["available"]:
                        if st.button(
                            "Archive",
                            key=f"archive_{item['key_id']}",
                            width="stretch",
                        ):
                            try:
                                archive_key(item["key_id"])
                                log_activity(
                                    "rsa_key_archived",
                                    {"key_id": item["key_id"]},
                                )
                                st.success("RSA Key berhasil diarsipkan.")
                                st.rerun()
                            except Exception as error:
                                st.error(str(error))

                if item["is_active"]:
                    st.caption(
                        "Key aktif tidak dapat diarsipkan atau dihapus "
                        "tanpa memilih penggantinya."
                    )
                    replacement_options = [
                        key["key_id"]
                        for key in keys
                        if key["key_id"] != item["key_id"]
                        and key["available"]
                        and not key["is_archived"]
                    ]
                    replacement_id = st.selectbox(
                        "RSA Key pengganti",
                        options=replacement_options,
                        key=f"replacement_archive_{item['key_id']}",
                        disabled=not replacement_options,
                    ) if replacement_options else None
                    if replacement_options:
                        if st.button(
                            "Archive key aktif",
                            key=f"archive_active_{item['key_id']}",
                            width="stretch",
                        ):
                            try:
                                archive_key(item["key_id"], replacement_id)
                                log_activity(
                                    "rsa_key_archived",
                                    {"key_id": item["key_id"]},
                                )
                                st.rerun()
                            except Exception as error:
                                st.error(str(error))

                st.divider()
                usage_count = summary["key_usage"].get(item["key_id"], 0)
                if usage_count:
                    st.warning(
                        f"Terdapat {usage_count} aktivitas enkripsi tercatat "
                        "menggunakan key ini. Penghapusan permanen dapat "
                        "menghilangkan kemampuan dekripsi dokumen terkait."
                    )
                else:
                    st.caption(
                        "Aplikasi tidak memiliki bukti bahwa key ini pernah "
                        "atau tidak pernah digunakan untuk dokumen di luar activity log."
                    )

                replacement_id = None
                if item["is_active"]:
                    replacement_options = [
                        key["key_id"]
                        for key in keys
                        if key["key_id"] != item["key_id"]
                        and key["available"]
                        and not key["is_archived"]
                    ]
                    if replacement_options:
                        replacement_id = st.selectbox(
                            "Key pengganti sebelum hapus",
                            options=replacement_options,
                            key=f"replacement_delete_{item['key_id']}",
                        )
                    else:
                        st.info("Buat atau pilih key lain sebelum menghapus key aktif.")

                confirmed = st.checkbox(
                    "Saya memahami key dapat tidak bisa digunakan untuk dekripsi.",
                    key=f"delete_confirm_{item['key_id']}",
                )
                delete_disabled = (
                    not confirmed
                    or (item["is_active"] and not replacement_id)
                )
                if st.button(
                    "Hapus RSA Key",
                    key=f"delete_{item['key_id']}",
                    disabled=delete_disabled,
                    width="stretch",
                ):
                    try:
                        delete_key_pair(
                            item["key_id"],
                            replacement_id,
                        )
                        log_activity(
                            "rsa_key_deleted",
                            {"key_id": item["key_id"]},
                        )
                        st.success("RSA Key berhasil dihapus.")
                        st.rerun()
                    except Exception as error:
                        st.error(str(error))
