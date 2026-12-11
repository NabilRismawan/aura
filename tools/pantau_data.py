"""
AURA M2 - Pantau jumlah data berlabel selama sesi berjalan (tools/pantau_data.py)

Membaca data/raw/votes_*.csv dan sensor_*.csv dengan aturan yang sama seperti
merge_votes.py (min 2 vote, tidak seri, min 3 bacaan sensor di jendela ronde),
lalu menampilkan jumlah baris per kelas dibanding target. Hanya membaca:
dataset.csv TIDAK ditulis. Jalankan merge_votes.py setelah sesi selesai.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\pantau_data.py --sesi S02_malam
    .\\.venv\\Scripts\\python.exe tools\\pantau_data.py --sekali          # cetak sekali lalu keluar

Ronde 30 detik: pakai --window-s 15 (bawaan) supaya ronde berdekatan tidak berbagi bacaan sensor.
"""

import argparse
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from merge_votes import LABEL_VALID, ROOT, baca_csv_sesi, gabungkan, hitung_label_ronde  # noqa: E402

LEBAR_BAR = 30


def bar(n: int, target: int) -> str:
    # Progress bar ASCII supaya aman di semua terminal
    isi = min(LEBAR_BAR, round(LEBAR_BAR * n / target)) if target else 0
    return "[" + "#" * isi + "-" * (LEBAR_BAR - isi) + "]"


def hitung(raw_dir: Path, window_s: int, min_votes: int, min_bacaan: int, maks_lonjakan: float | None = None):
    votes = baca_csv_sesi(raw_dir, "votes")
    sensor = baca_csv_sesi(raw_dir, "sensor")
    if votes.empty or sensor.empty:
        return None, None
    ronde = hitung_label_ronde(votes, min_votes)
    return gabungkan(ronde, sensor, window_s, min_bacaan, maks_lonjakan=maks_lonjakan)


def tampilkan(dataset: pd.DataFrame, ronde: pd.DataFrame, sesi: str, target_kelas: int, target_total: int) -> None:
    print(f"AURA - pantau data   {datetime.now():%H:%M:%S}   (Ctrl+C untuk berhenti; logger & vote tetap jalan)\n")
    if dataset is None:
        print("Belum ada file votes_*.csv atau sensor_*.csv yang berisi data.")
        return

    print(f"=== Semua sesi AURA: {dataset['session_id'].nunique()} sesi ===")
    for k in LABEL_VALID:
        d = dataset[dataset["label"] == k]
        n, n_sesi = len(d), d["session_id"].nunique()
        tanda = "OK " if n >= target_kelas and n_sesi >= 2 else "   "
        print(f"{tanda}{k:7s} {bar(len(d), target_kelas)} {n:4d}/{target_kelas}   dari {n_sesi} sesi (perlu >= 2)")
    total = len(dataset)
    tanda = "OK " if total >= target_total else "   "
    print(f"{tanda}{'TOTAL':7s} {bar(total, target_total)} {total:4d}/{target_total}\n")

    if sesi:
        r = ronde[ronde["session_id"] == sesi]
        d = dataset[dataset["session_id"] == sesi]
        print(f"=== Sesi {sesi} ===")
        if r.empty:
            print("Belum ada vote di sesi ini.")
            return
        per_kelas = "  ".join(f"{k} {int((d['label'] == k).sum())}" for k in LABEL_VALID)
        print(f"Baris dipakai: {len(d)}   ({per_kelas})")
        status = r["status"].value_counts()
        ket = {"seri": "suara seri", "vote_kurang": "vote < 2", "sensor_kurang": "bacaan sensor kurang"}
        buang = ", ".join(f"{ket.get(s, s)} {n}" for s, n in status.items() if s != "ok")
        print(f"Ronde dibuang: {buang or '-'}   (ronde terakhir bisa belum lengkap, cek lagi nanti)")
        if not d.empty:
            akhir = d.iloc[-1]
            print(f"Ronde terakhir dipakai: {akhir['timestamp'][11:]}  {akhir['label']}  "
                  f"({akhir['n_votes']} vote, {akhir['temperature']:.1f} C, {akhir['humidity']:.1f} %RH)")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Pantau jumlah baris berlabel per kelas selama sesi M2.")
    ap.add_argument("--sesi", default="", help="ID sesi yang sedang berjalan, mis. S02_malam")
    ap.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw")
    ap.add_argument("--target-kelas", type=int, default=50)
    ap.add_argument("--target-total", type=int, default=150)
    ap.add_argument("--window-s", type=int, default=15, help="jendela sensor +- detik (15 untuk ronde 30 detik)")
    ap.add_argument("--min-votes", type=int, default=2)
    ap.add_argument("--min-bacaan", type=int, default=3)
    ap.add_argument("--maks-lonjakan", type=float, default=0.5,
                    help="sama dengan merge_votes --maks-lonjakan; 0 = tanpa filter")
    ap.add_argument("--refresh", type=int, default=15, help="detik antar-pembaruan")
    ap.add_argument("--sekali", action="store_true", help="cetak sekali lalu keluar")
    args = ap.parse_args()

    while True:
        try:
            dataset, ronde = hitung(args.raw_dir, args.window_s, args.min_votes, args.min_bacaan,
                                    args.maks_lonjakan or None)
            if not args.sekali:
                print("\033[2J\033[H", end="")  # bersihkan layar
            tampilkan(dataset, ronde, args.sesi, args.target_kelas, args.target_total)
        except (OSError, pd.errors.ParserError) as e:
            # File sedang ditulis logger/aplikasi vote: coba lagi di putaran berikutnya
            print(f"Gagal membaca data ({e}), dicoba lagi...")
        if args.sekali:
            return
        time.sleep(args.refresh)


if __name__ == "__main__":
    main()
