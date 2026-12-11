"""
AURA M4 - Data untuk model Edge Impulse akhir (tools/ei_data_akhir.py)

Notebook M3 membagi data ASHRAE per bangunan (70 % train, 30 % test) dan menaruh semua sesi
AURA di test. Setelah evaluasi itu selesai, model akhir dilatih dengan SELURUH data ASHRAE,
lalu diuji hanya dengan data AURA (sensor dan vote tim sendiri, tidak pernah dipakai melatih).

Masukan : data/edge_impulse/train.csv, test.csv (ekspor notebook M3) dan data/labeled/dataset.csv
Keluaran: data/edge_impulse/akhir/train.csv  = train.csv + baris ASHRAE dari test.csv
          data/edge_impulse/akhir/test.csv   = baris AURA dari test.csv
Baris yang sudah ada di train.csv tetap di urutan awal, jadi nama sampel training_00001..
di Edge Impulse tetap sama dan tidak perlu diunggah ulang.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\ei_data_akhir.py
    .\\.venv\\Scripts\\python.exe tools\\upload_edge_impulse.py --folder data\\edge_impulse\\akhir --cek
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KOLOM = ["temperature", "humidity", "label"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    folder = ROOT / "data" / "edge_impulse"
    train = pd.read_csv(folder / "train.csv")[KOLOM]
    test = pd.read_csv(folder / "test.csv")[KOLOM]
    aura = pd.read_csv(ROOT / "data" / "labeled" / "dataset.csv")

    # Notebook M3 menaruh baris AURA di akhir test.csv; pastikan isinya sama persis dengan dataset.csv
    n = len(aura)
    ekor = test.iloc[-n:].reset_index(drop=True)
    sama = (ekor["label"].equals(aura["label"])
            and (ekor["temperature"] - aura["temperature"]).abs().max() < 1e-9
            and (ekor["humidity"] - aura["humidity"]).abs().max() < 1e-9)
    if not sama:
        sys.exit("Baris terakhir test.csv tidak sama dengan dataset.csv. Jalankan ulang notebook M3 dulu.")

    train_akhir = pd.concat([train, test.iloc[:-n]], ignore_index=True)
    test_akhir = ekor

    keluar = folder / "akhir"
    keluar.mkdir(parents=True, exist_ok=True)
    train_akhir.to_csv(keluar / "train.csv", index=False)
    test_akhir.to_csv(keluar / "test.csv", index=False)
    for nama, d in [("train (ASHRAE 100 %)", train_akhir), ("test (AURA)", test_akhir)]:
        print(f"{nama:22s} {len(d):6d} baris  {d['label'].value_counts().to_dict()}")
    print(f"Disimpan ke {keluar}")


if __name__ == "__main__":
    main()
