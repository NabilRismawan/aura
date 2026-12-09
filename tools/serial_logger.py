"""
AURA M2 - Logger Serial (tools/serial_logger.py)

Membaca baris JSON dari firmware firmware/data_logger (ESP32) lewat Serial, lalu
menyimpannya ke data/raw/sensor_<session_id>.csv.

Kolom timestamp memakai jam laptop, yaitu jam yang sama dengan aplikasi vote,
sehingga data sensor dan vote bisa dicocokkan oleh tools/merge_votes.py.
Jalankan logger dan aplikasi vote di laptop yang sama.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\serial_logger.py --port COM8 --session S01_pagi
    .\\.venv\\Scripts\\python.exe tools\\serial_logger.py --list
Hentikan dengan Ctrl+C. Jika file sesi sudah ada, data baru ditambahkan di bawahnya.
"""

import argparse
import csv
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from serial.tools import list_ports

ROOT = Path(__file__).resolve().parents[1]
KOLOM = ["timestamp", "session_id", "seq", "uptime_ms", "temperature", "humidity", "sensor_ok", "read_fail"]
POLA_SESI = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
BATAS_GAGAL_BERUNTUN = 3  # Peringatan jika sensor gagal sekian baris berturut-turut


def parse_baris(baris: str) -> dict | None:
    """Ubah satu baris Serial menjadi dict data. Kembalikan None jika bukan baris data."""
    baris = baris.strip()
    if not baris.startswith("{"):
        return None
    try:
        data = json.loads(baris)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or "sensor_ok" not in data:
        return None

    suhu = data.get("temperature")
    kelembapan = data.get("humidity")
    angka_valid = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (suhu, kelembapan))
    ok = bool(data.get("sensor_ok")) and angka_valid

    return {
        "seq": data.get("seq", ""),
        "uptime_ms": data.get("uptime_ms", ""),
        "temperature": suhu if ok else "",
        "humidity": kelembapan if ok else "",
        "sensor_ok": ok,
        "read_fail": data.get("read_fail", ""),
    }


def buka_port(port: str, baud: int) -> serial.Serial:
    """Buka port tanpa me-reset ESP32 (DTR dan RTS dibiarkan tidak aktif)."""
    ser = serial.Serial()
    ser.port = port
    ser.baudrate = baud
    ser.timeout = 1
    ser.dtr = False
    ser.rts = False
    ser.open()
    return ser


def tampilkan_port() -> None:
    port = list(list_ports.comports())
    if not port:
        print("Tidak ada port Serial yang terdeteksi. Colok ESP32 lalu coba lagi.")
        return
    print("Port Serial yang terdeteksi:")
    for p in port:
        print(f"  {p.device:8s} {p.description}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Logger Serial data sensor AURA (M2)")
    parser.add_argument("--port", help="Port Serial ESP32, misal COM8")
    parser.add_argument("--session", help="ID sesi, misal S01_pagi (huruf, angka, _ atau -)")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--out-dir", default=str(ROOT / "data" / "raw"), help="Folder output CSV")
    parser.add_argument("--durasi-menit", type=float, default=0, help="Berhenti otomatis setelah N menit (0 = tanpa batas)")
    parser.add_argument("--list", action="store_true", help="Tampilkan port Serial yang tersedia lalu keluar")
    args = parser.parse_args()

    if args.list:
        tampilkan_port()
        return 0
    if not args.port or not args.session:
        parser.print_usage()
        print("\n--port dan --session wajib diisi.")
        tampilkan_port()
        return 2
    if not POLA_SESI.match(args.session):
        print("ID sesi hanya boleh berisi huruf, angka, '_' atau '-' (maks. 40 karakter).")
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"sensor_{args.session}.csv"
    file_baru = not path.exists() or path.stat().st_size == 0
    if not file_baru:
        print(f"File {path} sudah ada, data baru ditambahkan di bawahnya.")

    batas_waktu = time.monotonic() + args.durasi_menit * 60 if args.durasi_menit > 0 else None
    n_ok = n_gagal = gagal_beruntun = 0
    ser = None

    print(f"Menyimpan ke {path}")
    print("Tekan Ctrl+C untuk berhenti.\n")

    with path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=KOLOM)
        if file_baru:
            writer.writeheader()
            f.flush()

        try:
            while batas_waktu is None or time.monotonic() < batas_waktu:
                # Sambungkan (ulang) port jika belum terbuka
                if ser is None:
                    try:
                        ser = buka_port(args.port, args.baud)
                        print(f"Tersambung ke {args.port}. Baris pertama muncul dalam <= 10 detik.")
                    except serial.SerialException as e:
                        print(f"Belum bisa membuka {args.port} ({e}). Mencoba lagi dalam 3 detik...")
                        time.sleep(3)
                        continue

                try:
                    raw = ser.readline()
                except serial.SerialException as e:
                    print(f"Koneksi Serial terputus ({e}). Mencoba menyambung lagi...")
                    ser.close()
                    ser = None
                    time.sleep(3)
                    continue

                if not raw:
                    continue
                teks = raw.decode("utf-8", errors="replace")
                data = parse_baris(teks)
                if data is None:
                    if teks.strip().startswith("#"):
                        print(teks.strip())  # Pesan info dari firmware
                    continue

                waktu = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                writer.writerow({"timestamp": waktu, "session_id": args.session, **data})
                f.flush()

                if data["sensor_ok"]:
                    n_ok += 1
                    gagal_beruntun = 0
                    print(f"[{waktu}] #{data['seq']}  suhu {data['temperature']} C | "
                          f"kelembapan {data['humidity']} %  (OK: {n_ok}, gagal: {n_gagal})")
                else:
                    n_gagal += 1
                    gagal_beruntun += 1
                    print(f"[{waktu}] #{data['seq']}  SENSOR GAGAL  (OK: {n_ok}, gagal: {n_gagal})")
                    if gagal_beruntun == BATAS_GAGAL_BERUNTUN:
                        print("  PERINGATAN: sensor gagal beberapa kali berturut-turut. Periksa kabel DHT11.")
        except KeyboardInterrupt:
            pass
        finally:
            if ser is not None and ser.is_open:
                ser.close()

    print(f"\nLogger berhenti. Baris tersimpan: {n_ok} OK, {n_gagal} gagal -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
