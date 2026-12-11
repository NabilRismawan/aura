"""
AURA M2 - Penggabung vote + data sensor (tools/merge_votes.py)

Untuk setiap ronde vote:
  - label  = suara terbanyak. Jika seri, atau vote kurang dari --min-votes, ronde dibuang.
  - waktu  = median waktu vote di ronde itu.
  - fitur  = rata-rata suhu & kelembapan dari pembacaan sensor OK dalam +-60 detik di sekitar waktu ronde.

Hasil: data/labeled/dataset.csv dengan kolom
       session_id, temperature, humidity, n_votes, label
Timestamp tidak ikut ditulis (waktu bukan fitur model). Urutan baris tetap kronologis per sesi,
dan waktu tiap ronde tetap ada di rounds_detail.csv serta file mentah data/raw untuk audit.

Opsi --maks-lonjakan C (kontrol kualitas): ronde dibuang jika di jendela sensornya ada bacaan
yang berubah lebih dari C derajat per 10 detik dari bacaan sebelumnya (udara ruangan tidak
berubah secepat itu). Nilai sensor tidak diubah; hanya rondenya yang tidak dipakai.

Opsi --per-bacaan (jika waktu terbatas): setiap pembacaan sensor dalam +-60 detik ronde
menjadi baris sendiri dengan label ronde itu. Split train/test di M3 tetap WAJIB per sesi.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\merge_votes.py
    .\\.venv\\Scripts\\python.exe tools\\merge_votes.py --per-bacaan
    .\\.venv\\Scripts\\python.exe tools\\merge_votes.py --window-s 15 --maks-lonjakan 0.5
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LABEL_VALID = ["NYAMAN", "PANAS", "LEMBAP"]
KOLOM_DATASET = ["session_id", "timestamp", "temperature", "humidity", "n_votes", "label"]
KOLOM_FILE = [k for k in KOLOM_DATASET if k != "timestamp"]  # kolom yang ditulis ke dataset.csv
KOLOM_RONDE = ["session_id", "round_id", "waktu_ronde", "n_votes", "label", "status", "rincian"]
FORMAT_WAKTU = "%Y-%m-%d %H:%M:%S"


def baca_csv_sesi(raw_dir: Path, awalan: str) -> pd.DataFrame:
    """Gabungkan semua file <awalan>_<session_id>.csv. session_id diambil dari nama file."""
    bagian = []
    for path in sorted(raw_dir.glob(f"{awalan}_*.csv")):
        df = pd.read_csv(path)
        if df.empty:
            continue
        df["session_id"] = path.stem[len(awalan) + 1:]
        bagian.append(df)
    if not bagian:
        return pd.DataFrame()
    return pd.concat(bagian, ignore_index=True)


def hitung_label_ronde(votes: pd.DataFrame, min_votes: int = 2) -> pd.DataFrame:
    """Satu baris per (session_id, round_id) berisi waktu ronde, jumlah vote, label, dan status."""
    if votes.empty:
        return pd.DataFrame(columns=KOLOM_RONDE)

    v = votes[votes["vote"].isin(LABEL_VALID)].copy()
    v["timestamp"] = pd.to_datetime(v["timestamp"])
    # Satu voter hanya dihitung sekali per ronde: vote terakhir yang berlaku
    v = v.sort_values("timestamp").drop_duplicates(["session_id", "round_id", "voter"], keep="last")

    baris = []
    for (sesi, ronde), g in v.groupby(["session_id", "round_id"], sort=True):
        hitung = g["vote"].value_counts()
        n = int(len(g))
        if n < min_votes:
            status, label = "vote_kurang", None
        elif len(hitung) > 1 and hitung.iloc[0] == hitung.iloc[1]:
            status, label = "seri", None
        else:
            status, label = "ok", hitung.index[0]
        baris.append({
            "session_id": sesi,
            "round_id": ronde,
            "waktu_ronde": g["timestamp"].median(),
            "n_votes": n,
            "label": label,
            "status": status,
            "rincian": ", ".join(f"{k}:{c}" for k, c in hitung.items()),
        })
    return pd.DataFrame(baris, columns=KOLOM_RONDE)


def tandai_lonjakan(s: pd.DataFrame, maks_lonjakan: float) -> pd.Series:
    """True untuk bacaan yang suhunya berubah > maks_lonjakan C per 10 detik dari bacaan OK sebelumnya (per sesi)."""
    s = s.sort_values(["session_id", "timestamp"])
    dT = s.groupby("session_id")["temperature"].diff().abs()
    dt = s.groupby("session_id")["timestamp"].diff().dt.total_seconds().clip(lower=10)
    return ((dT * 10 / dt) > maks_lonjakan).reindex(s.index).fillna(False)


def gabungkan(ronde: pd.DataFrame, sensor: pd.DataFrame, window_s: int = 60,
              min_bacaan: int = 3, per_bacaan: bool = False,
              maks_lonjakan: float | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Pasangkan setiap ronde berstatus ok dengan data sensor di sekitarnya.

    maks_lonjakan: jika diisi, ronde yang jendelanya memuat bacaan melonjak diberi status sensor_lonjak.
    Mengembalikan (dataset, ronde_dengan_status_akhir)."""
    ronde = ronde.copy()
    s = sensor.copy()
    if not s.empty:
        s = s[s["sensor_ok"].astype(str).str.lower().isin(["true", "1"])]
        s = s.dropna(subset=["temperature", "humidity"])
        s["timestamp"] = pd.to_datetime(s["timestamp"])
        s["lonjak"] = tandai_lonjakan(s, maks_lonjakan) if maks_lonjakan else False

    hasil = []
    jendela = pd.Timedelta(seconds=window_s)
    for i, r in ronde.iterrows():
        if r["status"] != "ok":
            continue
        cocok = s[(s["session_id"] == r["session_id"]) & ((s["timestamp"] - r["waktu_ronde"]).abs() <= jendela)] \
            if not s.empty else s
        if len(cocok) < min_bacaan:
            ronde.at[i, "status"] = "sensor_kurang"
            continue
        if cocok["lonjak"].any():
            ronde.at[i, "status"] = "sensor_lonjak"
            continue
        if per_bacaan:
            for _, b in cocok.iterrows():
                hasil.append({
                    "session_id": r["session_id"], "timestamp": b["timestamp"],
                    "temperature": float(b["temperature"]), "humidity": float(b["humidity"]),
                    "n_votes": r["n_votes"], "label": r["label"],
                })
        else:
            hasil.append({
                "session_id": r["session_id"], "timestamp": r["waktu_ronde"].floor("s"),
                "temperature": round(float(cocok["temperature"].mean()), 2),
                "humidity": round(float(cocok["humidity"].mean()), 2),
                "n_votes": r["n_votes"], "label": r["label"],
            })

    dataset = pd.DataFrame(hasil, columns=KOLOM_DATASET)
    if not dataset.empty:
        dataset = dataset.sort_values(["session_id", "timestamp"]).reset_index(drop=True)
        dataset["timestamp"] = pd.to_datetime(dataset["timestamp"]).dt.strftime(FORMAT_WAKTU)
    return dataset, ronde


def cetak_ringkasan(dataset: pd.DataFrame, ronde: pd.DataFrame, target: int) -> None:
    print("\n=== Ronde vote ===")
    print(f"Total ronde: {len(ronde)}")
    for status, n in ronde["status"].value_counts().items():
        keterangan = {
            "ok": "dipakai",
            "seri": "dibuang (suara seri)",
            "vote_kurang": "dibuang (vote kurang dari batas minimum)",
            "sensor_kurang": "dibuang (data sensor di sekitar ronde kurang)",
            "sensor_lonjak": "dibuang (suhu melonjak di sekitar ronde, lihat --maks-lonjakan)",
        }.get(status, status)
        print(f"  {status:14s} {n:4d}  {keterangan}")

    print("\n=== Dataset ===")
    print(f"Jumlah baris: {len(dataset)}")
    if dataset.empty:
        return
    print("\nBaris per kelas:")
    print(dataset["label"].value_counts().reindex(LABEL_VALID, fill_value=0).to_string())
    print("\nBaris per sesi x kelas:")
    print(pd.crosstab(dataset["session_id"], dataset["label"]).reindex(columns=LABEL_VALID, fill_value=0).to_string())

    sesi_per_kelas = dataset.groupby("label")["session_id"].nunique().reindex(LABEL_VALID, fill_value=0)
    cek = [
        (f"Minimal 150 baris (target {target})", len(dataset) >= 150,
         f"{len(dataset)} baris, kurang {max(0, target - len(dataset))} dari target"),
        ("Ketiga kelas ada", bool((sesi_per_kelas > 0).all()),
         ", ".join(f"{k}={v} sesi" for k, v in sesi_per_kelas.items())),
        ("Tiap kelas dari minimal 2 sesi", bool((sesi_per_kelas >= 2).all()),
         ", ".join(f"{k}={v}" for k, v in sesi_per_kelas.items())),
    ]
    print("\n=== Checklist M2 ===")
    for nama, lulus, info in cek:
        print(f"  [{'OK' if lulus else 'BELUM'}] {nama}: {info}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Gabungkan vote dan data sensor menjadi dataset berlabel (M2)")
    parser.add_argument("--raw-dir", default=str(ROOT / "data" / "raw"))
    parser.add_argument("--out", default=str(ROOT / "data" / "labeled" / "dataset.csv"))
    parser.add_argument("--window-s", type=int, default=60, help="Jendela sensor +- detik di sekitar ronde")
    parser.add_argument("--min-votes", type=int, default=2, help="Minimal vote agar ronde dipakai")
    parser.add_argument("--min-bacaan", type=int, default=3, help="Minimal pembacaan sensor OK di jendela ronde")
    parser.add_argument("--per-bacaan", action="store_true", help="Satu baris per pembacaan sensor (opsi waktu terbatas)")
    parser.add_argument("--maks-lonjakan", type=float, default=None,
                        help="Buang ronde jika ada bacaan berubah > C derajat per 10 detik (mis. 0.5)")
    parser.add_argument("--target", type=int, default=250, help="Target jumlah baris untuk ringkasan")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    votes = baca_csv_sesi(raw_dir, "votes")
    sensor = baca_csv_sesi(raw_dir, "sensor")
    if votes.empty:
        print(f"Tidak ada file votes_*.csv berisi data di {raw_dir}.")
        return 1
    if sensor.empty:
        print(f"Tidak ada file sensor_*.csv berisi data di {raw_dir}.")
        return 1

    sesi_tanpa_sensor = sorted(set(votes["session_id"]) - set(sensor["session_id"]))
    if sesi_tanpa_sensor:
        print(f"PERINGATAN: sesi berikut punya vote tetapi tidak punya data sensor: {', '.join(sesi_tanpa_sensor)}")

    ronde = hitung_label_ronde(votes, args.min_votes)
    dataset, ronde = gabungkan(ronde, sensor, args.window_s, args.min_bacaan, args.per_bacaan,
                               args.maks_lonjakan)

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dataset[KOLOM_FILE].to_csv(out, index=False)
    # Detail ronde disimpan untuk audit dan bahan laporan
    path_ronde = out.with_name("rounds_detail.csv")
    ronde_simpan = ronde.copy()
    ronde_simpan["waktu_ronde"] = pd.to_datetime(ronde_simpan["waktu_ronde"]).dt.strftime(FORMAT_WAKTU)
    ronde_simpan.to_csv(path_ronde, index=False)

    mode = "per-bacaan" if args.per_bacaan else "rata-rata per ronde"
    lonjakan = f" | buang lonjakan > {args.maks_lonjakan:g} C/10 s" if args.maks_lonjakan else ""
    print(f"Mode: {mode} | jendela +-{args.window_s} s | min vote {args.min_votes}{lonjakan}")
    print(f"Dataset disimpan ke {out}")
    print(f"Detail ronde disimpan ke {path_ronde}")
    cetak_ringkasan(dataset, ronde, args.target)
    return 0


if __name__ == "__main__":
    sys.exit(main())
