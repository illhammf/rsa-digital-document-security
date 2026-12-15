import streamlit as st

from src.services.document_limits import (
    CATEGORIES,
    MAX_BATCH_FILES,
    MAX_FILE_SIZE_MB,
    MAX_FILES_PER_CATEGORY,
    MAX_PACKAGE_SIZE_MB,
)
from src.ui.components import render_page_header, section_heading, stat_grid


def render():
    render_page_header(
        "Tentang aplikasi",
        "RSA Digital Document Security, tugas mata kuliah Kriptografi.",
    )

    stat_grid(
        [
            {"label": "Nama", "value": "Ilham Firmansyah", "tone": "accent"},
            {"label": "NIM", "value": "20240801102", "tone": "accent"},
            {"label": "Mata Kuliah", "value": "Kriptografi", "tone": "info"},
        ]
    )

    col1, col2 = st.columns(2, gap="large")
    with col1:
        section_heading(None, "Implementasi")
        st.markdown(
            """
- **RSA-2048** dengan padding **OAEP-SHA256** untuk mengunci AES key
- **AES-256-GCM** dengan nonce acak 96-bit untuk isi dokumen
- Header paket (nama file, ukuran, key ID, waktu) diautentikasi sebagai **AAD**
- **SHA-256** dokumen asli disimpan terenkripsi untuk verifikasi setelah dekripsi
- Private Key PEM (PKCS#8) dilindungi password
- Multi-key: generate, aktifkan, arsipkan, hapus
"""
        )
    with col2:
        section_heading(None, "Batas aplikasi")
        st.markdown(
            f"""
- Maks. **{MAX_FILES_PER_CATEGORY} file per kategori** ({", ".join(CATEGORIES)}),
  jadi paling banyak **{MAX_BATCH_FILES} file** per batch
- Maks. **{MAX_FILE_SIZE_MB} MB** per dokumen dan **{MAX_PACKAGE_SIZE_MB} MB** per paket .rsadoc;
  file yang melanggar batas ditolak beserta alasan dan arahannya, file lain tetap diproses
- AES-GCM memberi kerahasiaan dan integritas, **bukan** tanda tangan digital
  (tidak ada non-repudiation)
- Kunci disimpan lokal di perangkat; backup Private Key dan password tanggung jawab pengguna
- File diproses di memori; dokumen sangat besar perlu *chunked encryption*
"""
        )

    section_heading(None, "Alur dokumen")
    st.markdown(
        """
1. File diunggah; waktu upload dicatat per file.
2. SHA-256 dokumen asli dihitung dan AES-256 key acak dibuat.
3. Isi dokumen dienkripsi AES-256-GCM, dengan header paket sebagai AAD.
4. AES key dienkripsi dengan RSA Public Key (RSA-OAEP-SHA256).
5. Paket `.rsadoc` (JSON + Base64) disimpan bersama `key_id`.
6. Saat dekripsi: Private Key dibuka dengan password, AES key dibuka, ciphertext
   didekripsi sambil memverifikasi tag, lalu SHA-256 hasil dibandingkan dengan aslinya.
7. Setiap tahap diukur waktunya, direkap per kategori, dan bisa diekspor sebagai laporan PDF, CSV, atau ZIP.
"""
    )
