import streamlit as st
import tempfile
from src.custom_style import load_custom_css

from pathlib import Path

from src.rsa_manager import (
    generate_key_pair,
    load_public_key,
    load_private_key,
    PUBLIC_KEY_PATH,
    PRIVATE_KEY_PATH,
)

from src.encryption_service import encrypt_document
from src.decryption_service import decrypt_document

from src.file_manager import (
    get_file_category,
    get_file_information,
    get_supported_extensions,
)


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="RSA Digital Document Security",
    page_icon="🔐",
    layout="wide",
)

# untuk memuat file CSS kustom untuk mempercantik tampilan aplikasi Streamlit
load_custom_css()


st.markdown(
    """
    <div class="hero-card">
        <div class="hero-label">
            DIGITAL SECURITY PLATFORM
        </div>

        <div class="hero-title">
            🔐 RSA Digital Document Security
        </div>

        <div class="hero-description">
            Secure your digital documents with
            RSA-2048 and AES-256-GCM Hybrid Encryption.
        </div>

        <br>

        <span class="security-badge">
            ● Local Security Application
        </span>
    </div>
    """,
    unsafe_allow_html=True,
)


# ==========================================
# SIDEBAR: KEY MANAGEMENT
# ==========================================

with st.sidebar:
    st.header("🔑 Key Management")

    st.write(
        "Buat pasangan RSA Public Key dan Private Key "
        "sebelum menggunakan fitur enkripsi."
    )

    with st.form("generate_keys_form"):
        new_password = st.text_input(
            "Password Private Key",
            type="password",
            help="Minimal 8 karakter.",
        )

        confirm_password = st.text_input(
            "Konfirmasi Password",
            type="password",
        )

        generate_button = st.form_submit_button(
            "Generate RSA Keys",
            use_container_width=True,
        )

    if generate_button:
        if len(new_password) < 8:
            st.error("Password minimal harus 8 karakter.")

        elif new_password != confirm_password:
            st.error("Konfirmasi password tidak cocok.")

        else:
            try:
                generate_key_pair(new_password)

                st.success("Pasangan RSA Key berhasil dibuat!")

            except Exception as error:
                st.error(f"Gagal membuat RSA Key: {error}")

    st.divider()

    if PUBLIC_KEY_PATH.exists() and PRIVATE_KEY_PATH.exists():
        st.success("RSA Key tersedia")

        st.caption("Public Key: tersedia")
        st.caption("Private Key: tersedia dan dilindungi password")
    else:
        st.warning("RSA Key belum tersedia.")


# ==========================================
# MAIN TABS
# ==========================================

dashboard_tab, encrypt_tab, decrypt_tab = st.tabs(
    [
        "🏠 Dashboard",
        "🔒 Enkripsi Dokumen",
        "🔓 Dekripsi Dokumen",
    ]
)


# ==========================================
# DASHBOARD
# ==========================================

with dashboard_tab:

    st.subheader("Dashboard")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("RSA Key", "2048 bit")

    with col2:
        st.metric("AES Key", "256 bit")

    with col3:
        st.metric("AES Mode", "GCM")

    st.divider()

    st.subheader("Tentang Aplikasi")

    st.write(
        """
        RSA Digital Document Security merupakan aplikasi
        untuk mengamankan dokumen digital menggunakan
        kombinasi algoritma kriptografi asimetris dan simetris.
        """
    )

    st.markdown(
        """
        **Algoritma yang digunakan:**

        - **RSA-2048:** Mengamankan kunci AES menggunakan Public Key.
        - **AES-256-GCM:** Mengenkripsi isi dokumen dan memverifikasi integritasnya.
        - **RSA-OAEP-SHA256:** Mekanisme padding untuk proses RSA.
        """
    )

    st.subheader("Jenis Dokumen yang Didukung")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.info("📄 Teks")

    with col2:
        st.info("🖼️ Gambar")

    with col3:
        st.info("🎵 Audio")

    with col4:
        st.info("🎬 Video")

    st.caption(
        "Format yang didukung dapat dilihat pada bagian Enkripsi Dokumen."
    )


# ==========================================
# ENCRYPTION
# ==========================================

with encrypt_tab:

    st.subheader("🔒 Enkripsi Dokumen")

    st.write(
        "Pilih dokumen digital yang ingin diamankan."
    )

    supported_extensions = [
        extension.replace(".", "")
        for extension in get_supported_extensions()
    ]

    uploaded_file = st.file_uploader(
        "Upload Dokumen",
        type=supported_extensions,
        key="encrypt_upload",
    )

    if uploaded_file is not None:

        st.write("### Informasi Dokumen")

        file_category = get_file_category(uploaded_file.name)

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Nama File", uploaded_file.name)

        with col2:
            st.metric("Kategori", file_category)

        with col3:
            st.metric(
                "Ukuran",
                f"{uploaded_file.size / 1024:.2f} KB",
            )

        st.divider()

        if not PUBLIC_KEY_PATH.exists():
            st.warning(
                "Public Key belum tersedia. "
                "Buat RSA Key terlebih dahulu melalui sidebar."
            )

        else:
            if st.button(
                "🔒 Enkripsi Dokumen",
                use_container_width=True,
                type="primary",
            ):

                try:
                    public_key = load_public_key()

                    with tempfile.TemporaryDirectory() as temp_dir:

                        temp_path = Path(temp_dir)

                        input_path = temp_path / uploaded_file.name

                        output_path = (
                            temp_path /
                            f"{uploaded_file.name}.rsadoc"
                        )

                        input_path.write_bytes(
                            uploaded_file.getvalue()
                        )

                        with st.spinner("Sedang mengenkripsi dokumen..."):

                            encrypt_document(
                                input_path,
                                output_path,
                                public_key,
                            )

                        encrypted_data = output_path.read_bytes()

                    st.success("Dokumen berhasil dienkripsi!")

                    st.download_button(
                        label="⬇️ Download File Terenkripsi",
                        data=encrypted_data,
                        file_name=f"{uploaded_file.name}.rsadoc",
                        mime="application/json",
                        use_container_width=True,
                    )

                    st.info(
                        "Simpan file hasil enkripsi dan pastikan "
                        "Private Key yang sesuai tetap tersedia."
                    )

                except Exception as error:
                    st.error(
                        f"Proses enkripsi gagal: {error}"
                    )


# ==========================================
# DECRYPTION
# ==========================================

with decrypt_tab:

    st.subheader("🔓 Dekripsi Dokumen")

    st.write(
        "Upload file .rsadoc dan masukkan password "
        "untuk membuka Private Key."
    )

    encrypted_file = st.file_uploader(
        "Upload File Terenkripsi",
        type=["rsadoc"],
        key="decrypt_upload",
    )

    private_key_password = st.text_input(
        "Password Private Key",
        type="password",
        key="decrypt_password",
    )

    if encrypted_file is not None:

        st.info(
            f"File dipilih: {encrypted_file.name}"
        )

        if st.button(
            "🔓 Dekripsi Dokumen",
            use_container_width=True,
            type="primary",
        ):

            if not private_key_password:
                st.warning("Masukkan password Private Key terlebih dahulu.")

            elif not PRIVATE_KEY_PATH.exists():
                st.error("Private Key tidak ditemukan.")

            else:
                try:
                    private_key = load_private_key(
                        private_key_password
                    )

                    with tempfile.TemporaryDirectory() as temp_dir:

                        temp_path = Path(temp_dir)

                        encrypted_path = (
                            temp_path / "uploaded.rsadoc"
                        )

                        output_dir = temp_path / "decrypted"

                        encrypted_path.write_bytes(
                            encrypted_file.getvalue()
                        )

                        with st.spinner("Sedang mendekripsi dokumen..."):

                            output_path = decrypt_document(
                                encrypted_path,
                                output_dir,
                                private_key,
                            )

                        decrypted_data = output_path.read_bytes()

                        original_filename = output_path.name

                    st.success(
                        "Dokumen berhasil didekripsi dan autentikasi berhasil!"
                    )

                    st.write(
                        f"**Nama dokumen asli:** {original_filename}"
                    )

                    st.download_button(
                        label="⬇️ Download Dokumen Asli",
                        data=decrypted_data,
                        file_name=original_filename,
                        mime="application/octet-stream",
                        use_container_width=True,
                    )

                except Exception:
                    st.error(
                        "Dekripsi gagal. Periksa password, "
                        "Private Key, dan kondisi file terenkripsi."
                    )


# ==========================================
# FOOTER
# ==========================================


st.markdown(
    """
    <div class="app-footer">
        RSA DIGITAL DOCUMENT SECURITY
        <br>
        Python · Streamlit · RSA-2048 · AES-256-GCM
        <br>
        Secure your files. Protect your information.
    </div>
    """,
    unsafe_allow_html=True,
)
