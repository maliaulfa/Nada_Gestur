"""Pengenalan gestur dari 21 titik tangan (landmark), plus data gestur buatan sendiri (KNN)."""
import csv
import math
import os
import threading

import numpy as np

# id gestur -> (keterangan, jari terbuka [jempol, telunjuk, tengah, manis, kelingking], derajat nada)
GESTUR = {
    "J1":     ("1 jari",                 (0, 1, 0, 0, 0), 0),
    "J2":     ("2 jari",                 (0, 1, 1, 0, 0), 1),
    "J3":     ("3 jari",                 (0, 1, 1, 1, 0), 2),
    "J4":     ("4 jari",                 (0, 1, 1, 1, 1), 3),
    "J5":     ("5 jari",                 (1, 1, 1, 1, 1), 4),
    "TK":     ("telunjuk + kelingking",  (0, 1, 0, 0, 1), 5),
    "JTK":    ("jempol+telunjuk+kelingking", (1, 1, 0, 0, 1), 6),
    "JEMPOL": ("jempol saja",            (1, 0, 0, 0, 0), 7),
    "KEPAL":  ("kepal (diam)",           (0, 0, 0, 0, 0), None),
}


def _sudut(a, b, c):
    """Sudut (derajat) di titik b antara garis b-a dan b-c."""
    u, v = a - b, c - b
    n = np.linalg.norm(u) * np.linalg.norm(v)
    if n < 1e-9:
        return 0.0
    return math.degrees(math.acos(float(np.clip(np.dot(u, v) / n, -1.0, 1.0))))


def jari_terbuka(p):
    """p: array (21, 3). Kembalikan tuple 5 angka 0/1."""
    jarak = lambda i, j: float(np.linalg.norm(p[i] - p[j]))
    telapak = jarak(0, 9) or 1e-6
    jempol = (_sudut(p[2], p[3], p[4]) > 145
              and jarak(4, 17) > jarak(3, 17) * 1.05
              and jarak(4, 5) > telapak * 0.55)
    hasil = [int(jempol)]
    for mcp, pip, dip, ujung in ((5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)):
        lurus = _sudut(p[mcp], p[pip], p[dip]) > 140 and jarak(0, ujung) > jarak(0, pip) * 1.12
        hasil.append(int(lurus))
    return tuple(hasil)


def klasifikasi_aturan(jari):
    for nama, (_, pola, _) in GESTUR.items():
        if tuple(jari) == pola:
            return nama
    return None


def kemiringan(titik_px):
    """Kemiringan tangan terhadap garis tegak, dari pergelangan (0) ke pangkal jari tengah (9)."""
    dx = titik_px[9][0] - titik_px[0][0]
    dy = titik_px[9][1] - titik_px[0][1]
    return math.degrees(math.atan2(dx, -dy))


def ciri(p):
    """Normalisasi 21 titik: geser ke pergelangan, putar agar tegak, samakan skala."""
    q = np.asarray(p, dtype=np.float64) - np.asarray(p[0], dtype=np.float64)
    sudut = math.atan2(q[9][0], -q[9][1])
    c, s = math.cos(-sudut), math.sin(-sudut)
    x = q[:, 0] * c - q[:, 1] * s
    y = q[:, 0] * s + q[:, 1] * c
    q = np.stack([x, y, q[:, 2]], axis=1)
    skala = np.linalg.norm(q[9]) or 1e-6
    return (q / skala).flatten()


class DataGestur:
    """Simpan contoh gestur ke CSV dan klasifikasikan dengan K-Nearest Neighbors."""

    MIN_SAMPEL = 20
    AMBANG_JARAK = 1.0

    def __init__(self, berkas):
        self.berkas = berkas
        self.kunci = threading.Lock()
        self.label = []
        self.vektor = []
        self._matriks = None
        self.muat()

    def muat(self):
        if not os.path.exists(self.berkas):
            return
        try:
            with open(self.berkas, newline="", encoding="utf-8") as f:
                for baris in csv.reader(f):
                    # baris rusak dilewati, aplikasi tetap berjalan
                    if len(baris) != 64 or baris[0] not in GESTUR:
                        continue
                    try:
                        v = np.array([float(x) for x in baris[1:]])
                    except ValueError:
                        continue
                    self.label.append(baris[0])
                    self.vektor.append(v)
        except (OSError, UnicodeError, csv.Error) as e:
            print("Data gestur tidak bisa dibaca:", e)

    def tambah(self, label, vektor):
        with self.kunci:
            self.label.append(label)
            self.vektor.append(vektor)
            self._matriks = None
            os.makedirs(os.path.dirname(self.berkas) or ".", exist_ok=True)
            with open(self.berkas, "a", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow([label] + [f"{x:.5f}" for x in vektor])

    def hapus(self, label=None):
        with self.kunci:
            sisa = [(l, v) for l, v in zip(self.label, self.vektor) if label and l != label]
            self.label = [l for l, _ in sisa]
            self.vektor = [v for _, v in sisa]
            self._matriks = None
            os.makedirs(os.path.dirname(self.berkas) or ".", exist_ok=True)
            with open(self.berkas, "w", newline="", encoding="utf-8") as f:
                tulis = csv.writer(f)
                for l, v in sisa:
                    tulis.writerow([l] + [f"{x:.5f}" for x in v])

    def jumlah(self):
        with self.kunci:
            return {nama: self.label.count(nama) for nama in GESTUR}

    def tebak(self, vektor, k=5):
        """Kembalikan label, atau None jika data belum cukup / gestur tidak mirip data mana pun."""
        with self.kunci:
            if len(self.label) < self.MIN_SAMPEL:
                return None
            if self._matriks is None:
                self._matriks = np.vstack(self.vektor)
            jarak = np.linalg.norm(self._matriks - vektor, axis=1)
            dekat = [i for i in np.argsort(jarak)[:k] if jarak[i] < self.AMBANG_JARAK]
            if len(dekat) < 3:
                return None
            suara = [self.label[i] for i in dekat]
            return max(set(suara), key=suara.count)


class Penstabil:
    """Nilai baru diterima setelah muncul berturut-turut beberapa frame (anti kedip)."""

    def __init__(self, butuh=4):
        self.butuh = butuh
        self.nilai = None
        self._calon = None
        self._hitung = 0

    def perbarui(self, baru):
        if baru == self._calon:
            self._hitung += 1
        else:
            self._calon, self._hitung = baru, 1
        if self._hitung >= self.butuh:
            self.nilai = baru
        return self.nilai
