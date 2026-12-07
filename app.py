import streamlit as st
import tempfile

from src.decryption_service import (
    decrypt_document,
    get_encrypted_key_id,
)

from src.key_manager import ( # untuk mengelola RSA Key, termasuk pembuatan, pemuatan, dan pengaturan kunci aktif
    generate_key_pair as generate_managed_key_pair,
    list_key_pairs,
    load_public_key as load_managed_public_key,
    load_private_key as load_managed_private_key,
    get_active_key_id,
    set_active_key,
    delete_key_pair,
    migrate_legacy_key,
)

from pathlib import Path
from textwrap import dedent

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
    get_supported_extensions,
)

# =========================================================
# PAGE CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="RSA Digital Document Security",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# =========================================================
# CUSTOM CSS
# =========================================================

def load_custom_css():

    css = """
    <style>

    /* GLOBAL */

    .stApp {
        background:
            radial-gradient(
                circle at 85% 0%,
                rgba(14, 165, 233, 0.10),
                transparent 32%
            ),
            #080F1C;
    }

    [data-testid="stHeader"] {
        background: transparent;
    }

    .block-container {
        max-width: 1450px;
        padding-top: 2rem;
        padding-bottom: 2rem;
    }

    h1, h2, h3 {
        color: #F1F5F9 !important;
        font-weight: 700 !important;
    }

    p, li {
        color: #B8C7DC;
    }

    hr {
        border-color: #24354D;
    }

    /* SIDEBAR */

    [data-testid="stSidebar"] {
        background: #0D1728;
        border-right: 1px solid #223650;
    }

    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #E5F0FF !important;
    }

    [data-testid="stSidebar"] .stMarkdown p {
        font-size: 13px;
    }

    /* TABS */

    button[data-baseweb="tab"] {
        color: #94A3B8;
        font-weight: 600;
        padding: 14px 18px;
    }

    button[data-baseweb="tab"][aria-selected="true"] {
        color: #38BDF8;
    }

    div[data-baseweb="tab-highlight"] {
        background: #38BDF8;
    }

    /* BUTTONS */

    .stButton > button,
    .stDownloadButton > button {
        border-radius: 10px;
        min-height: 44px;
        font-weight: 600;
        transition: all 0.2s ease;
    }

    .stButton > button[kind="primary"] {
        background: linear-gradient(
            135deg,
            #0284C7,
            #2563EB
        );
        color: white;
        border: none;
    }

    .stButton > button:hover,
    .stDownloadButton > button:hover {
        border-color: #38BDF8;
        color: #7DD3FC;
        transform: translateY(-1px);
    }

    /* INPUTS */

    input, textarea {
        border-radius: 9px !important;
    }

    [data-baseweb="select"] > div {
        border-radius: 9px;
    }

    /* METRICS */

    [data-testid="stMetric"] {
        background: #111E31;
        border: 1px solid #263B57;
        border-radius: 14px;
        padding: 18px;
    }

    [data-testid="stMetricLabel"] {
        color: #94A3B8;
    }

    [data-testid="stMetricValue"] {
        color: #7DD3FC;
    }

    /* FILE UPLOADER */

    [data-testid="stFileUploader"] {
        background: #111E31;
        border: 1px dashed #2874A6;
        border-radius: 14px;
        padding: 14px;
    }

    /* ALERTS */

    [data-testid="stAlert"] {
        border-radius: 10px;
    }

    /* CUSTOM HERO */

    .hero-card {
        background: linear-gradient(
            120deg,
            #10243B,
            #103653,
            #10243B
        );
        border: 1px solid #245078;
        border-radius: 20px;
        padding: 32px;
        margin-bottom: 25px;
        position: relative;
        overflow: hidden;
    }

    .hero-label {
        color: #38BDF8;
        font-size: 11px;
        font-weight: 800;
        letter-spacing: 3px;
        text-transform: uppercase;
    }

    .hero-title {
        color: #F0F9FF;
        font-size: 34px;
        font-weight: 800;
        margin-top: 15px;
        line-height: 1.3;
    }

    .hero-description {
        color: #B8C7DC;
        font-size: 14px;
        line-height: 1.8;
        max-width: 700px;
        margin-top: 10px;
    }

    .hero-badge {
        display: inline-block;
        background: rgba(34, 197, 94, 0.12);
        color: #4ADE80;
        border: 1px solid rgba(34, 197, 94, 0.3);
        padding: 7px 13px;
        border-radius: 30px;
        font-size: 11px;
        font-weight: 700;
        margin-top: 20px;
    }

    /* SECTION CARDS */

    .info-card {
        background: #111E31;
        border: 1px solid #263B57;
        border-radius: 15px;
        padding: 20px;
        min-height: 145px;
    }

    .info-card-icon {
        font-size: 25px;
        margin-bottom: 12px;
    }

    .info-card-title {
        color: #E5F0FF;
        font-size: 16px;
        font-weight: 700;
        margin-bottom: 8px;
    }

    .info-card-description {
        color: #94A3B8;
        font-size: 12px;
        line-height: 1.7;
    }

    /* PROCESS STEPS */

    .process-card {
        background: #111E31;
        border: 1px solid #263B57;
        border-radius: 13px;
        padding: 17px;
        min-height: 120px;
    }

    .process-number {
        color: #38BDF8;
        font-size: 12px;
        font-weight: 800;
        letter-spacing: 1px;
    }

    .process-title {
        color: #E5F0FF;
        font-size: 14px;
        font-weight: 700;
        margin-top: 9px;
    }

    .process-description {
        color: #94A3B8;
        font-size: 11px;
        line-height: 1.6;
        margin-top: 6px;
    }

    /* FOOTER */

    .app-footer {
        background: #0D1728;
        border: 1px solid #223650;
        border-radius: 15px;
        padding: 22px;
        text-align: center;
        margin-top: 25px;
    }

    .footer-title {
        color: #7DD3FC;
        font-size: 13px;
        font-weight: 800;
        letter-spacing: 2px;
    }

    .footer-name {
        color: #F1F5F9;
        font-size: 15px;
        font-weight: 700;
        margin-top: 12px;
    }

    .footer-detail {
        color: #94A3B8;
        font-size: 12px;
        margin-top: 6px;
    }

    .footer-tech {
        color: #64748B;
        font-size: 11px;
        margin-top: 16px;
        line-height: 1.8;
    }

    </style>
    """

    st.markdown(dedent(css), unsafe_allow_html=True)

load_custom_css()

# Migrasi RSA Key lama jika masih tersedia.
try:
    migrate_legacy_key()
except Exception as error:
    st.error(
        f"Migrasi RSA Key lama gagal: {error}"
    )

# =========================================================
# HELPER COMPONENTS
# =========================================================


def render_html(content):
    st.html(
        dedent(content).strip()
    )


def render_footer():

    render_html(
        """
        <div class="app-footer">

            <div class="footer-title">
                RSA DIGITAL DOCUMENT SECURITY
            </div>

            <div class="footer-name">
                Ilham Firmansyah
            </div>

            <div class="footer-detail">
                NIM: 20240801102
            </div>

            <div class="footer-detail">
                Mata Kuliah: Kriptografi
            </div>

            <div class="footer-tech">
                PYTHON · STREAMLIT · RSA-2048 · AES-256-GCM
                <br>
                Secure your files. Protect your information.
            </div>

        </div>
        """
    )

# =========================================================
# SIDEBAR: KEY MANAGEMENT
# =========================================================

with st.sidebar:

    st.markdown("## 🔐 RSA SECURITY")
    st.caption("DIGITAL DOCUMENT PROTECTION")
    st.divider()

    st.markdown("### 🔑 Key Management")

    with st.form("generate_keys_form"):

        new_password = st.text_input(
            "Password Private Key",
            type="password",
        )

        confirm_password = st.text_input(
            "Konfirmasi Password",
            type="password",
        )

        generate_button = st.form_submit_button(
            "⚡ Generate New RSA Key",
            use_container_width=True,
            type="primary",
        )

    if generate_button:

        if len(new_password) < 8:
            st.error("Password minimal 8 karakter.")

        elif new_password != confirm_password:
            st.error("Konfirmasi password tidak cocok.")

        else:
            try:
                result = generate_managed_key_pair(
                    new_password
                )

                st.success(
                    f"RSA Key berhasil dibuat: {result['key_id']}"
                )

                st.rerun()

            except Exception as error:
                st.error(f"Gagal membuat RSA Key: {error}")

    st.divider()

    # KEY SELECTION

    st.markdown("### 🎯 Active RSA Key")

    available_keys = list_key_pairs()

    if available_keys:

        current_active = get_active_key_id()

        key_options = [
            item["key_id"]
            for item in available_keys
            if item["available"]
        ]

        if key_options:

            selected_key = st.selectbox(
                "Pilih key untuk enkripsi baru",
                options=key_options,
                index=(
                    key_options.index(current_active)
                    if current_active in key_options
                    else 0
                ),
            )

            if selected_key != current_active:

                if st.button(
                    "Set as Active Key",
                    use_container_width=True,
                ):

                    set_active_key(selected_key)

                    st.success("Active RSA Key berhasil diubah.")

                    st.rerun()

        else:
            st.warning("Tidak ada pasangan RSA Key yang lengkap.")

    else:
        st.warning("Belum ada RSA Key.")

    st.divider()

    # KEY HISTORY

    st.markdown("### 📚 Key History")

    if available_keys:

        for index, item in enumerate(available_keys, start=1):

            status = (
                "🟢 ACTIVE"
                if item["is_active"]
                else "⚪ ARCHIVED"
            )

            with st.expander(
                f"RSA Key #{index} — {status}"
            ):

                st.caption("Key ID")

                st.code(item["key_id"])

                st.caption("Fingerprint")

                st.code(item["fingerprint"])

                st.caption("Created At")

                st.write(item["created_at"])

                st.caption(
                    "Private Key: tersimpan dan dilindungi password"
                )

    else:
        st.info("Riwayat RSA Key masih kosong.")

    if available_keys:
        st.divider()
        st.markdown("### Hapus RSA Key")
        st.warning(
            "Dokumen yang dienkripsi dengan key ini mungkin tidak dapat "
            "didekripsi lagi. Aplikasi tidak dapat memastikan semua dokumen "
            "yang bergantung pada key ini."
        )
        delete_options = [item["key_id"] for item in available_keys]
        delete_key_id = st.selectbox(
            "Pilih key yang akan dihapus",
            options=delete_options,
            key="delete_key_id",
        )
        current_active = get_active_key_id()
        replacement_id = None
        if delete_key_id == current_active:
            replacements = [item for item in available_keys
                            if item["key_id"] != delete_key_id]
            if replacements:
                replacement_id = st.selectbox(
                    "Pilih Active Key pengganti",
                    options=[item["key_id"] for item in replacements],
                    key="replacement_active_key_id",
                )
            else:
                st.info("Buat key lain sebelum menghapus Active Key ini.")
        confirmed = st.checkbox(
            "Saya paham penghapusan key dapat membuat dokumen lama tidak bisa dibuka.",
            key="confirm_key_deletion",
        )
        if st.button(
            "Hapus key yang dipilih",
            disabled=not confirmed or (delete_key_id == current_active and not replacement_id),
            type="secondary",
            use_container_width=True,
        ):
            try:
                delete_key_pair(delete_key_id, replacement_id)
                st.success("RSA Key terpilih berhasil dihapus.")
                st.rerun()
            except Exception as error:
                st.error(f"Key tidak dapat dihapus: {error}")


# =========================================================
# HERO HEADER
# =========================================================

render_html(
    """
    <div class="hero-card">

        <div class="hero-label">
            DIGITAL SECURITY PLATFORM
        </div>

        <div class="hero-title">
            🔐 RSA Digital Document Security
        </div>

        <div class="hero-description">
            Lindungi dokumen digital menggunakan teknologi
            Hybrid Encryption dengan kombinasi RSA-2048
            dan AES-256-GCM.
            Sederhana digunakan, kuat dalam perlindungan data.
        </div>

        <div class="hero-badge">
            ● LOCAL SECURITY APPLICATION
        </div>

    </div>
    """
)

# =========================================================
# NAVIGATION TABS
# =========================================================

dashboard_tab, encrypt_tab, decrypt_tab = st.tabs(
    [
        "🏠 Dashboard",
        "🔒 Enkripsi Dokumen",
        "🔓 Dekripsi Dokumen",
    ]
)

# =========================================================
# DASHBOARD
# =========================================================

with dashboard_tab:

    st.markdown("## Dashboard")

    st.caption(
        "Ringkasan sistem keamanan dokumen digital."
    )

    st.write("")

    col1, col2, col3 = st.columns(3)

    with col1:

        st.metric(
            "RSA Algorithm",
            "2048 bit",
            help="Ukuran kunci RSA yang digunakan.",
        )

    with col2:

        st.metric(
            "AES Key",
            "256 bit",
            help="Ukuran kunci simetris untuk enkripsi dokumen.",
        )

    with col3:

        st.metric(
            "Encryption Mode",
            "GCM",
            help="Galois/Counter Mode dengan autentikasi.",
        )

    st.write("")

    st.markdown("### 🛡️ Tentang Aplikasi")

    st.write(
        """
        RSA Digital Document Security adalah aplikasi
        untuk mengamankan dokumen digital menggunakan
        kombinasi algoritma kriptografi asimetris dan simetris.
        """
    )

    st.write("")

    st.markdown("### ⚙️ Teknologi Kriptografi")

    col1, col2, col3 = st.columns(3)

    with col1:

        render_html(
            """
            <div class="info-card">
                <div class="info-card-icon">🔐</div>
                <div class="info-card-title">RSA-2048</div>
                <div class="info-card-description">
                    Mengamankan AES Key menggunakan
                    pasangan Public Key dan Private Key.
                </div>
            </div>
            """
        )

    with col2:

        render_html(
            """
            <div class="info-card">
                <div class="info-card-icon">⚡</div>
                <div class="info-card-title">AES-256-GCM</div>
                <div class="info-card-description">
                    Mengenkripsi isi dokumen sekaligus
                    memverifikasi integritas data.
                </div>
            </div>
            """
        )

    with col3:

        render_html(
            """
            <div class="info-card">
                <div class="info-card-icon">🔏</div>
                <div class="info-card-title">RSA-OAEP-SHA256</div>
                <div class="info-card-description">
                    Mekanisme padding RSA untuk
                    mengamankan AES Key.
                </div>
            </div>
            """
        )

    st.write("")

    st.markdown("### 📂 Format Dokumen yang Didukung")

    categories = [
        ("📄", "Dokumen Teks", "TXT, PDF, DOCX, DOC"),
        ("🖼️", "Gambar", "PNG, JPG, JPEG, BMP, WEBP"),
        ("🎵", "Audio", "MP3, WAV, OGG, M4A, FLAC"),
        ("🎬", "Video", "MP4, MOV, AVI, MKV, WEBM"),
    ]

    columns = st.columns(4)

    for column, category in zip(columns, categories):

        icon, title, description = category

        with column:

            render_html(
                f"""
                <div class="info-card">
                    <div class="info-card-icon">{icon}</div>
                    <div class="info-card-title">{title}</div>
                    <div class="info-card-description">
                        {description}
                    </div>
                </div>
                """
            )

    st.write("")

    st.markdown("### 🔄 Cara Kerja Hybrid Encryption")

    process_columns = st.columns(4)

    process_steps = [
        (
            "01",
            "Upload File",
            "Pilih dokumen digital yang akan diamankan.",
        ),
        (
            "02",
            "Generate AES Key",
            "Sistem membuat AES Key secara acak.",
        ),
        (
            "03",
            "RSA Encryption",
            "RSA mengamankan AES Key menggunakan Public Key.",
        ),
        (
            "04",
            "Secure Document",
            "File terenkripsi disimpan dalam format .rsadoc.",
        ),
    ]

    for column, step in zip(
        process_columns,
        process_steps,
    ):

        number, title, description = step

        with column:

            render_html(
                f"""
                <div class="process-card">
                    <div class="process-number">
                        STEP {number}
                    </div>

                    <div class="process-title">
                        {title}
                    </div>

                    <div class="process-description">
                        {description}
                    </div>
                </div>
                """
            )

    st.write("")

    st.info(
        "Tips: Simpan file .rsadoc dan Private Key "
        "yang sesuai. Keduanya diperlukan untuk "
        "mengembalikan dokumen asli."
    )

# =========================================================
# ENCRYPTION PAGE
# =========================================================

with encrypt_tab:

    st.markdown("## 🔒 Enkripsi Dokumen")

    st.caption(
        "Amankan dokumen digital menggunakan Hybrid Encryption."
    )

    st.write("")

    st.markdown("### 1. Pilih Dokumen")

    supported_extensions = [
        extension.replace(".", "")
        for extension in get_supported_extensions()
    ]

    uploaded_file = st.file_uploader(
        "Upload dokumen yang ingin dienkripsi",
        type=supported_extensions,
        key="encrypt_upload",
        help="Pilih file teks, gambar, audio, atau video.",
    )

    if uploaded_file is not None:

        file_category = get_file_category(
            uploaded_file.name
        )

        file_size = uploaded_file.size

        st.write("")

        st.markdown("### 2. Informasi Dokumen")

        col1, col2, col3 = st.columns(3)

        with col1:

            st.metric(
                "Nama File",
                uploaded_file.name,
            )

        with col2:

            st.metric(
                "Kategori",
                file_category,
            )

        with col3:

            st.metric(
                "Ukuran File",
                f"{file_size / 1024:.2f} KB",
            )

        st.write("")

        st.markdown("### 3. Proses Enkripsi")

        # Key manager menyimpan key baru di keys/key_pairs; jangan
        # menggantungkan enkripsi pada file legacy rsa_manager.py.
        if not get_active_key_id():

            st.warning(
                "Belum ada RSA Key aktif. "
                "Buat RSA Key melalui sidebar terlebih dahulu."
            )

        else:

            st.info(
                "Dokumen akan dienkripsi menggunakan "
                "AES-256-GCM. AES Key kemudian diamankan "
                "menggunakan RSA Public Key."
            )

            if st.button(
                "🔒 Mulai Enkripsi Dokumen",
                use_container_width=True,
                type="primary",
            ):

                try:

                    active_key_id = get_active_key_id()

                    if not active_key_id:
                        st.error("Belum ada RSA Key aktif.")
                        st.stop()

                    public_key = load_managed_public_key(
                        active_key_id
                    )

                    with tempfile.TemporaryDirectory() as temp_dir:

                        temp_path = Path(temp_dir)

                        input_path = (
                            temp_path / uploaded_file.name
                        )

                        output_path = (
                            temp_path /
                            f"{uploaded_file.name}.rsadoc"
                        )

                        input_path.write_bytes(
                            uploaded_file.getvalue()
                        )

                        with st.spinner(
                            "Sedang mengenkripsi dokumen..."
                        ):

                            encrypt_document(
                                input_path,
                                output_path,
                                public_key,
                                key_id=active_key_id,
                            )

                        encrypted_data = (
                            output_path.read_bytes()
                        )

                    st.success(
                        "Dokumen berhasil dienkripsi!"
                    )

                    st.markdown(
                        "### 📦 Hasil Enkripsi"
                    )

                    st.write(
                        "File terenkripsi siap diunduh."
                    )

                    st.download_button(
                        label="⬇️ Download File .rsadoc",
                        data=encrypted_data,
                        file_name=(
                            f"{uploaded_file.name}.rsadoc"
                        ),
                        mime="application/json",
                        use_container_width=True,
                        type="primary",
                    )

                    st.info(
                        "Simpan file .rsadoc dan pastikan "
                        "Private Key pasangannya tetap tersedia."
                    )

                except Exception as error:

                    st.error(
                        f"Proses enkripsi gagal: {error}"
                    )

# =========================================================
# DECRYPTION PAGE
# =========================================================

with decrypt_tab:

    st.markdown("## 🔓 Dekripsi Dokumen")

    st.caption(
        "Kembalikan dokumen terenkripsi menjadi file aslinya."
    )

    st.write("")

    st.markdown("### 1. Upload File Terenkripsi")

    encrypted_file = st.file_uploader(
        "Pilih file .rsadoc",
        type=["rsadoc"],
        key="decrypt_upload",
        help="Upload file hasil enkripsi dari aplikasi ini.",
    )

    st.write("")

    st.markdown("### 2. Autentikasi Private Key")

    private_key_password = st.text_input(
        "Password Private Key",
        type="password",
        key="decrypt_password",
        help="Masukkan password yang digunakan ketika membuat RSA Key.",
    )

    if encrypted_file is not None:

        st.success(
            f"File terpilih: {encrypted_file.name}"
        )

        st.write("")

        st.markdown("### 3. Proses Dekripsi")

        st.info(
            "Pastikan file .rsadoc berasal dari pasangan "
            "RSA Key yang sesuai."
        )


        if st.button(
            "🔓 Mulai Dekripsi Dokumen",
            use_container_width=True,
            type="primary",
        ):

            if not private_key_password:

                st.warning(
                    "Masukkan password Private Key terlebih dahulu."
                )

            else:

                try:

                    with tempfile.TemporaryDirectory() as temp_dir:

                        temp_path = Path(temp_dir)

                        # Membuat lokasi file sementara
                        encrypted_path = (
                            temp_path / "uploaded.rsadoc"
                        )

                        output_dir = (
                            temp_path / "decrypted"
                        )

                        # Menyimpan file upload
                        encrypted_path.write_bytes(
                            encrypted_file.getvalue()
                        )

                        # Membaca identitas RSA Key
                        encrypted_key_id = get_encrypted_key_id(
                            encrypted_path
                        )

                        # Memeriksa ketersediaan RSA Key
                        available_keys = [
                            item for item in list_key_pairs()
                            if item["available"]
                        ]

                        # Paket baru selalu menentukan key secara eksplisit.
                        # Paket lama tanpa key_id meminta pengguna memilihnya.
                        if encrypted_key_id:
                            selected_key_id = encrypted_key_id
                            if selected_key_id not in {
                                item["key_id"] for item in available_keys
                            }:
                                raise ValueError(
                                    "RSA Key pada paket tidak ditemukan."
                                )
                        else:
                            if not available_keys:
                                raise ValueError(
                                    "Paket lama tidak memiliki key_id dan "
                                    "belum ada RSA Key yang tersedia."
                                )
                            selected_key_id = st.selectbox(
                                "Paket lama: pilih RSA Key yang digunakan",
                                options=[item["key_id"] for item in available_keys],
                                key="legacy_decrypt_key_id",
                            )

                        # Memuat Private Key yang sesuai
                        private_key = load_managed_private_key(
                            selected_key_id,
                            private_key_password
                        )

                        # Proses dekripsi
                        with st.spinner(
                            "Sedang mendekripsi dokumen..."
                        ):

                            output_path = decrypt_document(
                                encrypted_path,
                                output_dir,
                                private_key,
                            )

                        decrypted_data = output_path.read_bytes()

                        original_filename = output_path.name

                    st.success(
                        "Dokumen berhasil didekripsi!"
                    )

                    st.markdown(
                        "### 📄 Dokumen Berhasil Dipulihkan"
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
                        type="primary",
                    )

                    st.info(
                        "Dokumen berhasil dipulihkan "
                        "dan autentikasi AES-GCM berhasil."
                    )

                except Exception as error:

                    st.error(
                        f"Dekripsi gagal: {error}"
                    )


# =========================================================
# FOOTER
# =========================================================

st.divider()

render_footer()
