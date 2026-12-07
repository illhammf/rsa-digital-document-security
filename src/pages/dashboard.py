import streamlit as st

from src.key_manager import get_active_key_id, list_key_pairs
from src.services.activity_service import get_activity_summary
from src.ui.components import render_page_header


def render():
    render_page_header(
        "Overview",
        "Security Dashboard",
        "Ringkasan RSA Key, status protokol, dan aktivitas aplikasi.",
    )

    keys = list_key_pairs()
    active_id = get_active_key_id()
    summary = get_activity_summary()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("RSA Key", len(keys))
    col2.metric("Active Key", "Ada" if active_id else "Belum ada")
    col3.metric("Dokumen Dienkripsi", summary["encrypted"])
    col4.metric("Dokumen Didekripsi", summary["decrypted"])

    st.write("")
    st.markdown("### Hybrid Encryption Flow")
    st.markdown(
        """
        <div class="flow-line">
            <div class="flow-node">Dokumen</div>
            <div class="flow-arrow">→</div>
            <div class="flow-node">AES-256-GCM</div>
            <div class="flow-arrow">→</div>
            <div class="flow-node">RSA-2048 / OAEP-SHA256</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.write("")
    left, right = st.columns(2)
    with left:
        st.markdown("#### Status Aktif")
        if active_id:
            st.success(f"Active RSA Key: `{active_id}`")
        else:
            st.warning("Belum ada RSA Key aktif.")
    with right:
        st.markdown("#### Status Algoritma")
        st.info("RSA-2048 · RSA-OAEP-SHA256")
        st.info("AES-256 · GCM · 96-bit nonce")

    st.write("")
    st.markdown("### Aktivitas Terakhir")
    from src.services.activity_service import get_activity

    activities = get_activity()
    if not activities:
        st.caption("Belum ada aktivitas yang tercatat.")
    else:
        for item in activities[:5]:
            st.markdown(
                f'<div class="log-card"><strong>{item["action"]}</strong>'
                f'<br><span style="color:#777777;font-size:12px">'
                f'{item["timestamp"]}</span></div>',
                unsafe_allow_html=True,
            )
