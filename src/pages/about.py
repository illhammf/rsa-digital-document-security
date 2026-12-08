import streamlit as st

from src.ui.components import render_page_header


def render():
    render_page_header(
        "Information",
        "About",
        "RSA Digital Document Security · Mata Kuliah Kriptografi",
    )

    st.markdown("### Identitas")
    identity1, identity2, identity3 = st.columns(3)
    identity1.metric("Nama", "Ilham Firmansyah")
    identity2.metric("NIM", "20240801102")
    identity3.metric("Mata Kuliah", "Kriptografi")

    st.write("")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown(
            """
            ### Implementasi
            - RSA-2048
            - RSA-OAEP dengan SHA-256
            - AES-256-GCM
            - 96-bit nonce acak
            - Private Key PEM dilindungi password
            """
        )
    with col2:
        st.markdown(
            """
            ### Batas Aplikasi
            - AES-GCM menyediakan kerahasiaan dan autentikasi integritas.
            - AES-GCM bukan tanda tangan digital dan tidak memberikan non-repudiation.
            - Kunci disimpan secara lokal pada perangkat.
            - Backup Private Key dan password tetap tanggung jawab pengguna.
            """
        )

    st.divider()
    st.markdown(
        """
        ### Alur Dokumen
        1. AES Key acak dibuat untuk setiap dokumen.
        2. Isi dokumen dienkripsi menggunakan AES-256-GCM.
        3. AES Key diamankan menggunakan RSA Public Key.
        4. Paket `.rsadoc` menyimpan key_id dan komponen kriptografi.
        5. Dekripsi menggunakan Private Key sesuai key_id.

        File saat ini dibaca ke memori. Untuk dokumen sangat besar,
        fitur chunked encryption perlu dirancang dan diuji terpisah.
        """
    )
