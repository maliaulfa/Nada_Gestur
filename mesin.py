"""Mesin utama: baca kamera -> olah citra -> deteksi tangan -> kenali gestur.

Berjalan di thread terpisah. Semua kesalahan ditangkap agar web tidak pernah kosong/crash.
"""
import os
import sys
import threading
import time
import urllib.request

import cv2
import numpy as np

import gestur
import musik
import pengolahan

AKAR = os.path.dirname(os.path.abspath(__file__))
BERKAS_MODEL = os.path.join(AKAR, "model", "hand_landmarker.task")
URL_MODEL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/1/hand_landmarker.task")
BERKAS_DATA = os.path.join(AKAR, "data", "gestur.csv")
JUMLAH_SAMPEL = 60

SAMBUNGAN = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10),
             (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17),
             (17, 18), (18, 19), (19, 20)]


def unduh_model():
    """Unduh model deteksi tangan sekali saja. Kembalikan pesan kesalahan atau None."""
    if os.path.exists(BERKAS_MODEL) and os.path.getsize(BERKAS_MODEL) > 1_000_000:
        return None
    os.makedirs(os.path.dirname(BERKAS_MODEL), exist_ok=True)
    sementara = BERKAS_MODEL + ".part"
    try:
        print("Mengunduh model deteksi tangan (sekali saja)...")
        with urllib.request.urlopen(URL_MODEL, timeout=30) as r, open(sementara, "wb") as f:
            f.write(r.read())
        if os.path.getsize(sementara) <= 1_000_000:
            raise OSError("berkas unduhan tidak lengkap")
        os.replace(sementara, BERKAS_MODEL)
        print("Model tersimpan:", BERKAS_MODEL)
        return None
    except Exception as e:  # jaringan / sertifikat / disk
        print("Gagal mengunduh model:", e)
        print("Unduh manual dari:", URL_MODEL)
        print("lalu simpan sebagai:", BERKAS_MODEL)
        return "Model deteksi tangan belum ada. Lihat PANDUAN.md bagian 'Model gagal diunduh'."


class DetektorTangan:
    """Pembungkus MediaPipe Hand Landmarker (maksimal 2 tangan = 10 jari)."""

    def __init__(self, berkas):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self.mp = mp
        with open(berkas, "rb") as f:  # dibaca sebagai byte agar aman untuk path apa pun
            isi = f.read()
        opsi = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=isi),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=2,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.model = vision.HandLandmarker.create_from_options(opsi)
        self._waktu = 0

    def deteksi(self, citra_bgr):
        """Kembalikan daftar tangan: {'px': (21,3) piksel, 'dunia': (21,3) meter}."""
        tinggi, lebar = citra_bgr.shape[:2]
        rgb = cv2.cvtColor(citra_bgr, cv2.COLOR_BGR2RGB)
        gambar = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=rgb)
        self._waktu = max(self._waktu + 1, int(time.monotonic() * 1000))
        hasil = self.model.detect_for_video(gambar, self._waktu)
        tangan = []
        for titik, dunia in zip(hasil.hand_landmarks, hasil.hand_world_landmarks):
            tangan.append({
                "px": np.array([[t.x * lebar, t.y * tinggi, t.z * lebar] for t in titik]),
                "dunia": np.array([[t.x, t.y, t.z] for t in dunia]),
            })
        return tangan


def pisahkan_tangan(tangan, lebar, tukar=False):
    """Tentukan tangan NADA (sisi kiri layar cermin) dan tangan GAYA (sisi kanan)."""
    urut = sorted(tangan, key=lambda t: t["px"][0][0])[:2]
    kiri = kanan = None
    if len(urut) == 2:
        kiri, kanan = urut
    elif len(urut) == 1:
        if urut[0]["px"][0][0] < lebar / 2:
            kiri = urut[0]
        else:
            kanan = urut[0]
    return (kanan, kiri) if tukar else (kiri, kanan)


def buka_kamera(nomor):
    if sys.platform.startswith("win"):
        kamera = cv2.VideoCapture(nomor, cv2.CAP_DSHOW)
        if not kamera.isOpened():
            kamera.release()
            kamera = cv2.VideoCapture(nomor)
    else:
        kamera = cv2.VideoCapture(nomor)
    kamera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    kamera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    kamera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    return kamera


def gambar_pesan(baris, lebar=640, tinggi=360):
    """Gambar pengganti berisi pesan, dipakai saat kamera bermasalah (bukan layar kosong)."""
    kanvas = np.full((tinggi, lebar, 3), 28, np.uint8)
    for i, teks in enumerate(baris):
        (w, _), _ = cv2.getTextSize(teks, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
        cv2.putText(kanvas, teks, ((lebar - w) // 2, 70 + i * 32), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (235, 235, 235), 1, cv2.LINE_AA)
    return kanvas


class Mesin:
    def __init__(self, pembuka_kamera=buka_kamera, detektor=None, berkas_data=BERKAS_DATA):
        self.pembuka_kamera = pembuka_kamera
        self.detektor = detektor
        self.data = gestur.DataGestur(berkas_data)
        self.pengaturan = {
            "kamera": 0, "lebar": 640, "kecerahan": 0, "kontras": 1.0, "otomatis": True,
            "kunci": "G", "miring": True, "tukar": False, "pakai_data": True,
            "panel": False, "titik": True,
        }
        self.kunci = threading.Lock()
        self.baru = threading.Condition()
        self.nomor_frame = 0
        self.jpeg = {"video": None, "panel": None}
        self.pesan_model = None
        self._coba_model = 0.0
        self.rekam = None
        self.pesan_rekam = ""
        self.stabil_nada = gestur.Penstabil(4)
        self.stabil_gaya = gestur.Penstabil(5)
        self.gaya = 1
        self.volume = 0.7
        self.rata = None
        self.berjalan = False
        self.status = self._status_dasar(False, "Menyalakan kamera...")
        self._publikasi(gambar_pesan(["Menyalakan kamera..."]))

    # ---------- pengaturan & perintah dari web ----------
    def ubah_pengaturan(self, baru):
        aturan = {
            "kamera": lambda v: int(min(max(int(v), 0), 5)),
            "lebar": lambda v: int(v) if int(v) in pengolahan.PILIHAN_LEBAR else 640,
            "kecerahan": lambda v: int(min(max(int(v), -80), 80)),
            "kontras": lambda v: float(np.clip(np.nan_to_num(float(v), nan=1.0), 0.5, 2.0)),
            "kunci": lambda v: v if v in musik.KUNCI else "G",
        }
        for nama in ("otomatis", "miring", "tukar", "pakai_data", "panel", "titik"):
            aturan[nama] = bool
        with self.kunci:
            for nama, nilai in baru.items():
                if nama in aturan:
                    try:
                        self.pengaturan[nama] = aturan[nama](nilai)
                    except (TypeError, ValueError, OverflowError):
                        pass
            return dict(self.pengaturan)

    def mulai_rekam(self, label):
        if label not in gestur.GESTUR:
            return False
        with self.kunci:
            self.rekam = {"label": label, "mulai": time.monotonic() + 3.0, "jumlah": 0,
                          "batas": time.monotonic() + 40.0}
            self.pesan_rekam = ""
        return True

    # ---------- loop utama ----------
    def mulai(self):
        self.berjalan = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _status_dasar(self, kamera_ok, pesan):
        return {
            "kamera_ok": kamera_ok, "pesan_kamera": pesan, "model_ok": self.detektor is not None,
            "pesan_model": self.pesan_model, "peringatan": [], "cahaya": None,
            "tangan": {"jumlah": 0, "kiri": None, "kanan": None, "total_jari": 0},
            "akor": None, "gestur": None, "gaya": self.gaya, "nama_gaya": musik.GAYA[self.gaya],
            "volume": self.volume, "resolusi": None, "fps": 0, "rekam": None,
            "pesan_rekam": self.pesan_rekam, "data": self.data.jumlah(),
        }

    def _publikasi(self, video, panel=None):
        _, v = cv2.imencode(".jpg", video, [cv2.IMWRITE_JPEG_QUALITY, 80])
        p = None
        if panel is not None:
            _, p = cv2.imencode(".jpg", panel, [cv2.IMWRITE_JPEG_QUALITY, 75])
        with self.baru:
            self.jpeg["video"] = v.tobytes()
            self.jpeg["panel"] = p.tobytes() if p is not None else None
            self.nomor_frame += 1
            self.baru.notify_all()

    def _siapkan_detektor(self):
        if self.detektor is not None or time.monotonic() < self._coba_model:
            return
        self._coba_model = time.monotonic() + 5.0
        if not os.path.exists(BERKAS_MODEL):
            self.pesan_model = "Model deteksi tangan belum ada. Lihat PANDUAN.md bagian 'Model gagal diunduh'."
            return
        try:
            self.detektor = DetektorTangan(BERKAS_MODEL)
            self.pesan_model = None
        except Exception as e:
            print("Gagal memuat model:", e)
            self.pesan_model = "Model deteksi tangan gagal dimuat. Cek terminal VS Code."

    def _gagal_kamera(self, pesan):
        self.stabil_nada = gestur.Penstabil(4)
        self.status = self._status_dasar(False, pesan)
        self._publikasi(gambar_pesan([
            "KAMERA TIDAK TERSEDIA",
            "1. Tutup Zoom / Meet / aplikasi kamera lain",
            "2. Izinkan akses kamera di pengaturan privasi",
            "3. Ganti nomor kamera di menu Pengaturan",
            "Mencoba lagi otomatis...",
        ]))

    def _loop(self):
        kamera, nomor, gagal = None, None, 0
        sebelumnya, fps = time.monotonic(), 0.0
        while self.berjalan:
            try:
                self._siapkan_detektor()
                atur = dict(self.pengaturan)
                if kamera is None or nomor != atur["kamera"]:
                    if kamera is not None:
                        kamera.release()
                    nomor = atur["kamera"]
                    kamera = self.pembuka_kamera(nomor)
                    gagal = 0
                    if not kamera.isOpened():
                        kamera.release()
                        kamera = None
                        self._gagal_kamera(f"Kamera nomor {nomor} tidak dapat dibuka.")
                        time.sleep(1.5)
                        continue
                ok, frame = kamera.read()
                if not ok or frame is None:
                    gagal += 1
                    if gagal >= 15:
                        kamera.release()
                        kamera = None
                        self._gagal_kamera("Gambar dari kamera terputus.")
                        time.sleep(1.5)
                    else:
                        time.sleep(0.03)
                    continue
                gagal = 0
                kini = time.monotonic()
                fps = 0.9 * fps + 0.1 / max(kini - sebelumnya, 1e-3)
                sebelumnya = kini
                video, panel, status = self.proses(frame, atur)
                status["fps"] = round(fps)
                self.status = status
                self._publikasi(video, panel)
                time.sleep(0.001)
            except Exception as e:  # jangan sampai thread mati
                print("Kesalahan saat memproses:", repr(e))
                if kamera is not None:
                    kamera.release()
                    kamera = None
                self._gagal_kamera("Terjadi kesalahan pemrosesan, memulai ulang kamera.")
                time.sleep(1.0)
        if kamera is not None:
            kamera.release()

    # ---------- pemrosesan satu frame ----------
    def proses(self, frame, atur):
        frame = cv2.flip(frame, 1)                                   # cermin
        asli = pengolahan.batasi_resolusi(frame, atur["lebar"])      # batas resolusi
        rata, kontras = pengolahan.analisis_cahaya(asli)
        self.rata = rata if self.rata is None else 0.8 * self.rata + 0.2 * rata
        peringatan = pengolahan.daftar_peringatan(self.rata, kontras)
        hasil = pengolahan.atur_kecerahan_kontras(asli, atur["kecerahan"], atur["kontras"])
        metode = []
        if atur["otomatis"]:
            r2, k2 = pengolahan.analisis_cahaya(hasil)
            hasil, metode = pengolahan.perbaiki_otomatis(hasil, r2, k2)

        tangan, galat = [], None
        if self.detektor is not None:
            try:
                tangan = self.detektor.deteksi(hasil)
            except Exception as e:
                print("Deteksi gagal:", repr(e))
                galat = "Deteksi tangan gagal pada frame ini."
        tinggi, lebar = hasil.shape[:2]
        kiri, kanan = pisahkan_tangan(tangan, lebar, atur["tukar"])
        info_kiri = self._info(kiri)
        info_kanan = self._info(kanan)

        # tangan NADA
        tebakan, balik = None, False
        if kiri is not None:
            vektor = gestur.ciri(kiri["dunia"])
            aturan = gestur.klasifikasi_aturan(info_kiri["jari_buka"])
            tebakan = aturan
            # data pengguna dipakai, kecuali aturan mengenali gestur yang belum pernah direkam
            if atur["pakai_data"] and (aturan is None or self.data.jumlah()[aturan] >= self.data.MIN_SAMPEL):
                tebakan = self.data.tebak(vektor) or aturan
            miring = gestur.kemiringan(kiri["px"])
            info_kiri.update(gestur=tebakan, miring=round(miring))
            balik = atur["miring"] and abs(miring) > 40
        nama = self.stabil_nada.perbarui(tebakan)
        akor = None
        if nama and gestur.GESTUR[nama][2] is not None:
            akor = musik.akor(atur["kunci"], gestur.GESTUR[nama][2], balik)

        # tangan GAYA: jumlah jari = gaya, tinggi tangan = volume
        if kanan is not None:
            pilih = self.stabil_gaya.perbarui(info_kanan["jumlah"])
            if pilih in musik.GAYA:
                self.gaya = pilih
            y = kanan["px"][0][1] / tinggi
            target = float(np.clip((1.0 - y) / 0.6, 0.2, 1.0))
            self.volume = 0.7 * self.volume + 0.3 * target

        self._proses_rekam(kiri if kiri is not None else kanan)

        video = hasil.copy()
        if atur["titik"]:
            self._gambar_tangan(video, kiri, "NADA")
            self._gambar_tangan(video, kanan, "GAYA")
        panel = pengolahan.panel_tahapan(asli, hasil) if atur["panel"] else None

        status = self._status_dasar(True, None)
        if galat:
            peringatan.append(galat)
        total = sum(i["jumlah"] for i in (info_kiri, info_kanan) if i)
        for i in (info_kiri, info_kanan):
            if i:
                i.pop("jari_buka")
        r_hasil, k_hasil = pengolahan.analisis_cahaya(hasil)
        status.update(
            peringatan=peringatan,
            cahaya={"asli": round(self.rata), "kontras": round(kontras), "hasil": round(r_hasil),
                    "kontras_hasil": round(k_hasil), "metode": metode},
            tangan={"jumlah": len(tangan), "kiri": info_kiri, "kanan": info_kanan, "total_jari": total},
            akor=akor, gestur=nama, resolusi=[lebar, tinggi],
            rekam=self._status_rekam(),
        )
        return video, panel, status

    @staticmethod
    def _info(tangan):
        if tangan is None:
            return None
        buka = gestur.jari_terbuka(tangan["dunia"])
        return {"jari_buka": buka, "jumlah": int(sum(buka))}

    def _proses_rekam(self, tangan):
        with self.kunci:
            r = self.rekam
            if r is None:
                return
            kini = time.monotonic()
            if kini >= r["mulai"] and tangan is not None:
                try:
                    self.data.tambah(r["label"], gestur.ciri(tangan["dunia"]))
                    r["jumlah"] += 1
                except OSError as e:
                    self.pesan_rekam = f"Data tidak bisa disimpan: {e}"
                    self.rekam = None
                    return
            if r["jumlah"] >= JUMLAH_SAMPEL:
                self.pesan_rekam = f"Selesai: {r['jumlah']} sampel disimpan."
                self.rekam = None
            elif kini > r["batas"]:
                self.pesan_rekam = f"Waktu habis: hanya {r['jumlah']} sampel (tangan tidak terdeteksi)."
                self.rekam = None

    def _status_rekam(self):
        r = self.rekam
        if r is None:
            return None
        return {"label": r["label"], "jumlah": r["jumlah"], "total": JUMLAH_SAMPEL,
                "hitung_mundur": max(0, int(np.ceil(r["mulai"] - time.monotonic())))}

    @staticmethod
    def _gambar_tangan(citra, tangan, tulisan):
        if tangan is None:
            return
        titik = [(int(x), int(y)) for x, y, _ in tangan["px"]]
        lapisan = citra.copy()
        for a, b in SAMBUNGAN:
            cv2.line(lapisan, titik[a], titik[b], (216, 240, 79), 1, cv2.LINE_AA)
        cv2.addWeighted(lapisan, 0.45, citra, 0.55, 0, dst=citra)
        for t in titik:
            cv2.circle(citra, t, 3, (255, 255, 255), -1, cv2.LINE_AA)
        x, y = titik[0]
        cv2.putText(citra, tulisan, (x - 22, min(y + 20, citra.shape[0] - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (216, 240, 79), 1, cv2.LINE_AA)
