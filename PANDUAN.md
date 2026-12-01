# Nada Gestur: deteksi tangan, pengolahan citra, dan alat musik virtual

Python (Flask + OpenCV + MediaPipe) untuk kamera dan pengolahan citra, browser untuk tampilan dan suara.

## A. Langkah menjalankan (sekitar 15-20 menit)

### Langkah 1. Siapkan aplikasi
1. Pasang **Python 3.12 (64-bit)** dari python.org. Di Windows, centang **Add python.exe to PATH**.
2. Pasang **Visual Studio Code**, lalu pasang ekstensi **Python** (buatan Microsoft).
3. Siapkan browser Chrome atau Edge, dan webcam.

### Langkah 2. Buka proyek
1. Ekstrak `nada_gestur.zip`.
2. Di VS Code: **File > Open Folder** lalu pilih folder `nada_gestur` (folder yang berisi `app.py`).
3. Buka terminal: **Terminal > New Terminal**. Di Windows, pilih jenis **Command Prompt** (tanda panah di samping tombol +).

### Langkah 3. Buat lingkungan virtual
Windows:
```
py -3.12 -m venv .venv
.venv\Scripts\activate
```
macOS / Linux:
```
python3.12 -m venv .venv
source .venv/bin/activate
```
Berhasil jika muncul `(.venv)` di awal baris terminal.
Lalu tekan `Ctrl+Shift+P` > **Python: Select Interpreter** > pilih yang ada tulisan `.venv`.

### Langkah 4. Pasang pustaka (perlu internet)
```
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Langkah 5. Jalankan
```
python app.py
```
- Pertama kali, aplikasi mengunduh model deteksi tangan ke `model/hand_landmarker.task` (perlu internet).
- Browser terbuka di `http://127.0.0.1:5000`. Jika tidak, ketik alamat itu sendiri.
- Klik **Mulai & aktifkan suara**.
- Buka **satu tab saja**. Berhenti: klik terminal lalu `Ctrl+C`.

## B. Daftar gestur (9 gestur)

**Tangan kiri (sisi kiri layar) memilih nada**, kunci awal G mayor:

| No | Gestur | Kode | Akor |
|----|--------|------|------|
| 1 | Telunjuk (1 jari) | J1 | G (I) |
| 2 | Telunjuk + tengah | J2 | Am (ii) |
| 3 | Telunjuk + tengah + manis | J3 | Bm (iii) |
| 4 | 4 jari, jempol dilipat | J4 | C (IV) |
| 5 | 5 jari terbuka | J5 | D (V) |
| 6 | Telunjuk + kelingking | TK | Em (vi) |
| 7 | Jempol + telunjuk + kelingking | JTK | F# dim (vii) |
| 8 | Jempol saja | JEMPOL | G tinggi |
| 9 | Kepal | KEPAL | Diam |

Miringkan tangan kiri lebih dari 40 derajat untuk menukar mayor/minor.

**Tangan kanan (sisi kanan layar)**: jumlah jari memilih gaya (1 akor tahan, 2 arpeggio naik, 3 arpeggio naik-turun, 4 petik berirama, 5 melodi). Naik-turunkan tangan untuk volume. Tanpa tangan kanan, gaya dan volume terakhir tetap dipakai.

## C. Menambahkan data gestur sendiri
Aplikasi sudah bisa mengenali 9 gestur tanpa data. Rekam data jika ada gestur yang sering salah.

1. Buka menu **Data Gestur**. Tampilkan **satu tangan** saja (tangan kiri).
2. Pilih gestur, klik **Rekam 60 sampel**, bentuk gestur selama hitungan 3 detik.
3. Saat merekam, gerakkan tangan pelan: dekat, jauh, sedikit miring.
4. Ulangi untuk gestur lain. Disarankan **9 gestur x 60 sampel = 540 sampel**.
5. Data tersimpan di `data/gestur.csv`. Centang **Pakai data saya (KNN)** untuk memakainya.

Salah rekam? Pilih gestur itu lalu klik **Hapus gestur terpilih**.

## D. Penjelasan pengolahan citra (untuk laporan dan presentasi)

| Urutan | Proses | Fungsi di kode |
|--------|--------|----------------|
| 1 | Akuisisi citra dari webcam | `buka_kamera` (mesin.py) |
| 2 | Pencerminan (flip horizontal) | `Mesin.proses` |
| 3 | Pembatasan resolusi, lebar maks. 640 px (interpolasi area) | `batasi_resolusi` |
| 4 | Analisis cahaya: rata-rata (kecerahan) dan simpangan baku (kontras) grayscale | `analisis_cahaya` |
| 5 | Atur manual: keluaran = kontras x (masukan - 128) + 128 + kecerahan | `atur_kecerahan_kontras` |
| 6 | Koreksi gamma otomatis jika gelap: keluaran = 255 x (masukan/255)^gamma | `koreksi_gamma` |
| 7 | CLAHE pada kanal L ruang warna LAB | `clahe_warna` |
| 8 | Konversi BGR ke RGB, deteksi 21 titik per tangan (MediaPipe) | `DetektorTangan` |
| 9 | Klasifikasi gestur: sudut sendi dan jarak, atau KNN (k=5) | `gestur.py` |

Menu **Pengolahan Citra** menampilkan: citra asli, hasil perbaikan, grayscale, histogram, segmentasi kulit (YCrCb + morfologi), dan tepi Canny.
Catatan: grayscale, histogram, segmentasi kulit, dan Canny hanya untuk **visualisasi**. Deteksi tangan memakai citra hasil perbaikan (langkah 3-7).

Batas peringatan: gelap < 60, terlalu terang > 200, kontras < 30. Perbaikan otomatis mulai di bawah 90. Angka ini bisa diubah di bagian atas `pengolahan.py`.

## E. Penanganan masalah di dalam aplikasi

| Kondisi | Yang ditampilkan |
|---------|------------------|
| Tidak ada tangan | "Tangan tidak terdeteksi", suara berhenti |
| Cahaya kurang | Peringatan + perbaikan gamma dan CLAHE |
| Kamera tidak ada / dipakai aplikasi lain | Layar berisi petunjuk, mencoba lagi otomatis |
| Model belum ada | Peringatan merah, kamera tetap tampil |
| Python dihentikan | "Koneksi ke Python terputus" |
| Lebih dari 2 tangan | Maksimal 2 tangan (10 jari) yang diproses |

## F. Jika ada kendala

- **`pip install` gagal pada mediapipe**: cek `python --version`, gunakan 3.12 64-bit, hapus folder `.venv`, ulangi langkah 3. Mac dengan prosesor Intel kemungkinan tidak didukung versi ini.
- **Model gagal diunduh**: buka alamat berikut di browser, lalu simpan berkasnya ke folder `model` dengan nama `hand_landmarker.task`:
  `https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task`
  Aplikasi akan memuatnya otomatis dalam beberapa detik.
- **PowerShell menolak activate**: pakai terminal Command Prompt.
- **Kamera gelap/hitam atau tidak terbuka**: tutup Zoom/Meet/aplikasi Kamera, izinkan kamera di pengaturan privasi, coba nomor kamera 1.
- **Tidak ada suara**: klik tombol Mulai (atau muat ulang halaman), cek volume komputer, angkat tangan kanan.
- **Tangan kiri dan kanan tertukar**: peran ditentukan oleh posisi di layar. Dengan satu tangan, letakkan di sisi kiri untuk nada. Bisa dibalik di Pengaturan.
- **Gestur sering salah**: hadapkan telapak ke kamera, jarak 40-80 cm, rekam data sendiri.
- **Lambat**: turunkan resolusi ke 480 atau 320, tutup panel Pengolahan Citra.

## G. Naskah video demonstrasi (sekitar 3 menit)

| Waktu | Yang direkam | Yang diucapkan |
|-------|--------------|----------------|
| 0:00 | Tampilan awal | Nama, judul, tujuan: deteksi tangan dan pengolahan citra menjadi alat musik |
| 0:15 | VS Code, struktur berkas, `python app.py` | Python mengolah citra, browser menampilkan hasil dan suara |
| 0:35 | Tanpa tangan | "Aplikasi menampilkan Tangan tidak terdeteksi" |
| 0:45 | Gestur 1 sampai 9 satu per satu | Sebutkan akor tiap gestur |
| 1:20 | Dua tangan, 10 jari | Tunjukkan hitungan 10/10 jari, ganti gaya dan volume |
| 1:45 | Ganti instrumen | Piano, organ, seruling, alat gesek, gitar |
| 2:00 | Menu Pengolahan Citra | Jelaskan 6 tampilan |
| 2:20 | Redupkan lampu | Peringatan cahaya, perbandingan sebelum dan sesudah |
| 2:35 | Pengaturan | Kecerahan, kontras, resolusi |
| 2:45 | Latihan Lagu: pola seperti video | Mainkan I - iii - vi - iii |
| 3:00 | Penutup | Kesimpulan |

**Merekam dengan suara**: Windows tekan `Win+G` (Xbox Game Bar) saat jendela browser aktif, atau pakai OBS Studio. Di Mac pakai OBS Studio dan pastikan audio sistem ikut direkam. Rekam percobaan 10 detik dulu, lalu putar untuk memastikan suaranya masuk.

## H. Struktur berkas
```
nada_gestur/
  app.py            server web (Flask)
  mesin.py          kamera, deteksi tangan, alur pemrosesan
  pengolahan.py     pengolahan citra
  gestur.py         pengenalan jari, gestur, KNN
  musik.py          tangga nada dan akor
  templates/index.html
  static/           style.css, app.js, audio.js
  data/             data gestur rekaman (dibuat saat merekam)
  model/            model deteksi tangan (diunduh otomatis)
  requirements.txt
```
