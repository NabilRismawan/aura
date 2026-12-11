"""
AURA M7 - Pengambil foto dataset okupansi dari ESP32-CAM (tools/ambil_foto_cam.py)

Meminta foto ke firmware firmware/cam_capture lewat USB (programmer ESP32-CAM-MB), lalu
menyimpannya sebagai dataset berlabel untuk Edge Impulse:

    data/images/<LABEL>/<LABEL>.<sesi>_<tanggal>_<jam>.jpg
    data/images/foto_log.csv   (nama file, label, sesi, waktu, ukuran)

Nama file diawali label supaya fitur "Infer from filename" di Edge Impulse langsung
membaca labelnya. Folder data/images diabaikan git: foto berisi orang, jangan di-commit.

Label berlaku untuk seluruh rekaman, jadi operator wajib memastikan kondisi ruangan:
    KOSONG     -> tidak ada orang sama sekali di gambar
    ADA_ORANG  -> minimal satu orang terlihat di gambar
Periksa foto setelah merekam dan hapus foto yang labelnya tidak cocok.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\ambil_foto_cam.py --list
    .\\.venv\\Scripts\\python.exe tools\\ambil_foto_cam.py --port COM9 --uji
    .\\.venv\\Scripts\\python.exe tools\\ambil_foto_cam.py --port COM9 --label ADA_ORANG --sesi S02_pagi
    .\\.venv\\Scripts\\python.exe tools\\ambil_foto_cam.py --port COM9 --label KOSONG --sesi S02_pagi --jumlah 40 --tunda 60
Hentikan dengan Ctrl+C.
"""

import argparse
import csv
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from serial.tools import list_ports

ROOT = Path(__file__).resolve().parents[1]
FOLDER_FOTO = ROOT / "data" / "images"
LOG_CSV = FOLDER_FOTO / "foto_log.csv"
KOLOM_LOG = ["file", "label", "session_id", "timestamp", "bytes", "width", "height"]
LABEL_VALID = ("KOSONG", "ADA_ORANG")
POLA_SESI = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
BAUD = 921600
BATAS_UKURAN = 200_000  # foto QVGA wajar < 30 KB; lebih dari ini berarti header rusak
BATAS_GAGAL_BERUNTUN = 5


def buka_port(port: str) -> serial.Serial:
    """Buka port tanpa mereset ESP32-CAM: DTR/RTS dimatikan sebelum port dibuka."""
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = BAUD
    ser.timeout = 1
    ser.dtr = False
    ser.rts = False
    ser.open()
    return ser


def tunggu_pong(ser, batas_detik: float = 10.0) -> bool:
    """Kirim ping berulang sampai firmware cam_capture menjawab PONG."""
    akhir = time.monotonic() + batas_detik
    while time.monotonic() < akhir:
        ser.reset_input_buffer()
        ser.write(b"P\n")
        batas_baca = time.monotonic() + 1.0
        while time.monotonic() < batas_baca:
            baris = ser.readline()
            if not baris:
                break
            teks = baris.decode("utf-8", "replace").strip()
            if teks.startswith("PONG"):
                return True
            if teks.startswith("#"):
                print(f"  [cam] {teks}")
    return False


def ambil_foto(ser) -> tuple[bytes, int, int]:
    """Minta satu foto. Kembalikan (jpeg, lebar, tinggi); lempar RuntimeError jika gagal."""
    ser.reset_input_buffer()
    ser.write(b"C\n")
    batas = time.monotonic() + 5
    while time.monotonic() < batas:
        baris = ser.readline()
        if not baris:
            continue
        teks = baris.decode("ascii", "replace").strip()
        if teks.startswith("#"):
            print(f"  [cam] {teks}")
            continue
        if teks.startswith("ERR"):
            raise RuntimeError(f"kamera: {teks}")
        if not teks.startswith("IMG "):
            continue
        try:
            panjang, lebar, tinggi = (int(x) for x in teks.split()[1:4])
        except ValueError:
            raise RuntimeError(f"header foto rusak: {teks!r}") from None
        if not 0 < panjang <= BATAS_UKURAN:
            raise RuntimeError(f"ukuran foto tidak wajar: {panjang} byte")
        data = ser.read(panjang)
        if len(data) != panjang:
            raise RuntimeError(f"foto terpotong ({len(data)}/{panjang} byte)")
        if ser.read(5) != b"\nEND\n":
            raise RuntimeError("penutup END tidak ditemukan (data tercampur)")
        # JPEG utuh diawali FFD8 dan diakhiri FFD9 (kadang ada beberapa byte pengisi sesudahnya)
        akhir = data.rfind(b"\xff\xd9")
        if data[:2] != b"\xff\xd8" or akhir < len(data) - 64:
            raise RuntimeError("data bukan JPEG utuh")
        return data[: akhir + 2], lebar, tinggi
    raise RuntimeError("kamera tidak menjawab dalam 5 detik")


def simpan_foto(data: bytes, label: str, sesi: str, lebar: int, tinggi: int) -> Path:
    """Simpan JPEG ke data/images/<LABEL>/ dan catat di foto_log.csv."""
    waktu = datetime.now()
    folder = FOLDER_FOTO / label
    folder.mkdir(parents=True, exist_ok=True)
    dasar = f"{label}.{sesi}_{waktu:%Y%m%d_%H%M%S}"
    path = folder / f"{dasar}.jpg"
    nomor = 1
    while path.exists():  # dua foto di detik yang sama
        path = folder / f"{dasar}_{nomor}.jpg"
        nomor += 1
    path.write_bytes(data)

    log_baru = not LOG_CSV.exists()
    with LOG_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if log_baru:
            w.writerow(KOLOM_LOG)
        w.writerow([path.relative_to(FOLDER_FOTO).as_posix(), label, sesi,
                    waktu.isoformat(timespec="seconds"), len(data), lebar, tinggi])
    return path


def hitung_foto() -> dict[str, int]:
    return {lb: len(list((FOLDER_FOTO / lb).glob("*.jpg"))) for lb in LABEL_VALID}


def mode_uji(ser) -> int:
    """Ambil satu foto ke data/images/_uji/ (tidak masuk dataset) untuk cek posisi kamera."""
    data, lebar, tinggi = ambil_foto(ser)
    folder = FOLDER_FOTO / "_uji"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"uji_{datetime.now():%Y%m%d_%H%M%S}.jpg"
    path.write_bytes(data)
    print(f"Foto uji {lebar}x{tinggi}, {len(data) / 1024:.1f} KB -> {path}")
    print("Buka foto itu dan pastikan area duduk terlihat. Foto uji tidak masuk dataset.")
    return 0


def mode_rekam(ser, label: str, sesi: str, interval: float, jumlah: int, tunda: float = 0) -> int:
    print(f"Merekam label {label}, sesi {sesi}, tiap {interval:g} detik"
          + (f", {jumlah} foto" if jumlah else ", sampai Ctrl+C"))
    if label == "KOSONG":
        print("INGAT: label KOSONG hanya jika TIDAK ADA orang di gambar. Hentikan jika ada yang masuk.")
    else:
        print("INGAT: label ADA_ORANG hanya jika minimal satu orang terlihat di gambar.")

    total = gagal = 0
    try:
        if tunda > 0:
            # Pesan jeda menyesuaikan label: KOSONG = keluar dari gambar, ADA_ORANG = masuk ke gambar
            tujuan = "keluar dari" if label == "KOSONG" else "masuk ke"
            print(f"Foto pertama diambil {tunda:g} detik lagi (waktu untuk {tujuan} pandangan kamera)...",
                  flush=True)
            time.sleep(tunda)
        while jumlah == 0 or total < jumlah:
            t0 = time.monotonic()
            try:
                data, lebar, tinggi = ambil_foto(ser)
                path = simpan_foto(data, label, sesi, lebar, tinggi)
                total += 1
                gagal = 0
                print(f"[{total}] {datetime.now():%H:%M:%S} {label} {len(data) / 1024:.1f} KB -> {path.name}")
            except RuntimeError as e:
                gagal += 1
                print(f"[gagal {gagal}] {e}")
                if gagal >= BATAS_GAGAL_BERUNTUN:
                    print("Gagal berturut-turut. Mencoba menghubungi kamera lagi...")
                    if not tunggu_pong(ser):
                        print("Kamera tidak menjawab. Cek kabel USB atau tekan tombol RST di ESP32-CAM.")
                        return 1
                    gagal = 0
            sisa = interval - (time.monotonic() - t0)
            if sisa > 0:
                time.sleep(sisa)
    except KeyboardInterrupt:
        print("\nDihentikan.")
    finally:
        n = hitung_foto()
        print(f"Rekaman ini: {total} foto. Total dataset: KOSONG {n['KOSONG']}, ADA_ORANG {n['ADA_ORANG']}.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Ambil foto dataset okupansi dari ESP32-CAM (firmware cam_capture).")
    ap.add_argument("--list", action="store_true", help="tampilkan port serial yang tersedia")
    ap.add_argument("--port", help="port ESP32-CAM-MB, mis. COM9 (bukan port ESP32 utama)")
    ap.add_argument("--uji", action="store_true", help="ambil satu foto uji untuk cek posisi kamera")
    ap.add_argument("--label", choices=LABEL_VALID, help="label untuk SEMUA foto rekaman ini")
    ap.add_argument("--sesi", help="ID sesi, mis. S02_pagi (sama dengan sesi data sensor)")
    ap.add_argument("--interval", type=float, default=10.0, help="jeda antar foto dalam detik (default 10)")
    ap.add_argument("--jumlah", type=int, default=0, help="berhenti setelah N foto (0 = sampai Ctrl+C)")
    ap.add_argument("--tunda", type=float, default=0, help="jeda sebelum foto pertama dalam detik (default 0)")
    args = ap.parse_args()

    if args.list:
        for p in list_ports.comports():
            print(f"{p.device}: {p.description}")
        print("ESP32-CAM-MB biasanya muncul sebagai 'USB-SERIAL CH340'.")
        return 0
    if not args.port:
        ap.error("--port wajib diisi (lihat --list)")
    if not args.uji:
        if not args.label or not args.sesi:
            ap.error("--label dan --sesi wajib diisi untuk merekam (atau pakai --uji)")
        if not POLA_SESI.match(args.sesi):
            ap.error("--sesi hanya boleh huruf, angka, '_' atau '-' (maks. 40 karakter)")
        if args.interval < 1:
            ap.error("--interval minimal 1 detik")
        if args.jumlah < 0 or args.tunda < 0:
            ap.error("--jumlah dan --tunda tidak boleh negatif")

    try:
        ser = buka_port(args.port)
    except serial.SerialException as e:
        print(f"Tidak bisa membuka {args.port}: {e}")
        return 1
    with ser:
        print(f"Terhubung ke {args.port}, menunggu firmware cam_capture...")
        if not tunggu_pong(ser):
            print("Tidak ada jawaban PONG. Pastikan firmware cam_capture sudah di-upload, port benar, "
                  "lalu tekan tombol RST di ESP32-CAM.")
            return 1
        try:
            if args.uji:
                return mode_uji(ser)
            return mode_rekam(ser, args.label, args.sesi, args.interval, args.jumlah, args.tunda)
        except RuntimeError as e:
            print(f"Gagal: {e}")
            return 1
        except serial.SerialException as e:
            print(f"Koneksi serial terputus: {e}")
            return 1


if __name__ == "__main__":
    sys.exit(main())
