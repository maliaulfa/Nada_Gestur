"""Pengolahan citra: batas resolusi, analisis cahaya, perbaikan citra, panel tahapan."""
import cv2
import numpy as np

PILIHAN_LEBAR = (320, 480, 640, 960)
BATAS_GELAP = 60        # rata-rata kecerahan di bawah ini: peringatan cahaya kurang
BATAS_PERBAIKAN = 90    # di bawah ini perbaikan otomatis mulai bekerja
BATAS_TERANG = 200      # di atas ini: peringatan terlalu terang
BATAS_KONTRAS = 30      # simpangan baku di bawah ini: peringatan kontras rendah


def batasi_resolusi(citra, lebar_maks):
    """Perkecil citra jika lebarnya melebihi batas (rasio aspek tetap)."""
    tinggi, lebar = citra.shape[:2]
    if lebar <= lebar_maks:
        return citra
    skala = lebar_maks / lebar
    return cv2.resize(citra, (lebar_maks, int(round(tinggi * skala))), interpolation=cv2.INTER_AREA)


def analisis_cahaya(citra):
    """Kembalikan (kecerahan rata-rata, kontras = simpangan baku) dari citra grayscale."""
    abu = cv2.cvtColor(citra, cv2.COLOR_BGR2GRAY)
    rata, simpangan = cv2.meanStdDev(abu)
    return float(rata[0][0]), float(simpangan[0][0])


def atur_kecerahan_kontras(citra, kecerahan=0, kontras=1.0):
    """keluaran = kontras * (masukan - 128) + 128 + kecerahan"""
    if kecerahan == 0 and abs(kontras - 1.0) < 1e-3:
        return citra
    x = np.arange(256, dtype=np.float32)
    tabel = np.clip(kontras * (x - 128) + 128 + kecerahan, 0, 255).astype(np.uint8)
    return cv2.LUT(citra, tabel)


def koreksi_gamma(citra, gamma):
    """keluaran = 255 * (masukan / 255) ^ gamma ; gamma < 1 mencerahkan."""
    x = np.arange(256, dtype=np.float32) / 255.0
    tabel = np.clip(np.power(x, gamma) * 255.0, 0, 255).astype(np.uint8)
    return cv2.LUT(citra, tabel)


def gamma_otomatis(rata, target=115.0):
    """Cari gamma agar kecerahan rata-rata mendekati target."""
    rata = min(max(rata, 5.0), 250.0)
    gamma = np.log(target / 255.0) / np.log(rata / 255.0)
    return float(np.clip(gamma, 0.4, 1.0))


def clahe_warna(citra, batas=2.0):
    """CLAHE (ekualisasi histogram adaptif) hanya pada kanal terang L dari ruang warna LAB."""
    l, a, b = cv2.split(cv2.cvtColor(citra, cv2.COLOR_BGR2LAB))
    l = cv2.createCLAHE(clipLimit=batas, tileGridSize=(8, 8)).apply(l)
    return cv2.cvtColor(cv2.merge((l, a, b)), cv2.COLOR_LAB2BGR)


def perbaiki_otomatis(citra, rata, kontras):
    """Kembalikan (citra hasil, daftar metode yang dipakai)."""
    metode = []
    hasil = citra
    if rata < BATAS_PERBAIKAN:
        g = gamma_otomatis(rata)
        hasil = koreksi_gamma(hasil, g)
        metode.append(f"Gamma {g:.2f}")
    if rata < BATAS_PERBAIKAN or kontras < BATAS_KONTRAS + 8:
        hasil = clahe_warna(hasil)
        metode.append("CLAHE")
    return hasil, metode


def daftar_peringatan(rata, kontras):
    pesan = []
    if rata < BATAS_GELAP:
        pesan.append("Cahaya kurang. Tambah penerangan atau menghadap ke sumber cahaya.")
    elif rata > BATAS_TERANG:
        pesan.append("Cahaya terlalu terang. Kurangi lampu atau turunkan kecerahan.")
    if kontras < BATAS_KONTRAS and rata >= BATAS_GELAP:
        pesan.append("Kontras rendah. Naikkan kontras di menu Pengaturan.")
    return pesan


def segmentasi_kulit(citra):
    """Segmentasi kulit sederhana di ruang warna YCrCb + operasi morfologi."""
    ycrcb = cv2.cvtColor(citra, cv2.COLOR_BGR2YCrCb)
    mask = cv2.inRange(ycrcb, (0, 135, 85), (255, 180, 135))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)


def gambar_histogram(abu, lebar, tinggi):
    kanvas = np.full((tinggi, lebar, 3), 22, np.uint8)
    hist = cv2.calcHist([abu], [0], None, [256], [0, 256]).flatten()
    hist = hist / max(hist.max(), 1)
    titik = np.array([[int(i * (lebar - 1) / 255), int(tinggi - 4 - v * (tinggi - 34))]
                      for i, v in enumerate(hist)], np.int32)
    cv2.polylines(kanvas, [titik], False, (216, 240, 79), 1, cv2.LINE_AA)
    return kanvas


def _beri_judul(ubin, judul):
    cv2.rectangle(ubin, (0, 0), (ubin.shape[1], 22), (0, 0, 0), -1)
    cv2.putText(ubin, judul, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    return ubin


def panel_tahapan(asli, hasil, lebar_ubin=320):
    """Susun 6 tahap pengolahan citra dalam grid 2 kolom x 3 baris."""
    tinggi = int(asli.shape[0] * lebar_ubin / asli.shape[1])
    a = cv2.resize(asli, (lebar_ubin, tinggi), interpolation=cv2.INTER_AREA)
    h = cv2.resize(hasil, (lebar_ubin, tinggi), interpolation=cv2.INTER_AREA)
    abu = cv2.cvtColor(h, cv2.COLOR_BGR2GRAY)
    tepi = cv2.Canny(cv2.GaussianBlur(abu, (5, 5), 0), 50, 120)
    ubin = [
        (a, "1. Citra asli"),
        (h, "2. Hasil perbaikan"),
        (cv2.cvtColor(abu, cv2.COLOR_GRAY2BGR), "3. Grayscale"),
        (gambar_histogram(abu, lebar_ubin, tinggi), "4. Histogram kecerahan"),
        (cv2.cvtColor(segmentasi_kulit(h), cv2.COLOR_GRAY2BGR), "5. Segmentasi kulit (YCrCb)"),
        (cv2.cvtColor(tepi, cv2.COLOR_GRAY2BGR), "6. Deteksi tepi (Canny)"),
    ]
    gambar = [_beri_judul(g.copy(), j) for g, j in ubin]
    return np.vstack([np.hstack(gambar[i:i + 2]) for i in range(0, 6, 2)])
