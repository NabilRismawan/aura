"""
AURA M7 - Unggah foto okupansi (data/images/) ke proyek Edge Impulse AURA_OKUPANSI
(tools/upload_foto_ei.py)

- Foto diambil dari data/images/KOSONG dan data/images/ADA_ORANG (foto di _dibuang dan _uji tidak ikut).
  Nama file: <LABEL>.<sesi>_<YYYYMMDD>_<HHMMSS>.jpg (dibuat tools/ambil_foto_cam.py).
- Pembagian per SESI, bukan acak: sesi di --testing masuk kategori testing, sisanya training.
  Foto berurutan dari satu sesi hampir identik, jadi split acak akan membuat nilai uji terlalu bagus.
- Tiap sampel diberi metadata "session" agar hasil uji bisa dilihat per sesi di Studio.
- API key dibaca dari .env (sudah di-.gitignore):  EI_API_KEY_OKUPANSI=ei_...
  Key tidak pernah dicetak. Ini key proyek okupansi, BUKAN EI_API_KEY proyek kenyamanan M4.
- Sebelum mengunggah, skrip memastikan nama proyek milik key itu mengandung "OKUPANSI",
  supaya foto berisi orang tidak salah masuk ke proyek lain.
- Aman dijalankan ulang: sampel yang namanya sudah ada di proyek dilewati.

Contoh (dari folder repo):
    .\\.venv\\Scripts\\python.exe tools\\upload_foto_ei.py --testing cam05_siang --cek   # periksa tanpa mengunggah
    .\\.venv\\Scripts\\python.exe tools\\upload_foto_ei.py --testing cam05_siang         # unggah
"""

import argparse
import os
import re
import sys
from collections import Counter
from pathlib import Path

import requests

from upload_edge_impulse import baca_env

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["ADA_ORANG", "KOSONG"]
POLA = re.compile(r"^(ADA_ORANG|KOSONG)\.(.+)_(\d{8})_(\d{6})\.jpg$")
NAMA_KEY = "EI_API_KEY_OKUPANSI"


def ambil_api_key() -> str:
    key = os.environ.get(NAMA_KEY) or baca_env(ROOT / ".env").get(NAMA_KEY, "")
    if not key.startswith("ei_") or "ganti" in key.lower():
        sys.exit(f"{NAMA_KEY} belum diisi. Tambahkan satu baris {NAMA_KEY}=ei_... di .env, berisi API key proyek "
                 "AURA_OKUPANSI (Studio > Dashboard > Keys). Jangan kirim key ini ke siapa pun.")
    return key


def cek_proyek(key: str) -> None:
    r = requests.get("https://studio.edgeimpulse.com/v1/api/projects", headers={"x-api-key": key}, timeout=30)
    r.raise_for_status()
    proyek = r.json().get("projects", [])
    if len(proyek) != 1:
        sys.exit(f"API key ini terhubung ke {len(proyek)} proyek; harus tepat satu. Pakai API key proyek AURA_OKUPANSI.")
    nama = proyek[0].get("name", "")
    if "OKUPANSI" not in nama.upper():
        sys.exit(f"API key ini milik proyek '{nama}', bukan proyek okupansi. Foto tidak diunggah.")
    print(f"Proyek tujuan: {nama} (id {proyek[0].get('id')})")


def kumpulkan_foto(testing: set) -> list:
    foto = []
    for label in LABELS:
        for p in sorted((ROOT / "data" / "images" / label).glob("*.jpg")):
            m = POLA.match(p.name)
            if not m or m.group(1) != label:
                sys.exit(f"Nama file tidak sesuai pola atau label foldernya: {p}")
            sesi = m.group(2)
            foto.append({"path": p, "label": label, "sesi": sesi,
                         "kategori": "testing" if sesi in testing else "training"})
    return foto


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Unggah foto okupansi ke Edge Impulse dengan split per sesi.")
    ap.add_argument("--testing", nargs="+", required=True, help="sesi yang masuk kategori testing, mis. cam05_siang")
    ap.add_argument("--cek", action="store_true", help="hanya tampilkan pembagian, tanpa mengunggah")
    ap.add_argument("--pekerja", type=int, default=4, help="jumlah unggahan paralel (default 4)")
    args = ap.parse_args()

    testing = set(args.testing)
    foto = kumpulkan_foto(testing)
    semua_sesi = {f["sesi"] for f in foto}
    if testing - semua_sesi:
        sys.exit(f"Sesi testing tidak ditemukan di data/images: {sorted(testing - semua_sesi)}")

    hitung = Counter((f["kategori"], f["sesi"], f["label"]) for f in foto)
    print(f"{'kategori':9s} {'sesi':14s} {'ADA_ORANG':>9s} {'KOSONG':>7s}")
    for kat in ["training", "testing"]:
        for sesi in sorted({s for k, s, _ in hitung if k == kat}):
            print(f"{kat:9s} {sesi:14s} {hitung[(kat, sesi, 'ADA_ORANG')]:9d} {hitung[(kat, sesi, 'KOSONG')]:7d}")
        tot = Counter(l for k, _, l in hitung.elements() if k == kat)
        print(f"{kat:9s} {'TOTAL':14s} {tot['ADA_ORANG']:9d} {tot['KOSONG']:7d}")

    if args.cek:
        print(f"\nMode --cek: {len(foto)} foto siap, tidak ada yang diunggah.")
        return

    key = ambil_api_key()
    cek_proyek(key)
    from edgeimpulse.data import Sample, get_sample_ids, upload_samples

    ada = {i.filename for k in ["training", "testing"] for i in get_sample_ids(category=k, api_key=key)}
    asing = ada - {f["path"].stem for f in foto}
    if asing:
        sys.exit(f"Proyek berisi {len(asing)} sampel yang tidak ada di data/images. Periksa dulu di Studio.")
    sisa = [f for f in foto if f["path"].stem not in ada]
    if len(sisa) < len(foto):
        print(f"{len(foto) - len(sisa)} foto sudah ada di proyek, dilewati.")
    if not sisa:
        print("Semua foto sudah ada di proyek. Tidak ada yang diunggah.")
        return

    berkas = [open(f["path"], "rb") for f in sisa]
    try:
        sampel = [Sample(data=b, filename=f["path"].name, label=f["label"], category=f["kategori"],
                         metadata={"session": f["sesi"]}) for b, f in zip(berkas, sisa)]
        print(f"\nMengunggah {len(sampel)} foto ({args.pekerja} paralel)...", flush=True)
        hasil = upload_samples(sampel, allow_duplicates=False, api_key=key, show_progress=True,
                               max_workers=args.pekerja)
    finally:
        for b in berkas:
            b.close()
    print(f"Berhasil: {len(hasil.successes)} | gagal: {len(hasil.fails)}")
    for f in hasil.fails[:5]:
        print("  gagal:", getattr(f, "sample", None) and f.sample.filename, "-", getattr(f, "error", f))
    if hasil.fails:
        sys.exit(1)


if __name__ == "__main__":
    main()
