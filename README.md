# 🔐 RSA Digital Document Security

Aplikasi web untuk **mengamankan dokumen digital** dengan *hybrid encryption*:
isi file dienkripsi memakai **AES-256-GCM**, lalu kunci AES-nya dikunci memakai
**RSA-2048 (OAEP-SHA256)**. Dibuat dengan Python dan Streamlit sebagai tugas mata
kuliah **Kriptografi**.

**Penyusun:** Ilham Firmansyah · NIM 20240801102

---

## Daftar isi

1. [Apa aplikasi ini?](#1-apa-aplikasi-ini)
2. [Fitur](#2-fitur)
3. [Materi: dasar kriptografi](#3-materi-dasar-kriptografi)
4. [Materi: RSA](#4-materi-rsa)
5. [Materi: AES-256-GCM, SHA-256, dan hybrid encryption](#5-materi-aes-256-gcm-sha-256-dan-hybrid-encryption)
6. [Cara kerja aplikasi](#6-cara-kerja-aplikasi)
7. [Cara clone dan menjalankan](#7-cara-clone-dan-menjalankan)
8. [Cara memakai](#8-cara-memakai)
9. [Struktur proyek](#9-struktur-proyek)
10. [Tes otomatis](#10-tes-otomatis)
11. [Masalah yang sering muncul](#11-masalah-yang-sering-muncul)
12. [Batasan dan catatan keamanan](#12-batasan-dan-catatan-keamanan)

---

## 1. Apa aplikasi ini?

Bayangkan kamu ingin menyimpan atau mengirim dokumen rahasia (laporan, foto,
rekaman, video). Aplikasi ini mengubah dokumen tersebut menjadi paket
terenkripsi berekstensi **`.rsadoc`**. Tanpa Private Key dan password yang
benar, isinya tidak bisa dibaca.

Aplikasi ini juga bisa dipakai untuk **belajar**: setiap tahap kriptografi
diukur waktunya, ditampilkan dalam tabel dan grafik, lalu bisa diekspor sebagai
laporan.

## 2. Fitur

| Fitur | Keterangan |
|---|---|
| Enkripsi & dekripsi batch | Maks. **10 file per kategori** (Dokumen, Gambar, Audio, Video), jadi hingga **40 file** sekaligus; format dan ukuran boleh dicampur |
| Banyak format | Dokumen, gambar, audio, dan video (maks. **10 MB** per file, **15 MB** per paket `.rsadoc`) |
| Penanganan file ditolak | File yang melanggar batas tidak diproses. Aplikasi menampilkan alasannya, **kenapa ditolak**, dan **apa yang bisa dilakukan**; file lain tetap diproses |
| Analisis per file | Waktu upload, jam mulai/selesai, ukuran sebelum dan sesudah, durasi tiap tahap |
| Rekap per kategori | Jumlah file (berhasil, gagal, ditolak), ukuran, total dan rata-rata waktu, throughput, dan tahap terberat tiap kategori |
| Kesimpulan otomatis | Ringkasan hasil, perbandingan antar kategori, tahap paling berat, file tercepat dan terlama |
| Verifikasi integritas | Tag AES-GCM dan pencocokan hash SHA-256 |
| Ekspor laporan | **PDF** berisi rekap dan penjelasan, **CSV** per file dan per kategori, **ZIP** (laporan + file hasil per kategori) |
| Multi RSA Key | Buat, jadikan aktif, arsipkan, pulihkan, dan hapus key |
| Riwayat | Activity log dan laporan batch lama yang bisa diunduh ulang |

**Format yang didukung**

| Kategori | Ekstensi |
|---|---|
| Dokumen | `.txt` `.pdf` `.doc` `.docx` `.xls` `.xlsx` `.ppt` `.pptx` `.csv` `.rtf` |
| Gambar | `.png` `.jpg` `.jpeg` `.bmp` `.webp` `.gif` |
| Audio | `.mp3` `.wav` `.ogg` `.m4a` `.flac` |
| Video | `.mp4` `.mov` `.avi` `.mkv` `.webm` |

**Batas upload dan file yang ditolak**

Aplikasi memeriksa setiap file sebelum diproses. File yang melanggar batas
ditandai **⛔ Ditolak** di daftar antrian, tidak dibaca sama sekali, dan tetap
tercatat di laporan beserta alasannya.

| Kenapa ditolak | Yang bisa dilakukan |
|---|---|
| Lebih dari 10 MB | Kecilkan atau pecah file (kompres PDF, turunkan resolusi gambar/video, ubah audio ke MP3), lalu unggah ulang |
| Kuota kategori penuh (sudah 10 file) | Proses batch ini dulu, lalu unggah sisanya sebagai batch berikutnya |
| Format tidak didukung | Ubah ke format di tabel atas (misalnya HEIC ke JPG); file ZIP/RAR diekstrak dulu |
| File `.rsadoc` di halaman Enkripsi | Paket sudah terenkripsi; buka lewat halaman Dekripsi |
| Bukan `.rsadoc` di halaman Dekripsi | Unggah file `.rsadoc` dari folder `hasil/` di ZIP enkripsi |
| Paket lebih dari 15 MB | Paket bukan berasal dari aplikasi ini atau isinya sudah diubah |

File yang ditolak karena format atau ukuran **tidak memakai kuota** kategorinya.
Saat dekripsi, kuota dihitung dari kategori dokumen asli di dalam paket.

---

## 3. Materi: dasar kriptografi

**Kriptografi** adalah ilmu untuk menjaga keamanan informasi.

| Istilah | Arti |
|---|---|
| *Plaintext* | Data asli yang masih bisa dibaca |
| *Ciphertext* | Data hasil enkripsi yang tampak acak |
| Enkripsi | Mengubah plaintext menjadi ciphertext |
| Dekripsi | Mengembalikan ciphertext menjadi plaintext |
| Kunci (*key*) | Rahasia yang menentukan hasil enkripsi dan dekripsi |

**Tujuan keamanan**

- **Kerahasiaan:** hanya pihak yang berhak yang bisa membaca.
- **Integritas:** perubahan data bisa diketahui.
- **Autentikasi:** asal data atau identitas pihak bisa dipastikan.
- **Non-repudiation:** pengirim tidak bisa menyangkal (perlu tanda tangan digital).

**Simetris vs asimetris**

| | Simetris (mis. AES) | Asimetris (mis. RSA) |
|---|---|---|
| Kunci | Satu kunci untuk enkripsi dan dekripsi | Sepasang: **Public Key** dan **Private Key** |
| Kecepatan | Sangat cepat | Jauh lebih lambat |
| Ukuran data | Cocok untuk file besar | Hanya data kecil |
| Masalah utama | Bagaimana membagikan kunci dengan aman? | Lambat dan terbatas ukurannya |

---

## 4. Materi: RSA

**RSA** adalah algoritma kriptografi **asimetris** yang dipublikasikan tahun
1977 oleh **R**ivest, **S**hamir, dan **A**dleman.

Analoginya seperti gembok: **Public Key** adalah gembok terbuka yang boleh
dibagikan ke siapa saja, sedangkan **Private Key** adalah anak kuncinya yang
hanya dipegang pemilik. Siapa pun bisa mengunci pesan, tetapi hanya pemilik
yang bisa membukanya.

### 4.1 Pembangkitan kunci

1. Pilih dua bilangan prima besar `p` dan `q`.
2. Hitung modulus `n = p × q`.
3. Hitung `φ(n) = (p − 1)(q − 1)`.
4. Pilih `e` yang relatif prima terhadap `φ(n)` (umumnya `65537`).
5. Hitung `d`, yaitu invers dari `e`: `(e × d) mod φ(n) = 1`.

- **Public Key** = `(e, n)`
- **Private Key** = `(d, n)`

### 4.2 Enkripsi dan dekripsi

```
Enkripsi:   c = m^e mod n
Dekripsi:   m = c^d mod n
```

### 4.3 Contoh dengan angka kecil

> Hanya untuk belajar. Angka sekecil ini bisa dipecahkan dalam sekejap.

```
p = 61, q = 53
n = 61 × 53              = 3233
φ(n) = 60 × 52           = 3120
e = 17
d = 2753                 karena (17 × 2753) mod 3120 = 1

Public Key  = (17, 3233)
Private Key = (2753, 3233)

Pesan m = 65   (kode ASCII huruf "A")
Enkripsi:  c = 65^17   mod 3233 = 2790
Dekripsi:  m = 2790^2753 mod 3233 = 65   → kembali menjadi "A"
```

### 4.4 Mengapa RSA aman?

Mengalikan dua prima besar itu mudah, tetapi **memfaktorkan** hasilnya kembali
menjadi `p` dan `q` sangat sulit. Tanpa `p` dan `q`, penyerang tidak bisa
menghitung `d`. Aplikasi ini memakai modulus **2048 bit**.

Komputer kuantum berskala besar dengan algoritma Shor secara teori dapat
memecahkan RSA, sehingga dunia sedang menyiapkan *post-quantum cryptography*.

### 4.5 Padding OAEP

Rumus RSA "polos" (*textbook RSA*) **tidak aman**: pesan yang sama selalu
menghasilkan ciphertext yang sama dan bisa dimanipulasi. Karena itu aplikasi
ini memakai **OAEP** (*Optimal Asymmetric Encryption Padding*) dengan SHA-256,
yang menambahkan unsur acak sebelum enkripsi.

### 4.6 Keterbatasan RSA

Dengan RSA-2048 dan OAEP-SHA256, data yang bisa dienkripsi sekali proses hanya:

```
256 byte − (2 × 32 byte) − 2 = 190 byte
```

Jadi RSA tidak cocok untuk mengenkripsi file secara langsung. Solusinya adalah
*hybrid encryption* (bagian berikutnya).

---

## 5. Materi: AES-256-GCM, SHA-256, dan hybrid encryption

### AES-256-GCM

**AES** (*Advanced Encryption Standard*) adalah algoritma **simetris** berbasis
blok 128 bit. Angka **256** adalah panjang kuncinya.

**GCM** (*Galois/Counter Mode*) memberi dua hal sekaligus:

- **kerahasiaan**, karena data dienkripsi;
- **integritas**, karena dihasilkan *authentication tag*. Jika data diubah
  sedikit saja, dekripsi ditolak.

Istilah pendukung:

- **Nonce:** angka acak 96 bit yang tidak boleh dipakai ulang dengan kunci yang sama.
- **AAD** (*Additional Authenticated Data*): data yang tidak dienkripsi tetapi
  ikut dilindungi integritasnya. Di aplikasi ini isinya *header* paket (nama
  file, ukuran, key ID, waktu enkripsi).

### SHA-256

Fungsi **hash** satu arah yang menghasilkan "sidik jari" 256 bit dari sebuah
data. Berubah 1 bit saja, hasilnya berubah total. Aplikasi membandingkan hash
dokumen asli dengan hash hasil dekripsi.

### Hybrid encryption

Menggabungkan kelebihan keduanya:

1. **AES** mengenkripsi file (cepat, ukuran bebas).
2. **RSA** mengenkripsi **kunci AES** yang hanya 32 byte (aman untuk dibagikan).

Pendekatan ini juga dipakai secara luas, misalnya pada email terenkripsi (PGP).

> **Catatan:** aplikasi ini melakukan **enkripsi**, bukan **tanda tangan
> digital**. Integritas paket bisa dicek, tetapi siapa pembuat paket tidak bisa
> dibuktikan (tidak ada non-repudiation).

---

## 6. Cara kerja aplikasi

### Enkripsi

```mermaid
flowchart TD
    A[Dokumen asli] --> B[Hitung SHA-256]
    A --> C[Enkripsi AES-256-GCM]
    D[AES key acak 256 bit] --> C
    D --> E[Enkripsi AES key dengan RSA Public Key]
    B --> F[Hash disimpan terenkripsi]
    C --> G[Paket .rsadoc]
    E --> G
    F --> G
```

### Dekripsi

```mermaid
flowchart TD
    A[Paket .rsadoc] --> B[Baca header dan komponen]
    C[Password] --> D[Buka RSA Private Key]
    B --> E[Buka AES key dengan RSA-OAEP]
    D --> E
    E --> F[Dekripsi AES-256-GCM dan cek tag]
    F --> G[Bandingkan SHA-256]
    G --> H[Dokumen asli kembali]
```

### Isi paket `.rsadoc`

Paket berbentuk JSON; data biner disimpan sebagai Base64.

| Field | Isi |
|---|---|
| `format`, `version`, `package_id` | Identitas paket |
| `algorithm`, `key_encryption` | `AES-256-GCM` dan `RSA-OAEP-SHA256` |
| `key_id` | RSA Key yang dipakai |
| `original_filename`, `original_size_bytes`, `file_category`, `encrypted_at` | Keterangan dokumen |
| `encrypted_aes_key` | Kunci AES yang dikunci RSA |
| `nonce`, `ciphertext`, `authentication_tag` | Hasil enkripsi AES-GCM |
| `metadata_nonce`, `encrypted_metadata` | Hash SHA-256 dalam bentuk terenkripsi |

Karena Base64, ukuran paket sekitar **33% lebih besar** dari file asli.

---

## 7. Cara clone dan menjalankan

### Yang perlu disiapkan

- **Python 3.12 atau lebih baru** ([python.org](https://www.python.org/downloads/)).
  Di Windows, centang **Add Python to PATH** saat instalasi.
- **Git** ([git-scm.com](https://git-scm.com/downloads))

Cek versinya:

```bash
python --version
git --version
```

### Langkah 1: clone repository

```bash
git clone https://github.com/illhammf/rsa-digital-document-security.git
cd rsa-digital-document-security
```

> Tidak punya Git? Buka halaman repo di GitHub, klik **Code → Download ZIP**,
> ekstrak, lalu buka terminal di folder hasil ekstrak.

### Langkah 2: buat virtual environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows (Command Prompt)**

```bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Langkah 3: pasang dependensi

```bash
pip install -r requirements.txt
```

### Langkah 4: jalankan

```bash
streamlit run app.py
```

Browser akan membuka `http://localhost:8501`. Hentikan aplikasi dengan
`Ctrl + C` di terminal.

### Mengambil pembaruan

```bash
git pull
pip install -r requirements.txt
```

---

## 8. Cara memakai

> Hasil clone **belum punya RSA Key** (key tidak ikut di GitHub). Buat dulu di
> langkah 1.

1. **RSA Key:** isi password (minimal 8 karakter) dua kali, lalu klik
   **Buat RSA Key**. Simpan password baik-baik karena **tidak bisa dipulihkan**.
2. **Enkripsi:** pilih key, lalu unggah file. Boleh campur, misalnya 10 dokumen,
   10 foto, 10 musik, dan 10 video sekaligus. Cek daftar antrian dan kartu kuota
   per kategori; file bertanda **⛔ Ditolak** sudah disertai alasan dan
   arahannya. Klik **Enkripsi N file**.
3. Klik **Unduh semua (ZIP)**. Isinya laporan PDF, data CSV, rekap per kategori
   (`rekap_kategori_*.csv`), dan folder `hasil/<Kategori>/` berisi file `.rsadoc`.
4. **Dekripsi:** ekstrak ZIP, unggah file `.rsadoc`, isi password key, klik
   **Dekripsi N paket**.
5. Baca **Rekap per kategori**, **Kesimpulan**, dan tab **Verifikasi integritas**,
   lalu unduh laporannya. Pilihan **Tampilkan kategori** di bagian rincian
   menyaring tabel per kategori.
6. **Riwayat & Laporan:** buka riwayat batch dan unduh ulang laporan.

**Isi laporan PDF**

| Bagian | Isi |
|---|---|
| Halaman depan | Status batch, angka utama, dan cara membaca laporan |
| Rekap per kategori | Tabel dan grafik per kategori, catatan singkat tiap kategori, baris Total |
| Rekap per format | Jumlah file dan waktu untuk tiap format (PDF, JPG, MP4, ...) |
| Detail per file | Dikelompokkan per kategori, lengkap dengan subtotal |
| Rincian waktu per tahap | Grafik dan tabel tahap kriptografi untuk tiap kategori |
| Verifikasi integritas | Hasil cek tag AES-GCM dan hash SHA-256 (khusus dekripsi) |
| File yang ditolak atau gagal | Alasan, kenapa ditolak, dan yang bisa dilakukan |
| Kesimpulan dan penjelasan istilah | Temuan utama dan arti istilah yang dipakai |

**Tema terang/gelap:** pilih **Terang** atau **Gelap** di bagian **Tampilan** pada
sidebar. Bawaannya terang. Pilihan berlaku untuk seluruh aplikasi yang sedang
berjalan dan kembali terang saat aplikasi dijalankan ulang.

**Coba buktikan integritasnya:** buka sebuah `.rsadoc` dengan teks editor, ubah
satu huruf pada `original_filename`, lalu dekripsi. Aplikasi akan menolaknya.

---

## 9. Struktur proyek

```
rsa-digital-document-security/
├── app.py                      # titik masuk aplikasi
├── requirements.txt            # daftar dependensi
├── assets/                     # logo
├── .streamlit/config.toml      # tema dan batas upload
├── src/
│   ├── aes_manager.py          # AES-256-GCM
│   ├── rsa_manager.py          # contoh RSA untuk teks pendek
│   ├── package_format.py       # format paket .rsadoc
│   ├── encryption_service.py   # proses enkripsi
│   ├── decryption_service.py   # proses dekripsi dan verifikasi
│   ├── key_manager.py          # pengelolaan RSA Key
│   ├── file_manager.py         # format dan kategori file
│   ├── navigation.py           # daftar halaman
│   ├── services/               # aturan upload, batch, analisis, laporan, activity log
│   ├── ui/                     # tema, komponen, grafik, tampilan hasil
│   └── pages/                  # halaman aplikasi
├── tests/                      # tes otomatis
└── docs/KEMAJUAN_TUGAS.md      # catatan revisi dan kemajuan
```

Folder `keys/` dan `storage/` terisi saat aplikasi dipakai dan **tidak**
diunggah ke GitHub.

**Teknologi:** Python, Streamlit, `cryptography`, Altair, pandas, ReportLab, pytest.

---

## 10. Tes otomatis

```bash
python -m pytest -q
```

Tes mencakup enkripsi/dekripsi, deteksi manipulasi paket, pengelolaan key,
proses batch, kuota per kategori dan penolakan file, rekap per kategori, serta
pembuatan laporan PDF/CSV/ZIP. Semua tes memakai folder sementara, jadi key dan
log asli tidak tersentuh.

---

## 11. Masalah yang sering muncul

| Masalah | Solusi |
|---|---|
| PowerShell menolak `Activate.ps1` | Jalankan `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, lalu aktifkan lagi |
| `python` tidak dikenali | Pasang ulang Python dengan opsi **Add to PATH**, atau coba `py` |
| `pip install` gagal pada `numpy` | Versi Python terlalu lama; gunakan 3.12 ke atas |
| `streamlit` tidak dikenali | Aktifkan virtual environment, atau jalankan `python -m streamlit run app.py` |
| Port 8501 sudah dipakai | `streamlit run app.py --server.port 8502` |
| "RSA Key tidak tersedia" saat dekripsi | Paket dibuat dengan key lain (misalnya di komputer lain) |
| "Verifikasi tag AES-GCM gagal" | Isi atau keterangan paket sudah berubah atau rusak |
| File bertanda **⛔ Ditolak** | Buka bagian **File yang ditolak**; alasan dan langkah perbaikannya tertulis di sana. Lihat juga tabel batas upload di [bagian 2](#2-fitur) |
| Ingin memproses lebih dari 10 file satu kategori | Proses 10 file dulu, klik **Kosongkan daftar**, lalu unggah sisanya sebagai batch berikutnya |

---

## 12. Batasan dan catatan keamanan

- Aplikasi ini untuk **pembelajaran** dan pemakaian lokal, belum diaudit untuk produksi.
- **Tidak ada login.** Untuk membatasi akses hanya dari komputer sendiri, jalankan
  `streamlit run app.py --server.address localhost`.
- Jangan pernah mengunggah folder `keys/` atau file `.pem` ke GitHub.
- Jika Private Key atau passwordnya hilang, dokumen terenkripsi **tidak bisa dibuka lagi**.
- Kunci disimpan lokal; backup menjadi tanggung jawab pengguna.
- Maksimal 10 file per kategori (40 file per batch), 10 MB per dokumen, 15 MB
  per paket `.rsadoc`. Batas upload Streamlit di `.streamlit/config.toml`
  sengaja dibuat 200 MB supaya file yang terlalu besar tetap sampai ke aplikasi
  dan bisa dijelaskan alasan penolakannya.
- File diproses di memori, sehingga belum cocok untuk file sangat besar.
- Belum ada tanda tangan digital.
