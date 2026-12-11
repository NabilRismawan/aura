"""
AURA M4 - Unggah data/edge_impulse/train.csv + test.csv ke proyek Edge Impulse
(tools/upload_edge_impulse.py)

- Satu baris CSV = satu sampel non-time-series berisi 2 fitur: temperature, humidity
  (urutan sama dengan buffer fitur firmware M5).
- Kategori mengikuti split M3: train.csv -> training, test.csv -> testing.
  Studio tidak membagi ulang secara acak, jadi split per sesi/bangunan tetap terjaga.
- Duplikat diizinkan: beberapa responden bisa punya suhu/RH dan label yang sama persis,
  dan itu tetap vote yang sah.
- API key dibaca dari file .env di folder repo (sudah di-.gitignore):
      EI_API_KEY=ei_...        (Studio > Dashboard > Keys)
  Key tidak pernah dicetak. Lihat .env.example.
- Aman dijalankan ulang: sampel yang namanya sudah ada di proyek dilewati. Jika proyek berisi
  sampel lain (bukan dari skrip ini), unggahan dibatalkan kecuali memakai --tetap-unggah.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\upload_edge_impulse.py --cek    # periksa data tanpa mengunggah
    .\\.venv\\Scripts\\python.exe tools\\upload_edge_impulse.py          # unggah ke proyek
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FITUR = ["temperature", "humidity"]
LABELS = ["NYAMAN", "PANAS", "LEMBAP"]
BERKAS = [("train.csv", "training"), ("test.csv", "testing")]


def baca_env(path: Path) -> dict:
    # Baca file KEY=VALUE sederhana; baris kosong dan komentar (#) dilewati
    nilai = {}
    if path.exists():
        for baris in path.read_text(encoding="utf-8").splitlines():
            baris = baris.strip()
            if not baris or baris.startswith("#") or "=" not in baris:
                continue
            k, v = baris.split("=", 1)
            nilai[k.strip()] = v.strip().strip('"').strip("'")
    return nilai


def ambil_api_key() -> str:
    key = os.environ.get("EI_API_KEY") or baca_env(ROOT / ".env").get("EI_API_KEY", "")
    if not key.startswith("ei_") or "ganti" in key.lower():
        sys.exit("EI_API_KEY belum diisi. Di .env harus ada satu baris berbentuk EI_API_KEY=ei_... (salin dari .env.example), "
                 "berisi API key proyek "
                 "(Edge Impulse Studio > Dashboard > Keys). Jangan kirim key ini ke siapa pun.")
    return key


def muat_data(folder: Path) -> pd.DataFrame:
    bagian = []
    for nama, kategori in BERKAS:
        p = folder / nama
        if not p.exists():
            sys.exit(f"{p} belum ada. Jalankan notebook M3 dulu.")
        d = pd.read_csv(p)
        kurang = [k for k in FITUR + ["label"] if k not in d.columns]
        if kurang:
            sys.exit(f"Kolom hilang di {p.name}: {kurang}")
        d = d[FITUR + ["label"]].copy()
        d["category"] = kategori
        d["nomor"] = range(1, len(d) + 1)
        bagian.append(d)
    data = pd.concat(bagian, ignore_index=True)
    asing = set(data["label"]) - set(LABELS)
    if asing:
        sys.exit(f"Label tidak dikenal: {sorted(asing)}")
    if data[FITUR].isna().any().any():
        sys.exit("Ada nilai fitur kosong. Jalankan ulang notebook M3.")
    return data


def buat_sampel(data: pd.DataFrame) -> list:
    # Sama seperti upload_pandas_dataframe di SDK, tetapi dengan nama file yang bisa ditelusuri
    from edgeimpulse.data import pandas_dataframe_to_sample

    sampel = []
    for r in data.itertuples(index=False):
        baris = pd.DataFrame([[float(r.temperature), float(r.humidity)]], columns=FITUR)
        s = pandas_dataframe_to_sample(baris, filename=f"{r.category}_{r.nomor:05d}_{r.label}")
        s.label = r.label
        s.category = r.category
        sampel.append(s)
    return sampel


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Unggah train.csv/test.csv M3 ke Edge Impulse (satu baris = satu sampel).")
    ap.add_argument("--folder", type=Path, default=ROOT / "data" / "edge_impulse")
    ap.add_argument("--cek", action="store_true", help="hanya periksa data dan contoh sampel, tanpa mengunggah")
    ap.add_argument("--tetap-unggah", action="store_true", help="unggah walau proyek berisi sampel lain yang bukan dari skrip ini")
    ap.add_argument("--pekerja", type=int, default=8, help="jumlah unggahan paralel (default 8)")
    args = ap.parse_args()

    data = muat_data(args.folder)
    print("Jumlah sampel per kategori dan label:")
    print(pd.crosstab(data["category"], data["label"]).reindex(columns=LABELS, fill_value=0).to_string())
    sampel = buat_sampel(data)

    if args.cek:
        s = sampel[0]
        isi = s.data if isinstance(s.data, str) else getattr(s.data, "getvalue", lambda: s.data)()
        print(f"\nContoh sampel: {s.filename} | label {s.label} | kategori {s.category}")
        print("Isi:", str(isi)[:300])
        print(f"\nMode --cek: {len(sampel)} sampel siap, tidak ada yang diunggah.")
        return

    key = ambil_api_key()
    from edgeimpulse.data import get_sample_ids, upload_samples

    # Nama sampel di proyek = nama file tanpa ekstensi. Sampel yang namanya sudah ada dilewati,
    # jadi skrip aman dijalankan ulang jika unggahan sebelumnya terputus.
    ada = {i.filename for _, k in BERKAS for i in get_sample_ids(category=k, api_key=key)}
    sudah = {s.filename.rsplit(".", 1)[0] for s in sampel} & ada
    asing = len(ada - sudah)
    if asing and not args.tetap_unggah:
        sys.exit(f"Proyek berisi {asing} sampel yang bukan dari skrip ini. Hapus dulu di Studio "
                 "(Data acquisition > pilih semua > Delete), atau jalankan dengan --tetap-unggah.")
    if sudah:
        print(f"{len(sudah)} sampel sudah ada di proyek, dilewati.")
        sampel = [s for s in sampel if s.filename.rsplit(".", 1)[0] not in sudah]
    if not sampel:
        print("Semua sampel sudah ada di proyek. Tidak ada yang diunggah.")
        return

    print(f"\nMengunggah {len(sampel)} sampel ({args.pekerja} paralel)...", flush=True)
    hasil = upload_samples(sampel, allow_duplicates=True, api_key=key, show_progress=True,
                           max_workers=args.pekerja)
    berhasil, gagal = len(hasil.successes), len(hasil.fails)
    print(f"Berhasil: {berhasil} | gagal: {gagal}")
    for f in hasil.fails[:5]:
        print("  gagal:", getattr(f, "sample", None) and f.sample.filename, "-", getattr(f, "error", f))
    if gagal:
        sys.exit(1)


if __name__ == "__main__":
    main()
