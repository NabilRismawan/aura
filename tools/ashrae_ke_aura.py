"""
AURA M3 - Konversi ASHRAE Global Thermal Comfort Database II ke format dataset AURA
(tools/ashrae_ke_aura.py)

Sumber data (CC BY 4.0, wajib disitasi di laporan):
  Földváry Ličina, V. et al. (2018). Development of the ASHRAE Global Thermal Comfort
  Database II. Building and Environment 142, 502-512. Data v2.1: Zenodo record 4993952.
  Unduh db_measurements_v2.1.0.csv.gz dan db_metadata.csv ke data/external/ashrae_db2/
  (folder itu di-.gitignore, jadi tiap anggota mengunduh sendiri).

Label diambil dari VOTE ASLI responden (kolom thermal_sensation, skala ASHRAE -3..+3),
dibulatkan ke bilangan bulat terdekat:
  -1, 0   -> NYAMAN
  +1      -> LEMBAP  ("agak hangat", padanan terdekat untuk "gerah"; ASHRAE tidak punya vote lembap)
  +2, +3  -> PANAS
  -3, -2  -> dibuang (AURA tidak punya kelas dingin)

Filter: iklim tropis (Köppen A, bukan subtropis) atau negara Indonesia, ruangan tanpa AC
penuh (naturally ventilated / mixed mode, seperti kelas berkipas), serta ta, rh, dan vote
tersedia. Timestamp dibiarkan kosong jika studinya tidak mencatat waktu (mis. Maceió);
waktu hanya metadata dan tidak dipakai sebagai fitur.

Satu baris = satu vote satu orang (n_votes = 1). Banyak studi mencatat satu nilai suhu/RH
per ruangan, sehingga vote orang berbeda bisa punya angka yang sama persis. record_id ASHRAE
ikut disimpan supaya cek duplikat di M3 tidak membuang vote orang lain.
session_id = ASHRAE_b<building_id>, sehingga split per sesi di M3 menjadi split per bangunan.

Hasil: data/labeled/dataset_ashrae.csv dengan kolom dataset AURA
  session_id, timestamp, temperature, humidity, n_votes, label
ditambah kolom penelusuran: sumber, record_id, building_id, country, city, cooling_type, thermal_sensation

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\ashrae_ke_aura.py
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
KOLOM_DATASET = ["session_id", "timestamp", "temperature", "humidity", "n_votes", "label"]
KOLOM_JEJAK = ["sumber", "record_id", "building_id", "country", "city", "cooling_type", "thermal_sensation"]
FORMAT_WAKTU = "%Y-%m-%d %H:%M:%S"  # sama dengan merge_votes.py
SUMBER = "ASHRAE_DB_II_v2.1"
PENDINGINAN = ["naturally ventilated", "mixed mode"]


def label_dari_vote(tsv: pd.Series) -> pd.Series:
    # Petakan vote sensasi termal ASHRAE ke kelas AURA; vote dingin menjadi DINGIN lalu dibuang
    t = np.round(tsv).clip(-3, 3)
    return pd.Series(np.select([t <= -2, t <= 0, t == 1], ["DINGIN", "NYAMAN", "LEMBAP"], "PANAS"), index=tsv.index)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Konversi ASHRAE DB II ke format dataset AURA (label dari vote asli).")
    ap.add_argument("--input", type=Path, default=ROOT / "data" / "external" / "ashrae_db2",
                    help="folder berisi db_measurements_v2.1.0.csv.gz dan db_metadata.csv")
    ap.add_argument("--output", type=Path, default=ROOT / "data" / "labeled" / "dataset_ashrae.csv")
    args = ap.parse_args()

    f_ukur, f_meta = args.input / "db_measurements_v2.1.0.csv.gz", args.input / "db_metadata.csv"
    for f in (f_ukur, f_meta):
        if not f.exists():
            sys.exit(f"{f} belum ada. Unduh dari https://zenodo.org/records/4993952 ke {args.input}")

    meta = pd.read_csv(f_meta, low_memory=False)
    ukur = pd.read_csv(f_ukur, low_memory=False)
    df = ukur.merge(meta[["building_id", "country", "city", "climate", "cooling_type"]], on="building_id", how="left")
    log = [("baris awal ASHRAE", len(df))]

    iklim = df["climate"].fillna("").str.lower()
    tropis = iklim.str.contains("tropical|equatorial") & ~iklim.str.contains("subtropical")
    df = df[(tropis | df["country"].eq("indonesia")) & df["cooling_type"].isin(PENDINGINAN)]
    log.append(("setelah filter tropis/Indonesia tanpa AC penuh", len(df)))

    df = df.dropna(subset=["ta", "rh", "thermal_sensation"])
    log.append(("punya suhu, RH, dan vote", len(df)))

    df = df.assign(waktu=pd.to_datetime(df["timestamp"], errors="coerce"))

    df = df.assign(label=label_dari_vote(df["thermal_sensation"]))
    df = df[df["label"] != "DINGIN"]
    log.append(("tanpa vote dingin (-2/-3)", len(df)))

    hasil = pd.DataFrame({
        "session_id": "ASHRAE_b" + df["building_id"].astype(int).astype(str),
        "timestamp": df["waktu"].dt.strftime(FORMAT_WAKTU),
        "temperature": df["ta"].round(1),
        "humidity": df["rh"].round(1),
        "n_votes": 1,
        "label": df["label"],
        "sumber": SUMBER,
        "record_id": df["record_id"],
        "building_id": df["building_id"].astype(int),
        "country": df["country"],
        "city": df["city"],
        "cooling_type": df["cooling_type"],
        "thermal_sensation": df["thermal_sensation"],
    })[KOLOM_DATASET + KOLOM_JEJAK].sort_values(["session_id", "timestamp"])

    args.output.parent.mkdir(parents=True, exist_ok=True)
    hasil.to_csv(args.output, index=False)

    print(f"Tanpa timestamp (tetap dipakai): {int(df['waktu'].isna().sum())} baris")
    for tahap, n in log:
        print(f"{n:7d}  {tahap}")
    print(f"\nTersimpan: {args.output} ({len(hasil)} baris, {hasil['session_id'].nunique()} bangunan)")
    print("Label :", hasil["label"].value_counts().to_dict())
    print("Negara:", hasil["country"].value_counts().to_dict())
    print("Pendinginan:", hasil["cooling_type"].value_counts().to_dict())
    q = hasil.groupby("label")[["temperature", "humidity"]].median().round(1)
    print("Median per label:\n" + q.to_string())


if __name__ == "__main__":
    main()
