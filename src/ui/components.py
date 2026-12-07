import streamlit as st


def render_page_header(kicker: str, title: str, description: str):
    st.markdown(
        f"""
        <div class="page-header">
            <div class="page-kicker">{kicker}</div>
            <div class="page-title">{title}</div>
            <div class="page-description">{description}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status(label: str, active: bool = False):
    css = "key-status active" if active else "key-status"
    st.markdown(
        f'<span class="{css}">{label}</span>',
        unsafe_allow_html=True,
    )


def render_footer():
    st.divider()
    st.caption(
        "RSA DIGITAL DOCUMENT SECURITY  |  "
        "RSA-2048  /  RSA-OAEP-SHA256  /  AES-256-GCM"
    )
