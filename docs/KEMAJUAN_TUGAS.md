# Kemajuan Tugas — RSA Digital Document Security

Mata kuliah Kriptografi · Ilham Firmansyah (20240801102)
Terakhir diperbarui: 15 Desember 2026

Dokumen ini mencatat revisi dari dosen, apa yang sudah dikerjakan, dan apa
yang masih bisa ditambahkan. Centang `[x]` = selesai, `[ ]` = belum.

---

## 1. Revisi dari dosen

| # | Permintaan dosen | Status | Di mana |
|---|---|---|---|
| 1 | Upload lebih dari satu file sekaligus (misal 10) | ✅ Selesai | Halaman **Enkripsi** dan **Dekripsi**: maks. 10 file per batch |
| 2 | Tiap file boleh beda ukuran dan beda format | ✅ Selesai | 26 format (dokumen, gambar, audio, video), maks. 10 MB per file |
| 3 | Hasil analisis: kapan diupload (tanggal & jam) | ✅ Selesai | Kolom **Waktu upload** per file (presisi milidetik) |
| 4 | Hasil analisis: berapa lama setiap proses | ✅ Selesai | Durasi per tahap untuk setiap file + grafik batang bertumpuk |
| 5 | Setelah dekripsi ada kesimpulan | ✅ Selesai | Kartu **Kesimpulan** + tab **Verifikasi integritas** |
| 6 | Tampilan tabel / mudah dibaca | ✅ Selesai | Tabel, kartu statistik, grafik, dan bar porsi waktu |
| 7 | Ekspor laporan (PDF atau ZIP) | ✅ Selesai | Tombol **Unduh semua (ZIP)**, **Unduh laporan (PDF)**, **Unduh data (CSV)** |
| 8 | Isi laporan: nama file, ukuran awal, lama kerja tiap tahap | ✅ Selesai | Bagian 1–2 laporan PDF dan kolom CSV |
| 9 | Tampilan lebih menarik dan keren | ✅ Selesai | Tema terang (bisa diganti gelap), logo, kartu, pipeline, grafik |

### Tahap yang diukur waktunya

**Enkripsi** (per file):
1. Baca file & hash SHA-256
2. Generate AES-256 key
3. Enkripsi AES-256-GCM
4. Enkripsi AES key (RSA-OAEP)
5. Packaging Base64 + JSON

**Dekripsi** (per file):
1. Baca & parsing paket
2. Buka Private Key (password), hanya sekali per key dalam satu batch
3. Dekripsi AES key (RSA-OAEP)
4. Dekripsi AES-256-GCM + cek tag
5. Verifikasi hash SHA-256

### Isi kesimpulan otomatis

- Berapa file berhasil/gagal dan alasannya
- Total data, total waktu, rata-rata per file, throughput (MB/s)
- **Integritas**: hash SHA-256 hasil dekripsi identik dengan dokumen asli
- Tahap paling berat beserta penjelasannya
- File tercepat dan terlama
- Perubahan ukuran (paket +-33% lebih besar karena Base64)
- Perbandingan waktu enkripsi vs dekripsi (dari activity log)

### Isi ekspor

| File | Isi |
|---|---|
| `laporan_*.pdf` | Header batch, kesimpulan singkat, 8 angka ringkasan, tabel detail per file, grafik & tabel waktu per tahap, porsi waktu, verifikasi integritas (dekripsi), catatan kegagalan, kesimpulan |
| `data_*.csv` | Satu baris per file: nama, format, kategori, status, ukuran, waktu upload/mulai/selesai, durasi tiap tahap (ms), throughput, SHA-256 |
| `rsadoc_*.zip` | PDF + CSV + `ringkasan.txt` + folder `hasil/` berisi file .rsadoc atau dokumen hasil dekripsi |

Laporan batch lama bisa diunduh ulang di **Riwayat & Laporan → Riwayat batch & laporan**.

> **Catatan tentang "waktu upload":** aplikasi mencatat kapan file *diterima*
> oleh aplikasi. Lama transfer jaringan dari browser ke server tidak bisa
> diukur dari sisi Python (terjadi di browser sebelum aplikasi menerima file),
> jadi yang diukur adalah waktu baca file dan setiap tahap kriptografi.

---

## 2. Perbaikan bug & keamanan

- [x] **Key yang sudah dihapus muncul lagi.** Migrasi key lama berjalan di setiap
  reload. Sekarang hanya sekali, dan hanya jika registry masih kosong
  (`legacy_migration_done`). File backup registry juga tidak dibuat ulang terus.
- [x] **Tes menimpa key asli.** `tests/test_rsa.py` menulis ke folder `keys/`.
  Sekarang semua tes memakai folder sementara (`tests/conftest.py`).
- [x] **Metadata paket bisa dipalsukan.** Nama file, ukuran, key ID, dan waktu
  enkripsi sekarang diautentikasi sebagai AAD AES-GCM. Paket yang diubah walau
  satu karakter akan ditolak (format `.rsadoc` versi 2).
- [x] **Verifikasi hasil dekripsi.** Hash SHA-256 dokumen asli disimpan
  *terenkripsi* di dalam paket, lalu dibandingkan setelah dekripsi.
- [x] **Pesan error kosong** saat paket diubah. Sekarang muncul pesan jelas,
  misalnya "Verifikasi tag AES-GCM gagal: isi atau metadata paket telah diubah."
- [x] **Batas 10 MB menyesatkan.** Dulu file asli hanya bisa +-7.5 MB. Sekarang dokumen
  asli benar-benar sampai 10 MB (paket hasil maks. 15 MB).
- [x] File terlalu besar tidak lagi membatalkan seluruh batch; file itu dicatat "Gagal" di laporan.
- [x] Password Private Key salah: pesan jelas, dan dicoba sekali saja per key.
- [x] Paket versi lama (v1) tetap bisa didekripsi.
- [x] Dashboard memakai label aktivitas dan waktu lokal (bukan kode mentah/UTC).
- [x] Log aktivitas ditulis atomik dan tidak lagi ikut masuk git (`storage/`).
- [x] `requirements.txt` diubah ke UTF-8 dan ditambah `pytest`.
- [x] File tidak terpakai dihapus: `src/custom_style.py`, `src/services/batch_report_service.py`.

---

## 3. Struktur proyek (setelah revisi)

```
app.py                         # entry point Streamlit + sidebar
assets/                        # logo tema terang dan gelap
src/
  aes_manager.py               # AES-256-GCM (dengan AAD)
  rsa_manager.py               # contoh RSA teks (dipakai tes)
  package_format.py            # format .rsadoc v2 (header, AAD, OAEP)
  encryption_service.py        # enkripsi + pengukuran waktu per tahap
  decryption_service.py        # dekripsi + verifikasi tag & SHA-256
  key_manager.py               # multi RSA Key (generate/aktif/arsip/hapus)
  file_manager.py              # kategori & format file
  navigation.py                # daftar halaman
  services/
    batch_service.py           # proses batch 10 file (tanpa Streamlit)
    analysis_service.py        # statistik & kesimpulan otomatis
    report_service.py          # ekspor PDF, CSV, ZIP
    activity_service.py        # activity log & riwayat batch
    document_limits.py         # batas ukuran & format waktu/ukuran
  ui/
    theme.py                   # palet terang/gelap
    styles.py                  # CSS
    components.py              # judul, kartu, pipeline, kesimpulan
    charts.py                  # grafik Altair
    results.py                 # tampilan hasil batch (dipakai 3 halaman)
  pages/                       # dashboard, encrypt, decrypt, key, activity, about
tests/                         # 70 tes otomatis (semua lulus)
```

---

## 4. Cara menjalankan & menguji

```powershell
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

```powershell
python -m pytest -q
```

---

## 5. Skenario demo untuk presentasi

1. **RSA Key**: buat RSA Key baru (password min. 8 karakter).
2. **Enkripsi**: unggah 10 file berbeda (mis. PDF, DOCX, XLSX, JPG, PNG,
   MP3, WAV, MP4, PPTX, TXT) dengan ukuran beragam. Tunjukkan tabel antrian
   (waktu upload, perkiraan ukuran .rsadoc).
3. Klik **Enkripsi**, lalu tunjukkan hasilnya: kartu statistik, ringkasan analisis,
   tab **Waktu per tahap** (grafik), lalu klik **Unduh semua (ZIP)**.
4. **Dekripsi**: unggah file .rsadoc dari folder `hasil/` di ZIP,
   isi password, klik **Dekripsi**.
5. Tunjukkan **Kesimpulan** dan tab **Verifikasi integritas** (SHA-256 identik).
6. *(Opsional)* Buka satu file .rsadoc dengan Notepad, ubah satu huruf pada
   `original_filename`, lalu dekripsi lagi: aplikasi menolaknya. Ini bukti AAD bekerja.
7. **Riwayat & Laporan**: buka batch sebelumnya dan unduh ulang laporannya.

---

## 6. TODO / ide pengembangan berikutnya

- [ ] Tanda tangan digital RSA-PSS (agar ada non-repudiation, bukan hanya integritas)
- [ ] Chunked/streaming encryption untuk file > 10 MB
- [ ] Format paket biner (tanpa Base64) agar ukuran tidak bertambah 33%
- [ ] Ekspor laporan ke Excel (.xlsx) langsung
- [ ] Grafik tren performa dari beberapa batch (ukuran file vs waktu)
- [ ] Backup/ekspor Public Key untuk dibagikan ke pengirim lain

---

## 7. Riwayat perubahan

| Tanggal | Perubahan |
|---|---|
| 15 Des 2026 | Tampilan terang sebagai bawaan dengan pilihan Terang/Gelap di sidebar, halaman RSA Key dirombak (kartu per key, dialog konfirmasi), tombol dan label dirapikan, tombol Kosongkan daftar, grafik lebih terbaca |
| 14 Des 2026 | Revisi dosen: batch 10 file, analisis waktu per tahap, kesimpulan dekripsi, ekspor PDF/CSV/ZIP, UI baru, format .rsadoc v2 (AAD + SHA-256), perbaikan bug migrasi key & isolasi tes |
| 8 Des 2026 | Laporan hasil batch awal, update halaman About |
| 7 Des 2026 | Waktu enkripsi & dekripsi |
