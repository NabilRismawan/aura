"""
AURA M2 - Aplikasi vote kenyamanan (dashboard/vote_app.py)

Dibuka dari HP anggota yang tersambung ke WiFi yang sama dengan laptop.
Setiap vote disimpan ke data/raw/votes_<session_id>.csv dengan kolom
timestamp, session_id, round_id, voter, vote.

Ronde vote berganti setiap --interval-menit (default 3) mengikuti jam laptop.
Satu voter dihitung sekali per ronde; jika vote diganti, vote terakhir yang berlaku.

Jalankan dari folder repo (laptop yang sama dengan logger Serial):
    .\\.venv\\Scripts\\python.exe -m streamlit run dashboard\\vote_app.py --server.address 0.0.0.0 -- --session S01_pagi
Opsi setelah "--": --interval-menit 3  --voters dashboard\\voters.txt  --raw-dir data\\raw
"""

import argparse
import csv
import re
import socket
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from merge_votes import LABEL_VALID, baca_csv_sesi, hitung_label_ronde  # noqa: E402

KOLOM = ["timestamp", "session_id", "round_id", "voter", "vote"]
POLA_SESI = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
LABEL_INFO = {
    "NYAMAN": ("🟢", "Tidak terganggu, bisa fokus belajar."),
    "PANAS": ("🔴", "Terasa panas, mulai berkeringat."),
    "LEMBAP": ("🟡", "Gerah, pengap, atau lengket walau suhu tidak terlalu tinggi."),
}

st.set_page_config(page_title="AURA - Vote Kenyamanan", page_icon="🌡️", layout="centered")

# Tombol besar dengan warna yang sama dengan LED
st.markdown(
    """
    <style>
    [class*="st-key-tombol_"] button { min-height: 4.6rem; border: none; }
    [class*="st-key-tombol_"] button p { font-size: 1.6rem; font-weight: 800; }
    /* !important agar warna tetap saat tombol sedang fokus atau ditekan */
    .st-key-tombol_NYAMAN button { background: #2a9d3a !important; color: #fff !important; }
    .st-key-tombol_PANAS button  { background: #d62828 !important; color: #fff !important; }
    .st-key-tombol_LEMBAP button { background: #e0a800 !important; color: #111 !important; }
    [class*="st-key-tombol_"] button:hover { filter: brightness(1.08); }
    [class*="st-key-tombol_"] button:disabled { opacity: 0.35; }
    </style>
    """,
    unsafe_allow_html=True,
)


def baca_argumen() -> argparse.Namespace | None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--session", required=True)
    parser.add_argument("--interval-menit", type=float, default=3.0)
    parser.add_argument("--voters", default=str(ROOT / "dashboard" / "voters.txt"))
    parser.add_argument("--raw-dir", default=str(ROOT / "data" / "raw"))
    try:
        return parser.parse_args(sys.argv[1:])
    except SystemExit:
        return None


@st.cache_resource
def kunci_file() -> threading.Lock:
    """Satu kunci bersama untuk semua HP agar penulisan CSV tidak bertabrakan."""
    return threading.Lock()


def muat_voters(path: Path) -> list[str]:
    if not path.exists():
        return []
    nama = [b.strip() for b in path.read_text(encoding="utf-8").splitlines()]
    return [n for n in nama if n and not n.startswith("#")]


def ronde_sekarang(interval_s: float) -> tuple[int, float]:
    """round_id = nomor jendela waktu sejak epoch; juga sisa detik sampai ronde berikutnya."""
    sekarang = time.time()
    return int(sekarang // interval_s), interval_s - (sekarang % interval_s)


def label_ronde(round_id: int, interval_s: float) -> str:
    mulai = datetime.fromtimestamp(round_id * interval_s).strftime("%H:%M")
    selesai = datetime.fromtimestamp((round_id + 1) * interval_s).strftime("%H:%M")
    return f"{mulai}-{selesai}"


def jam_hitung_mundur(interval_s: float) -> None:
    """Hitung mundur ronde yang berjalan di browser tiap detik, tanpa menunggu server.

    Jam laptop dikirim sekali saat halaman digambar; selisihnya dengan jam HP dipakai
    supaya batas ronde di HP sama persis dengan round_id yang disimpan di laptop.
    """
    server_ms = int(time.time() * 1000)
    zona_ms = time.localtime().tm_gmtoff * 1000  # jam lokal laptop (WIB), bukan zona waktu HP
    st.html(
        f"""
        <div class="aura-timer" style="font-size:1.4rem;font-weight:700;text-align:center;
             padding:.55rem .8rem;border-radius:.5rem;background:rgba(76,110,245,.12);">
          ⏱️ Ronde --:-- · sisa --:--
        </div>
        <script>
        (() => {{
          const INTERVAL = {int(interval_s * 1000)};
          const selisih = {server_ms} - Date.now();  // jam laptop - jam HP
          const ZONA = {zona_ms};
          const dua = n => String(n).padStart(2, "0");
          const jam = ms => {{ const d = new Date(ms + ZONA); return dua(d.getUTCHours()) + ":" + dua(d.getUTCMinutes()); }};
          const tick = () => {{
            const now = Date.now() + selisih;
            const mulai = Math.floor(now / INTERVAL) * INTERVAL;
            const sisa = Math.ceil((mulai + INTERVAL - now) / 1000);
            const teks = "⏱️ Ronde " + jam(mulai) + "-" + jam(mulai + INTERVAL)
                       + " · sisa " + dua(Math.floor(sisa / 60)) + ":" + dua(sisa % 60);
            document.querySelectorAll(".aura-timer").forEach(el => {{
              el.textContent = teks;
              el.style.background = sisa <= 30 ? "rgba(224,168,0,.25)" : "rgba(76,110,245,.12)";
            }});
          }};
          clearInterval(window.auraTimer);  // cegah timer dobel saat halaman digambar ulang
          tick();
          window.auraTimer = setInterval(tick, 250);
        }})();
        </script>
        """,
        unsafe_allow_javascript=True,
    )


def baca_votes(path: Path) -> pd.DataFrame:
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=KOLOM)
    return pd.read_csv(path)


def simpan_vote(path: Path, baris: dict) -> None:
    with kunci_file():
        file_baru = not path.exists() or path.stat().st_size == 0
        with path.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=KOLOM)
            if file_baru:
                writer.writeheader()
            writer.writerow(baris)


def kirim_vote(label: str, path: Path, session_id: str, interval_s: float) -> None:
    """Callback tombol: dijalankan sebelum halaman digambar ulang, jadi status langsung terbarui."""
    voter = st.session_state.get("voter")
    if not voter:
        st.session_state["pesan"] = "Pilih nama kamu dulu."
        return
    round_id, _ = ronde_sekarang(interval_s)
    simpan_vote(path, {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "session_id": session_id,
        "round_id": round_id,
        "voter": voter,
        "vote": label,
    })
    st.session_state["pesan"] = f"Vote {label} dari {voter} tercatat."


def simpan_voter_ke_url() -> None:
    """Simpan nama di URL agar tetap terpilih walau halaman di HP di-refresh."""
    voter = st.session_state.get("voter")
    if voter:
        st.query_params["voter"] = voter
    elif "voter" in st.query_params:
        del st.query_params["voter"]


def ip_lan() -> str:
    """Alamat IP laptop di jaringan lokal (tidak mengirim paket apa pun)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


# ==================== MULAI HALAMAN ====================
args = baca_argumen()
if args is None or not POLA_SESI.match(args.session or ""):
    st.error("Jalankan dengan ID sesi yang valid, misalnya:\n\n"
             "`python -m streamlit run dashboard/vote_app.py --server.address 0.0.0.0 -- --session S01_pagi`")
    st.stop()

SESSION_ID = args.session
INTERVAL_S = max(30.0, args.interval_menit * 60)
RAW_DIR = Path(args.raw_dir)
RAW_DIR.mkdir(parents=True, exist_ok=True)
PATH_VOTES = RAW_DIR / f"votes_{SESSION_ID}.csv"
VOTERS = muat_voters(Path(args.voters))

if not VOTERS:
    st.error(f"Daftar voter kosong. Isi nama anggota (satu per baris) di `{args.voters}`.")
    st.stop()

with st.sidebar:
    st.subheader("Info sesi")
    st.write(f"**Sesi:** `{SESSION_ID}`")
    st.write(f"**Ronde:** tiap {INTERVAL_S / 60:g} menit")
    st.write(f"**Buka di HP:** `http://{ip_lan()}:{st.get_option('server.port')}`")
    st.caption(f"Vote disimpan ke `{PATH_VOTES}`")

st.title("🌡️ AURA · Vote Kenyamanan")
st.caption("Nilai kondisi ruangan yang **kamu rasakan**, bukan angka di sensor.")

if "voter" not in st.session_state:
    dari_url = st.query_params.get("voter")
    st.session_state["voter"] = dari_url if dari_url in VOTERS else None
st.selectbox("Nama kamu", VOTERS, key="voter", placeholder="Pilih nama kamu...",
             on_change=simpan_voter_ke_url)


@st.fragment(run_every=2)
def panel_status() -> None:
    """Diperbarui otomatis tiap 2 detik: status vote di ronde aktif.

    Hitung mundurnya sendiri berjalan di browser (jam_hitung_mundur) supaya tetap
    jalan tiap detik walau HP menunda pembaruan dari server.
    """
    voter = st.session_state.get("voter")
    round_id, _ = ronde_sekarang(INTERVAL_S)
    df = baca_votes(PATH_VOTES)
    ronde_ini = df[df["round_id"] == round_id] if not df.empty else df

    vote_saya = None
    if voter and not ronde_ini.empty:
        milik = ronde_ini[ronde_ini["voter"] == voter]
        if not milik.empty:
            vote_saya = milik.iloc[-1]["vote"]

    # Pengingat saat ronde baru dimulai dan voter belum vote
    if st.session_state.get("ronde_terakhir") != round_id:
        if st.session_state.get("ronde_terakhir") is not None and voter and vote_saya is None:
            st.toast("⏰ Ronde baru dimulai, silakan vote!")
        st.session_state["ronde_terakhir"] = round_id

    teks_ronde = f"Ronde {label_ronde(round_id, INTERVAL_S)}"
    if not voter:
        st.info("Pilih nama kamu dulu.")
    elif vote_saya:
        st.success(f"{teks_ronde}: vote kamu **{vote_saya}**. Tunggu ronde berikutnya.")
    else:
        st.warning(f"⏰ {teks_ronde}: **kamu belum vote. Silakan pilih di bawah.**")

    n_sudah = ronde_ini["voter"].nunique() if not ronde_ini.empty else 0
    st.caption(f"{n_sudah} dari {len(VOTERS)} anggota sudah vote di ronde ini.")


jam_hitung_mundur(INTERVAL_S)
panel_status()

belum_pilih_nama = not st.session_state.get("voter")
for label in LABEL_VALID:
    emoji, definisi = LABEL_INFO[label]
    with st.container(key=f"tombol_{label}"):
        st.button(f"{emoji} {label}", key=f"vote_{label}", width="stretch", disabled=belum_pilih_nama,
                  on_click=kirim_vote, args=(label, PATH_VOTES, SESSION_ID, INTERVAL_S))
    st.caption(definisi)

if "pesan" in st.session_state:
    st.toast(st.session_state.pop("pesan"))

with st.expander("📊 Pantau distribusi kelas (untuk koordinator)"):
    semua = baca_csv_sesi(RAW_DIR, "votes")
    if semua.empty:
        st.write("Belum ada vote.")
    else:
        ronde = hitung_label_ronde(semua, min_votes=2)
        ok = ronde[ronde["status"] == "ok"]
        st.write("**Ronde valid per kelas, semua sesi** (mode rata-rata: 1 ronde = 1 baris dataset)")
        total = ok["label"].value_counts().reindex(LABEL_VALID, fill_value=0)
        st.bar_chart(total, color="#4c6ef5")
        st.write("**Ronde valid per sesi x kelas**")
        st.dataframe(pd.crosstab(ok["session_id"], ok["label"]).reindex(columns=LABEL_VALID, fill_value=0)
                     if not ok.empty else pd.DataFrame(columns=LABEL_VALID))
        dibuang = ronde[ronde["status"] != "ok"]["status"].value_counts()
        if not dibuang.empty:
            st.caption("Ronde dibuang: " + ", ".join(f"{k} = {v}" for k, v in dibuang.items())
                       + " (seri, atau vote kurang dari 2)")
        st.caption("Jumlah akhir baris dataset dihitung oleh tools/merge_votes.py setelah digabung dengan data sensor.")
