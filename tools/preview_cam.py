"""
AURA M7 - Live preview ESP32-CAM di browser (tools/preview_cam.py)

Dipakai untuk mencari posisi kamera yang efektif. Foto diambil terus-menerus dari
firmware firmware/cam_capture lewat USB (programmer ESP32-CAM-MB, tanpa WiFi), lalu
ditampilkan sebagai video di http://127.0.0.1:8090. Setelan kamera sama persis dengan
saat mengambil dataset, jadi yang terlihat di layar = yang nanti dilihat model.

Server hanya bisa dibuka dari laptop ini (127.0.0.1) karena gambarnya berisi orang.
Tidak ada foto yang disimpan.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\preview_cam.py --port COM9
Browser terbuka otomatis. Hentikan dengan Ctrl+C.
Hentikan preview sebelum menjalankan ambil_foto_cam.py: satu port COM hanya bisa
dipakai satu program.
"""

import argparse
import io
import json
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import serial
from PIL import Image, ImageStat
from serial.tools import list_ports

# Pakai ulang fungsi protokol dari ambil_foto_cam.py (ada di folder yang sama)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from ambil_foto_cam import ambil_foto, buka_port, tunggu_pong  # noqa: E402

BATAS_GAGAL_BERUNTUN = 5    # setelah ini port ditutup lalu disambung ulang
JEDA_SAMBUNG_ULANG_S = 2.0  # jeda sebelum mencoba membuka port lagi
ULANG_FLASH_S = 10.0        # firmware mematikan flash jika 30 detik tanpa perintah F, jadi ulangi tiap 10 detik
FLASH_MAKS = 128            # sama dengan FLASH_MAKS di cam_capture.ino


def kirim_flash(ser, level: int) -> int:
    """Kirim perintah F<level>. Kembalikan level yang dipakai firmware; RuntimeError jika gagal."""
    ser.reset_input_buffer()
    ser.write(f"F{level}\n".encode("ascii"))
    batas = time.monotonic() + 1.5
    while time.monotonic() < batas:
        teks = ser.readline().decode("ascii", "replace").strip()
        if teks.startswith("FLASH "):
            return int(teks.split()[1])
        if teks.startswith("ERR"):
            raise RuntimeError(f"kamera: {teks}")
        if "tidak dikenal" in teks:
            raise RuntimeError("firmware cam_capture versi lama belum punya perintah flash; upload ulang")
    raise RuntimeError("kamera tidak menjawab perintah flash")


def hitung_terang(data: bytes):
    """Rata-rata kecerahan 0-255 (abu-abu). None jika JPEG gagal dibaca."""
    try:
        with Image.open(io.BytesIO(data)) as im:
            return ImageStat.Stat(im.convert("L")).mean[0]
    except OSError:
        return None


class Kamera(threading.Thread):
    """Ambil foto terus-menerus dan simpan frame terakhir untuk dibagikan ke browser."""

    def __init__(self, port: str):
        super().__init__(daemon=True)
        self.port = port
        self.kondisi = threading.Condition()  # dipakai bersama oleh thread kamera dan HTTP
        self.berhenti = threading.Event()
        self.ser = None
        self.frame = b""
        self.nomor = 0
        self.waktu_frame = 0.0
        self.fps = 0.0
        self.terang = None
        self.lebar = self.tinggi = 0
        self.pesan = "menghubungkan..."
        self.flash_diminta = 0   # diubah dari halaman web
        self.flash_aktif = 0     # yang terakhir dikonfirmasi firmware
        self.waktu_flash = 0.0
        self.pesan_flash = ""

    def minta_flash(self, level: int) -> None:
        with self.kondisi:
            self.flash_diminta = max(0, min(FLASH_MAKS, level))

    def _urus_flash(self) -> None:
        """Dipanggil dari thread kamera saja, supaya perintah serial tidak bertabrakan."""
        with self.kondisi:
            diminta = self.flash_diminta
        perlu_ulang = diminta > 0 and time.monotonic() - self.waktu_flash >= ULANG_FLASH_S
        if diminta == self.flash_aktif and not perlu_ulang:
            return
        try:
            aktif = kirim_flash(self.ser, diminta)
            pesan = ""
        except RuntimeError as e:
            aktif, pesan = 0, str(e)
            with self.kondisi:
                self.flash_diminta = 0  # jangan dicoba terus tiap frame
            print(f"[flash] {e}", flush=True)
        with self.kondisi:
            self.flash_aktif = aktif
            self.waktu_flash = time.monotonic()
            self.pesan_flash = pesan

    def _set_pesan(self, teks: str) -> None:
        with self.kondisi:
            if teks == self.pesan:
                return
            self.pesan = teks
        print(f"[kamera] {teks}", flush=True)

    def _tutup(self) -> None:
        if self.ser is not None:
            try:
                if self.flash_aktif:
                    kirim_flash(self.ser, 0)  # jangan tinggalkan flash menyala
                self.ser.close()
            except (serial.SerialException, RuntimeError):
                pass
            self.ser = None
            self.flash_aktif = 0

    def _sambung(self) -> bool:
        try:
            self.ser = buka_port(self.port)
        except serial.SerialException as e:
            self._set_pesan(f"tidak bisa membuka {self.port}: {e}")
            return False
        if not tunggu_pong(self.ser):
            self._set_pesan("kamera tidak menjawab; cek firmware cam_capture atau tekan RST di ESP32-CAM")
            self._tutup()
            return False
        self._set_pesan("ok")
        return True

    def run(self) -> None:
        gagal = 0
        try:
            while not self.berhenti.is_set():
                if self.ser is None and not self._sambung():
                    self.berhenti.wait(JEDA_SAMBUNG_ULANG_S)
                    continue
                try:
                    self._urus_flash()
                    data, lebar, tinggi = ambil_foto(self.ser)
                except RuntimeError as e:
                    gagal += 1
                    self._set_pesan(f"gagal {gagal}x: {e}")
                    if gagal >= BATAS_GAGAL_BERUNTUN:
                        self._tutup()  # sambung ulang di putaran berikutnya
                        gagal = 0
                    continue
                except serial.SerialException as e:
                    self._set_pesan(f"koneksi serial terputus: {e}")
                    self._tutup()
                    self.berhenti.wait(JEDA_SAMBUNG_ULANG_S)
                    continue
                gagal = 0
                self._set_pesan("ok")
                terang = hitung_terang(data)
                sekarang = time.monotonic()
                with self.kondisi:
                    if self.waktu_frame:
                        fps_baru = 1.0 / max(sekarang - self.waktu_frame, 1e-3)
                        # rata-rata bergerak agar angka fps tidak loncat-loncat
                        self.fps = fps_baru if self.fps == 0 else 0.8 * self.fps + 0.2 * fps_baru
                    self.frame, self.lebar, self.tinggi = data, lebar, tinggi
                    self.terang = terang
                    self.waktu_frame = sekarang
                    self.nomor += 1
                    self.kondisi.notify_all()
        finally:
            self._tutup()

    def hentikan(self) -> None:
        self.berhenti.set()
        with self.kondisi:
            self.kondisi.notify_all()
        self.join(timeout=7)

    def status(self) -> dict:
        with self.kondisi:
            umur = time.monotonic() - self.waktu_frame if self.waktu_frame else None
            return {
                "pesan": self.pesan,
                "nomor": self.nomor,
                "fps": round(self.fps, 1),
                "terang": None if self.terang is None else round(self.terang),
                "lebar": self.lebar,
                "tinggi": self.tinggi,
                "umur_frame_s": None if umur is None else round(umur, 1),
                "flash": self.flash_aktif,
                "flash_maks": FLASH_MAKS,
                "pesan_flash": self.pesan_flash,
            }


HALAMAN = """<!doctype html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>AURA - Preview ESP32-CAM</title>
<style>
  body { margin: 0; padding: 16px; background: #15171a; color: #e8e8e8;
         font: 15px/1.5 system-ui, sans-serif; display: flex; flex-direction: column;
         align-items: center; gap: 12px; }
  h1 { font-size: 20px; margin: 0; }
  #bingkai { position: relative; width: min(96vw, 960px); aspect-ratio: 4 / 3; background: #000; }
  #video, #garis { position: absolute; inset: 0; width: 100%; height: 100%; }
  #garis { pointer-events: none; }
  .status { display: flex; gap: 20px; flex-wrap: wrap; justify-content: center; }
  .baik { color: #7fd67f; } .waspada { color: #ffcc66; } .buruk { color: #ff7a7a; }
  button { background: #2b2f35; color: #e8e8e8; border: 1px solid #555; border-radius: 6px;
           padding: 6px 14px; font: inherit; cursor: pointer; }
  ul { max-width: 960px; margin: 0; padding-left: 20px; }
  .flash { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; justify-content: center; }
  button.aktif { background: #3d6fb6; border-color: #6c9be0; }
  .catatan { max-width: 960px; margin: 0; color: #b8b8b8; font-size: 14px; text-align: center; }
</style>
</head>
<body>
<h1>Preview ESP32-CAM: atur posisi kamera</h1>
<div id="bingkai">
  <img id="video" src="/stream" alt="video langsung ESP32-CAM">
  <svg id="garis" viewBox="0 0 300 300" preserveAspectRatio="none">
    <g stroke="rgba(255,255,255,0.4)" stroke-width="1" vector-effect="non-scaling-stroke">
      <line x1="100" y1="0" x2="100" y2="300" vector-effect="non-scaling-stroke"/>
      <line x1="200" y1="0" x2="200" y2="300" vector-effect="non-scaling-stroke"/>
      <line x1="0" y1="100" x2="300" y2="100" vector-effect="non-scaling-stroke"/>
      <line x1="0" y1="200" x2="300" y2="200" vector-effect="non-scaling-stroke"/>
    </g>
  </svg>
</div>
<div class="status">
  <span id="koneksi">Menghubungkan...</span>
  <span id="fps"></span>
  <span id="terang"></span>
</div>
<button id="tombolGaris" type="button">Garis bantu: ON</button>
<div class="flash">
  <span>Flash:</span>
  <button type="button" data-level="0">Mati</button>
  <button type="button" data-level="20">Redup</button>
  <button type="button" data-level="60">Sedang</button>
  <button type="button" data-level="128">Terang</button>
  <span id="statusFlash"></span>
</div>
<p class="catatan">Flash hanya untuk melihat posisi kamera di ruangan gelap. Foto dataset selalu diambil
  tanpa flash, jadi saat merekam ruangan harus cukup terang dengan lampu biasa. Flash mati sendiri paling
  lambat 30 detik setelah preview ditutup.</p>
<ul>
  <li>Seluruh area duduk yang dipakai saat demo masuk ke gambar.</li>
  <li>Orang yang duduk terlihat minimal kepala dan bahu, jangan hanya puncak kepala.</li>
  <li>Pasang kamera lebih tinggi dari kepala orang duduk, menghadap agak ke bawah.</li>
  <li>Jangan menghadap jendela atau lampu: orang jadi siluet gelap.</li>
  <li>Kipas, layar, dan tirai yang bergerak jangan masuk gambar. Kipas menyala bersamaan
      dengan ADA_ORANG, jadi model bisa salah belajar "kipas berputar = ada orang".</li>
  <li>Setelah pas, kunci posisi kamera dan jangan digeser lagi. Foto dataset harus dari posisi ini.</li>
</ul>
<script>
  const garis = document.getElementById("garis");
  const tombol = document.getElementById("tombolGaris");
  tombol.addEventListener("click", () => {
    const tampil = garis.style.display === "none";
    garis.style.display = tampil ? "" : "none";
    tombol.textContent = "Garis bantu: " + (tampil ? "ON" : "OFF");
  });

  function isi(id, teks, kelas) {
    const el = document.getElementById(id);
    el.textContent = teks;
    el.className = kelas || "";
  }

  function nilaiTerang(t) {
    if (t === null) return ["Kecerahan: -", ""];
    if (t < 45) return ["Kecerahan " + t + "/255: terlalu gelap", "buruk"];
    if (t < 65) return ["Kecerahan " + t + "/255: agak gelap", "waspada"];
    if (t <= 180) return ["Kecerahan " + t + "/255: baik", "baik"];
    return ["Kecerahan " + t + "/255: terlalu terang", "waspada"];
  }

  async function perbarui() {
    try {
      const s = await (await fetch("/status", {cache: "no-store"})).json();
      if (s.pesan !== "ok") {
        isi("koneksi", "Kamera: " + s.pesan, "buruk");
      } else if (s.umur_frame_s !== null && s.umur_frame_s > 3) {
        isi("koneksi", "Video berhenti " + s.umur_frame_s + " detik", "waspada");
      } else {
        isi("koneksi", "Kamera tersambung (" + s.lebar + "x" + s.tinggi + ")", "baik");
      }
      isi("fps", s.fps ? s.fps + " fps" : "");
      const [teks, kelas] = nilaiTerang(s.terang);
      isi("terang", teks, kelas);
      if (s.pesan_flash) {
        isi("statusFlash", "Flash gagal: " + s.pesan_flash, "buruk");
      } else {
        isi("statusFlash", s.flash ? "menyala " + Math.round(s.flash * 100 / 255) + "%" : "mati");
      }
      document.querySelectorAll("[data-level]").forEach(b =>
        b.classList.toggle("aktif", Number(b.dataset.level) === s.flash));
    } catch (e) {
      isi("koneksi", "Program preview tidak berjalan", "buruk");
    }
  }
  document.querySelectorAll("[data-level]").forEach(b => b.addEventListener("click", async () => {
    try {
      await fetch("/flash", {method: "POST", headers: {"Content-Type": "application/json"},
                             body: JSON.stringify({level: Number(b.dataset.level)})});
    } catch (e) { /* status berikutnya menampilkan masalahnya */ }
    setTimeout(perbarui, 400);
  }));

  perbarui();
  setInterval(perbarui, 1000);
</script>
</body>
</html>
"""


def buat_handler(kamera: Kamera):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # noqa: A002 - nama dari kelas induk
            pass  # jangan penuhi terminal dengan log tiap request

        def _kirim(self, kode: int, tipe: str, isi: bytes) -> None:
            self.send_response(kode)
            self.send_header("Content-Type", tipe)
            self.send_header("Content-Length", str(len(isi)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(isi)

        def _stream(self) -> None:
            """Video MJPEG: kirim tiap frame baru sebagai bagian multipart."""
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            nomor_lalu = -1
            try:
                while not kamera.berhenti.is_set():
                    with kamera.kondisi:
                        kamera.kondisi.wait_for(
                            lambda: kamera.nomor != nomor_lalu or kamera.berhenti.is_set(), timeout=5)
                        frame, nomor_lalu = kamera.frame, kamera.nomor
                    if not frame:
                        continue
                    self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                     + str(len(frame)).encode() + b"\r\n\r\n" + frame + b"\r\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass  # tab browser ditutup

        def do_GET(self) -> None:
            jalur = self.path.split("?", 1)[0]
            if jalur == "/":
                self._kirim(200, "text/html; charset=utf-8", HALAMAN.encode("utf-8"))
            elif jalur == "/stream":
                self._stream()
            elif jalur == "/status":
                self._kirim(200, "application/json", json.dumps(kamera.status()).encode("utf-8"))
            elif jalur == "/foto.jpg":
                with kamera.kondisi:
                    frame = kamera.frame
                if frame:
                    self._kirim(200, "image/jpeg", frame)
                else:
                    self._kirim(503, "text/plain; charset=utf-8", "Belum ada frame".encode("utf-8"))
            else:
                self._kirim(404, "text/plain; charset=utf-8", b"404")

        def do_POST(self) -> None:
            """POST /flash dengan JSON {"level": 0-255}. Wajib JSON agar situs lain tidak bisa memicunya."""
            if self.path.split("?", 1)[0] != "/flash":
                self._kirim(404, "text/plain; charset=utf-8", b"404")
                return
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                self._kirim(415, "text/plain; charset=utf-8", b"Content-Type harus application/json")
                return
            try:
                panjang = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                panjang = -1
            if not 0 < panjang <= 100:
                self._kirim(400, "text/plain; charset=utf-8", b"isi permintaan tidak valid")
                return
            try:
                level = json.loads(self.rfile.read(panjang))["level"]
            except (ValueError, KeyError, TypeError):
                level = None
            if isinstance(level, bool) or not isinstance(level, int) or not 0 <= level <= 255:
                self._kirim(400, "text/plain; charset=utf-8", b"level harus bilangan bulat 0-255")
                return
            kamera.minta_flash(level)
            self._kirim(200, "application/json", json.dumps(kamera.status()).encode("utf-8"))

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser(description="Live preview ESP32-CAM (firmware cam_capture) di browser.")
    ap.add_argument("--list", action="store_true", help="tampilkan port serial yang tersedia")
    ap.add_argument("--port", help="port ESP32-CAM-MB, mis. COM9 (bukan port ESP32 utama)")
    ap.add_argument("--web-port", type=int, default=8090, help="port halaman web lokal (default 8090)")
    ap.add_argument("--tanpa-browser", action="store_true", help="jangan buka browser otomatis")
    args = ap.parse_args()

    if args.list:
        for p in list_ports.comports():
            print(f"{p.device}: {p.description}")
        print("ESP32-CAM-MB biasanya muncul sebagai 'USB-SERIAL CH340'.")
        return 0
    if not args.port:
        ap.error("--port wajib diisi (lihat --list)")
    if not 1024 <= args.web_port <= 65535:
        ap.error("--web-port harus 1024-65535")

    kamera = Kamera(args.port)  # port COM baru dibuka setelah server web siap
    try:
        # Hanya 127.0.0.1: halaman tidak bisa dibuka dari perangkat lain di jaringan
        server = ThreadingHTTPServer(("127.0.0.1", args.web_port), buat_handler(kamera))
    except OSError as e:
        print(f"Port web {args.web_port} tidak bisa dipakai ({e}). Coba --web-port lain.")
        return 1
    kamera.start()
    url = f"http://127.0.0.1:{args.web_port}"
    print(f"Preview berjalan di {url} (hanya bisa dibuka dari laptop ini). Hentikan dengan Ctrl+C.",
          flush=True)
    if not args.tanpa_browser:
        webbrowser.open(url)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        print("\nDihentikan.")
    finally:
        server.server_close()
        kamera.hentikan()
    return 0


if __name__ == "__main__":
    sys.exit(main())
