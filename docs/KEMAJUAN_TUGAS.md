# Kemajuan Tugas — RSA Digital Document Security

Mata kuliah Kriptografi · Ilham Firmansyah (20240801102)
Terakhir diperbarui: 15 Desember 2026

Dokumen ini mencatat revisi dari dosen, apa yang sudah dikerjakan, dan apa
yang masih bisa ditambahkan. Centang `[x]` = selesai, `[ ]` = belum.

---

## 1. Revisi dari dosen

### Tahap 1 (14 Desember 2026)

| # | Permintaan dosen | Status | Di mana |
|---|---|---|---|
| 1 | Upload lebih dari satu file sekaligus (misal 10) | ✅ Selesai | Halaman **Enkripsi** dan **Dekripsi**. Batasnya kemudian dinaikkan menjadi 10 file per kategori (revisi #11) |
| 2 | Tiap file boleh beda ukuran dan beda format | ✅ Selesai | 26 format (dokumen, gambar, audio, video), maks. 10 MB per file |
| 3 | Hasil analisis: kapan diupload (tanggal & jam) | ✅ Selesai | Kolom **Waktu upload** per file (presisi milidetik) |
| 4 | Hasil analisis: berapa lama setiap proses | ✅ Selesai | Durasi per tahap untuk setiap file + grafik batang bertumpuk |
| 5 | Setelah dekripsi ada kesimpulan | ✅ Selesai | Kartu **Kesimpulan** + tab **Verifikasi integritas** |
| 6 | Tampilan tabel / mudah dibaca | ✅ Selesai | Tabel, kartu statistik, grafik, dan bar porsi waktu |
| 7 | Ekspor laporan (PDF atau ZIP) | ✅ Selesai | Tombol **Unduh semua (ZIP)**, **Unduh laporan (PDF)**, **Unduh data (CSV)** |
| 8 | Isi laporan: nama file, ukuran awal, lama kerja tiap tahap | ✅ Selesai | Bagian 3 (Detail per file) dan 4 (Rincian waktu per tahap) laporan PDF, serta kolom CSV |
| 9 | Tampilan lebih menarik dan keren | ✅ Selesai | Tema terang (bisa diganti gelap), logo, kartu, pipeline, grafik |

### Tahap 2 (15 Desember 2026)

| # | Permintaan dosen | Status | Di mana |
|---|---|---|---|
| 10 | PDF dibuat seperti rekapan, penjelasannya diperjelas | ✅ Selesai | Laporan PDF: halaman depan (status batch, angka utama, **cara membaca laporan**), rekap per kategori + grafik + catatan per kategori, rekap per format, detail per kategori dengan subtotal, penjelasan di awal setiap bagian, **penjelasan istilah** |
| 11 | Tidak hanya maks. 10 file: misalnya 10 foto, 10 video, 10 dokumen, 10 musik | ✅ Selesai | Maks. **10 file per kategori** (Dokumen, Gambar, Audio, Video), jadi hingga **40 file per batch**. Kartu kuota per kategori di halaman Enkripsi dan Dekripsi |
| 12 | Hasil analisis merekap semua file berdasarkan kategorinya | ✅ Selesai | Bagian **Rekap per kategori** (tabel, grafik tahap per kategori, unduhan CSV) di aplikasi dan PDF; pilihan **Tampilkan kategori** untuk menyaring rincian; poin perbandingan kategori di kesimpulan |
| 13 | Upload lebih dari 10 MB ada error handling: kenapa tidak bisa dan arahannya | ✅ Selesai | File bertanda **⛔ Ditolak** di antrian, lalu panel **Kenapa ditolak?** dan **Yang bisa dilakukan** (tips mengecilkan file sesuai kategorinya). File lain tetap diproses. Penolakan tercatat di laporan PDF/CSV dan activity log |

### Aturan penolakan file

File yang ditolak tidak dibaca dan tidak diproses, tetapi tetap tercatat di
laporan. File yang ditolak karena format atau ukuran tidak memakai kuota
kategorinya.

| Jenis | Kapan terjadi | Arahan utama |
|---|---|---|
| Lebih dari 10 MB | Dokumen yang akan dienkripsi > 10 MB | Kecilkan atau pecah file (tips per kategori), lalu unggah ulang |
| Kuota kategori penuh | Sudah ada 10 file dari kategori yang sama | Proses batch ini dulu, sisanya di batch berikutnya |
| Format tidak didukung | Ekstensi di luar 26 format | Ubah ke format yang didukung; ZIP/RAR diekstrak dulu |
| Sudah terenkripsi | File `.rsadoc` diunggah di halaman Enkripsi | Buka lewat halaman Dekripsi |
| Bukan paket .rsadoc | File biasa diunggah di halaman Dekripsi | Unggah `.rsadoc` dari folder `hasil/` di ZIP enkripsi |
| Paket lebih dari 15 MB | Paket > 15 MB (paket asli aplikasi maks. sekitar 13.4 MB) | Pastikan paket berasal dari aplikasi ini |

Status **Ditolak** (file dicegah sebelum diproses) dibedakan dari **Gagal**
(file diproses tetapi error, misalnya paket rusak atau RSA Key tidak cocok).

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

- Berapa file berhasil, gagal, dan ditolak, beserta alasannya
- Total data, total waktu, rata-rata per file, throughput (MB/s)
- Rekap per kategori: jumlah file, ukuran, dan waktu tiap kategori
- Kategori dengan rata-rata waktu per file paling lama dan paling cepat, serta
  penjelasan perbedaan throughput antar kategori
- File yang ditolak per alasan, dengan arahan singkat
- **Integritas**: hash SHA-256 hasil dekripsi identik dengan dokumen asli
- Tahap paling berat beserta penjelasannya
- File tercepat dan terlama
- Perubahan ukuran (paket +-33% lebih besar karena Base64)
- Perbandingan waktu enkripsi vs dekripsi (dari activity log)

### Isi ekspor

| File | Isi |
|---|---|
| `laporan_*.pdf` | Halaman depan (status batch, angka utama, cara membaca laporan), lalu berurutan: Rekap per kategori (tabel, grafik, catatan per kategori), Rekap per format, Detail per file per kategori dengan subtotal, Rincian waktu per tahap (grafik per kategori, tabel, porsi waktu), Verifikasi integritas (khusus dekripsi), File yang ditolak atau gagal (jika ada; kenapa + yang bisa dilakukan), Kesimpulan, Penjelasan istilah. Nomor bagian menyesuaikan isi batch |
| `data_*.csv` | Satu baris per file: nama, format, kategori, status (Berhasil/Gagal/Ditolak), alasan, arahan, ukuran, waktu upload/mulai/selesai, durasi tiap tahap (ms), throughput, SHA-256 |
| `rekap_kategori_*.csv` | Satu baris per kategori + baris Total: jumlah file, berhasil/gagal/ditolak, format, ukuran, total dan rata-rata waktu, throughput, tahap terberat dan porsinya |
| `rsadoc_*.zip` | PDF + kedua CSV + `ringkasan.txt` + folder `hasil/<Kategori>/` berisi file .rsadoc atau dokumen hasil dekripsi, diberi nomor sesuai kolom No di laporan |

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
- [x] File terlalu besar tidak lagi membatalkan seluruh batch. Sekarang file itu
  ditandai "Ditolak" beserta alasan dan arahannya (revisi #13), bukan "Gagal".
- [x] **File di atas 10 MB dihentikan tanpa penjelasan.** Dulu uploader memakai
  filter `type=` dan `max_upload_size` 10 MB, sehingga file format lain atau di
  atas 10 MB dihentikan oleh Streamlit dengan pesan bawaan saja, tanpa alasan dan
  arahan. Sekarang filter dilepas dan batas teknis upload dibuat 200 MB
  (`server.maxUploadSize`), lalu aplikasi sendiri yang memeriksa format dan ukuran
  (10 MB) serta menjelaskan alasannya.
- [x] Kuota dekripsi dihitung dari kategori dokumen asli di dalam paket, bukan
  dari ekstensi `.rsadoc`, jadi 10 paket foto dan 10 paket video tetap muat.
- [x] Activity log mencatat file yang ditolak (aksi **File ditolak**). Dashboard
  dan Riwayat menampilkan jumlahnya, dan filter status punya pilihan **Ditolak**.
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
    upload_rules.py            # aturan terima/tolak file, kuota per kategori, alasan & arahan
    batch_service.py           # proses batch, maks. 10 file per kategori (tanpa Streamlit)
    analysis_service.py        # statistik, rekap per kategori/format, kesimpulan otomatis
    report_service.py          # ekspor PDF, CSV, rekap kategori CSV, ZIP
    activity_service.py        # activity log, label & status aktivitas, riwayat batch
    document_limits.py         # batas ukuran & jumlah file, format waktu/ukuran
  ui/
    theme.py                   # palet terang/gelap
    styles.py                  # CSS
    components.py              # judul, kartu, pipeline, kesimpulan
    charts.py                  # grafik Altair
    results.py                 # tampilan hasil batch (dipakai 3 halaman)
  pages/                       # dashboard, encrypt, decrypt, key, activity, about
tests/                         # 87 tes otomatis (semua lulus)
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
2. **Enkripsi**: unggah campuran per kategori, misalnya 10 dokumen (PDF, DOCX,
   XLSX, PPTX, TXT), 10 foto (JPG, PNG), 10 musik (MP3, WAV), dan 10 video (MP4)
   dengan ukuran beragam. Untuk menunjukkan penanganan error, tambahkan juga:
   - satu file di atas 10 MB,
   - satu foto ke-11,
   - satu file ZIP.

   Tunjukkan kartu kuota per kategori, tabel antrian (status, waktu upload,
   perkiraan ukuran .rsadoc), dan panel **Kenapa ditolak?** / **Yang bisa dilakukan**.
3. Klik **Enkripsi 40 file**, lalu tunjukkan hasilnya: kartu statistik,
   **Rekap per kategori** (tabel + grafik), **Kesimpulan**, bagian **File yang
   ditolak**, lalu pilihan **Tampilkan kategori** dan tab **Waktu per tahap**.
4. Klik **Unduh semua (ZIP)**. Buka laporan PDF-nya: halaman depan, rekap per
   kategori, detail per kategori dengan subtotal, dan penjelasan istilah.
5. **Dekripsi**: ekstrak ZIP, unggah file .rsadoc dari folder `hasil/<Kategori>/`,
   isi password, klik **Dekripsi N paket**.
6. Tunjukkan **Rekap per kategori**, **Kesimpulan**, dan tab **Verifikasi
   integritas** (SHA-256 identik).
7. *(Opsional)* Buka satu file .rsadoc dengan Notepad, ubah satu huruf pada
   `original_filename`, lalu dekripsi lagi: aplikasi menolaknya. Ini bukti AAD bekerja.
8. **Riwayat & Laporan**: buka batch sebelumnya dan unduh ulang laporannya.
   Kartu **File ditolak** dan filter status **Ditolak** menampilkan file yang ditolak.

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
| 15 Des 2026 | Revisi dosen tahap 2: maks. 10 file per kategori (hingga 40 file per batch) dengan kartu kuota, rekap per kategori di aplikasi, PDF, dan CSV, laporan PDF diperjelas (halaman depan, cara membaca, catatan per kategori, subtotal, penjelasan istilah), file yang melanggar batas ditolak beserta alasan dan arahannya, activity log mencatat file ditolak, tes menjadi 87 |
| 15 Des 2026 | Tampilan terang sebagai bawaan dengan pilihan Terang/Gelap di sidebar, halaman RSA Key dirombak (kartu per key, dialog konfirmasi), tombol dan label dirapikan, tombol Kosongkan daftar, grafik lebih terbaca |
| 14 Des 2026 | Revisi dosen: batch 10 file, analisis waktu per tahap, kesimpulan dekripsi, ekspor PDF/CSV/ZIP, UI baru, format .rsadoc v2 (AAD + SHA-256), perbaikan bug migrasi key & isolasi tes |
| 8 Des 2026 | Laporan hasil batch awal, update halaman About |
| 7 Des 2026 | Waktu enkripsi & dekripsi |
