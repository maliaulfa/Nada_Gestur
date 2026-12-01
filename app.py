"""Nada Gestur - jalankan:  python app.py  lalu buka http://127.0.0.1:5000"""
import json
import threading
import time
import webbrowser

from flask import Flask, Response, jsonify, render_template, request

import gestur
import musik
from mesin import Mesin, unduh_model

ALAMAT, PORT = "127.0.0.1", 5000


def buat_aplikasi(mesin):
    app = Flask(__name__)

    @app.get("/")
    def beranda():
        return render_template("index.html")

    def aliran(jenis):
        terakhir = -1
        while True:
            with mesin.baru:
                mesin.baru.wait_for(lambda: mesin.nomor_frame != terakhir, timeout=1.0)
                terakhir = mesin.nomor_frame
                # bila panel belum siap, kirim video agar koneksi tetap terpantau
                jpeg = mesin.jpeg[jenis] or mesin.jpeg["video"]
            if jpeg is None:
                time.sleep(0.1)
                continue
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"

    @app.get("/video")
    def video():
        return Response(aliran("video"), mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.get("/panel")
    def panel():
        return Response(aliran("panel"), mimetype="multipart/x-mixed-replace; boundary=frame")

    @app.get("/status")
    def status():
        def kirim():
            while True:
                yield f"data: {json.dumps(mesin.status)}\n\n"
                time.sleep(0.05)
        return Response(kirim(), mimetype="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.get("/api/konfigurasi")
    def konfigurasi():
        return jsonify(
            pengaturan=mesin.pengaturan,
            gestur=[{"id": k, "teks": v[0], "derajat": v[2]} for k, v in gestur.GESTUR.items()],
            akor={k: [musik.akor(k, d) for d in range(8)] for k in musik.KUNCI},
            gaya=musik.GAYA,
        )

    def isi_json():
        data = request.get_json(silent=True)
        return data if isinstance(data, dict) else {}

    @app.post("/api/pengaturan")
    def pengaturan():
        return jsonify(mesin.ubah_pengaturan(isi_json()))

    @app.post("/api/rekam")
    def rekam():
        label = isi_json().get("label")
        ok = isinstance(label, str) and mesin.mulai_rekam(label)
        return jsonify(ok=ok), (200 if ok else 400)

    @app.post("/api/hapus")
    def hapus():
        data = isi_json()
        label = data.get("label")
        if label != "SEMUA" and label not in [k for k in gestur.GESTUR]:
            return jsonify(ok=False), 400
        mesin.data.hapus(None if label == "SEMUA" else label)
        mesin.status["data"] = mesin.data.jumlah()
        return jsonify(ok=True)

    return app


if __name__ == "__main__":
    unduh_model()
    mesin = Mesin()
    mesin.mulai()
    url = f"http://{ALAMAT}:{PORT}"
    print("\n  Buka di browser:", url, "\n  Hentikan dengan Ctrl+C\n")
    threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    try:
        buat_aplikasi(mesin).run(host=ALAMAT, port=PORT, threaded=True, debug=False)
    except OSError as e:
        print("Server gagal dijalankan (port 5000 mungkin dipakai):", e)
