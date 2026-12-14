# RSA Digital Document Security

Aplikasi Streamlit untuk mengamankan dokumen dengan **hybrid encryption**:
isi dokumen dienkripsi **AES-256-GCM**, lalu AES key-nya dikunci dengan
**RSA-2048 (OAEP-SHA256)**. Tugas mata kuliah Kriptografi.

## Fitur

- Enkripsi & dekripsi **batch hingga 10 file** (format dan ukuran berbeda, maks. 10 MB per file)
- Analisis per file: waktu upload, durasi setiap tahap kriptografi, ukuran sebelum/sesudah
- Kesimpulan otomatis + verifikasi integritas (tag AES-GCM dan SHA-256)
- Ekspor laporan **PDF**, data **CSV**, dan paket **ZIP** (laporan + file hasil)
- Multi RSA Key: generate, aktifkan, arsipkan, hapus
- Activity log dan riwayat batch yang laporannya bisa diunduh ulang

## Menjalankan

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Tes

```powershell
python -m pytest -q
```

Tes memakai folder sementara, jadi tidak menyentuh `keys/` dan `storage/` asli.

## Dokumentasi

Revisi dosen, perbaikan, struktur proyek, dan skenario demo ada di
[docs/KEMAJUAN_TUGAS.md](docs/KEMAJUAN_TUGAS.md).
