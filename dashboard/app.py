"""
AURA M6 - Dashboard Streamlit (dashboard/app.py)

Sumber data:
  - MQTT live : telemetry ESP32 (firmware M5) dari topik <prefix>/telemetry dan status <prefix>/status.
  - SIMULASI  : memutar ulang data/labeled/dataset.csv seolah live, prediksi dengan models/comfort_rf.joblib.
                Dipakai saat broker/ESP32 tidak tersedia. Label SIMULASI tampil jelas di layar.

Jalankan dari folder repo:
    .\\.venv\\Scripts\\python.exe -m streamlit run dashboard\\app.py
Opsi setelah "--": --mode mqtt|simulasi  --config dashboard\\.streamlit\\secrets.toml
                   --dataset data\\labeled\\dataset.csv  --model models\\comfort_rf.joblib  --refresh 2

Broker dan prefix topik dibaca dari dashboard/.streamlit/secrets.toml bagian [mqtt] (tidak di-hard-code).
"""

import argparse
import json
import sys
import threading
import time
import tomllib
import uuid
from collections import deque
from datetime import datetime
from pathlib import Path

import altair as alt
import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
LABELS = ["NYAMAN", "PANAS", "LEMBAP"]
SEMUA_LABEL = LABELS + ["TIDAK_DIKENAL"]
WARNA = {"NYAMAN": "#2a9d3a", "PANAS": "#d62828", "LEMBAP": "#e0a800", "TIDAK_DIKENAL": "#868e96"}
MAKS_LOG = 3000          # jumlah pesan yang disimpan di memori dashboard
SMOOTH_N, SMOOTH_MIN_CONF = 3, 0.40   # sama dengan firmware M5 (dipakai di mode simulasi dan teks kartu)
AMBANG_ANOMALI = 0.30                 # sama dengan firmware M5: skor anomali di atasnya -> TIDAK_DIKENAL
CELAH_MAKS_S = 10        # celah data > 10 detik tidak dihitung ke metrik hemat energi

st.set_page_config(page_title="AURA – Dashboard Kenyamanan Kelas", page_icon="🌡️", layout="wide")
st.markdown("""
<style>
.aura-chip {display:inline-block;padding:.25rem .7rem;border-radius:999px;font-weight:700;color:#fff;margin-right:.4rem}
.aura-kelas {border-radius:.8rem;padding:.9rem 1rem;color:#fff;text-align:center}
.aura-kelas .nama {font-size:2.3rem;font-weight:800;line-height:1.1}
.aura-kelas .conf {font-size:1rem;opacity:.95}
.aura-sim {background:#7048e8;color:#fff;border-radius:.6rem;padding:.5rem .9rem;font-weight:800;font-size:1.1rem;text-align:center}
[data-testid="stMetricValue"] {font-size:1.8rem}
</style>
""", unsafe_allow_html=True)


# ==================== ARGUMEN & KONFIGURASI ====================
def baca_argumen() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["mqtt", "simulasi"], default=None)
    p.add_argument("--config", default=str(ROOT / "dashboard" / ".streamlit" / "secrets.toml"))
    p.add_argument("--dataset", default=str(ROOT / "data" / "labeled" / "dataset.csv"))
    p.add_argument("--model", default=str(ROOT / "models" / "comfort_rf.joblib"))
    p.add_argument("--refresh", type=float, default=2.0)
    args, _ = p.parse_known_args(sys.argv[1:])
    return args


def baca_config(path: Path) -> dict | None:
    """Ambil bagian [mqtt] dari secrets.toml. None jika file/bagian tidak ada."""
    if not path.exists():
        return None
    try:
        # utf-8-sig: file buatan PowerShell 5.1 / Notepad lama sering diawali BOM yang ditolak tomllib
        cfg = tomllib.loads(path.read_text(encoding="utf-8-sig")).get("mqtt")
    except tomllib.TOMLDecodeError as e:
        st.error(f"`{path}` tidak valid (format TOML): {e}")
        st.stop()
    if not cfg or not cfg.get("broker") or not cfg.get("topic_prefix"):
        return None
    return cfg


# ==================== MQTT (thread terpisah) ====================
class PenyimpanMqtt:
    """Menampung pesan dari thread paho-mqtt. Diakses Streamlit lewat snapshot() dengan lock."""

    def __init__(self, cfg: dict):
        import paho.mqtt.client as mqtt

        self.lock = threading.Lock()
        self.log: deque = deque(maxlen=MAKS_LOG)
        self.status_device, self.waktu_status = None, None
        self.tersambung, self.error = False, None
        self.prefix = cfg["topic_prefix"].rstrip("/")
        self.topik_tel, self.topik_status = f"{self.prefix}/telemetry", f"{self.prefix}/status"

        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"aura-dash-{uuid.uuid4().hex[:8]}")
        if cfg.get("username"):
            c.username_pw_set(cfg["username"], cfg.get("password") or None)
        c.on_connect, c.on_disconnect, c.on_message = self._on_connect, self._on_disconnect, self._on_message
        c.reconnect_delay_set(min_delay=1, max_delay=10)
        c.connect_async(cfg["broker"], int(cfg.get("port", 1883)), keepalive=30)
        c.loop_start()  # paho menjalankan jaringan + reconnect di thread sendiri
        self.client = c

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        with self.lock:
            self.tersambung = not reason_code.is_failure
            self.error = None if self.tersambung else str(reason_code)
        if self.tersambung:
            client.subscribe([(self.topik_tel, 0), (self.topik_status, 1)])

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        with self.lock:
            self.tersambung = False

    def _on_message(self, client, userdata, msg):
        sekarang = datetime.now()
        teks = msg.payload.decode("utf-8", errors="replace").strip()
        with self.lock:
            if msg.topic == self.topik_status:
                self.status_device, self.waktu_status = teks, sekarang
                return
            try:
                d = json.loads(teks)
            except json.JSONDecodeError:
                return
            d["diterima"] = sekarang
            self.log.append(d)

    def snapshot(self) -> tuple[list, dict]:
        with self.lock:
            return list(self.log), {"status": self.status_device, "waktu_status": self.waktu_status,
                                    "tersambung": self.tersambung, "error": self.error}


@st.cache_resource(show_spinner=False)
def mulai_mqtt(broker: str, port: int, username: str, password: str, prefix: str) -> PenyimpanMqtt:
    # Satu klien untuk semua tab browser; dibuat sekali selama server Streamlit hidup
    return PenyimpanMqtt({"broker": broker, "port": port, "username": username,
                          "password": password, "topic_prefix": prefix})


# ==================== SIMULASI ====================
@st.cache_resource(show_spinner=False)
def muat_model(path: str) -> dict:
    bundle = joblib.load(path)
    if not isinstance(bundle, dict):  # model polos tanpa bundle
        bundle = {"model": bundle, "fitur": ["temperature", "humidity"], "nama_model": type(bundle).__name__}
    bundle.setdefault("kelas", list(bundle["model"].classes_))
    return bundle


@st.cache_data(show_spinner=False)
def muat_dataset(path: str) -> pd.DataFrame:
    df = pd.read_csv(path).dropna(subset=["temperature", "humidity"])
    kunci = ["session_id", "timestamp"] if "timestamp" in df.columns else ["session_id"]
    return df.sort_values(kunci, kind="stable").reset_index(drop=True)  # tanpa timestamp: urutan file (kronologis)


def langkah_simulasi(df: pd.DataFrame, bundle: dict, sim: dict, kosong_berkala: bool) -> dict:
    """Ambil satu baris dataset, prediksi dengan model, lalu terapkan logika yang sama dengan firmware M5."""
    i = sim["idx"] % len(df)
    baris = df.iloc[i]
    X = pd.DataFrame([[baris[f] for f in bundle["fitur"]]], columns=bundle["fitur"])
    t0 = time.perf_counter()
    prob = bundle["model"].predict_proba(X)[0]
    inf_ms = (time.perf_counter() - t0) * 1000
    probs = {k: float(p) for k, p in zip(bundle["model"].classes_, prob)}
    mentah = max(probs, key=probs.get)

    # Smoothing seperti firmware: kelas baru berlaku setelah 3x berturut-turut dengan conf >= 0.4;
    # kelas stabil gugur (TIDAK_DIKENAL) jika 3 prediksi beruntun tidak mendukungnya
    if probs[mentah] < SMOOTH_MIN_CONF:
        sim["kandidat"], sim["hitung"] = None, 0
    elif mentah == sim["kandidat"]:
        sim["hitung"] += 1
    else:
        sim["kandidat"], sim["hitung"] = mentah, 1
    if sim["hitung"] >= SMOOTH_N:
        sim["stabil"] = sim["kandidat"]
    sim["tidak_dukung"] = 0 if mentah == sim["stabil"] else sim.get("tidak_dukung", 0) + 1
    if sim["tidak_dukung"] >= SMOOTH_N:
        sim["stabil"] = None
    label = sim["stabil"] or "TIDAK_DIKENAL"

    # Okupansi simulasi: pola tetap (15 langkah ada orang, 8 langkah kosong) untuk memperlihatkan
    # bahwa kipas tidak menyala saat kelas PANAS tetapi ruangan kosong
    kosong = kosong_berkala and (sim["langkah"] % 23) >= 15
    occ = "KOSONG" if kosong else "ADA_ORANG"
    sim["idx"] += 1
    sim["langkah"] += 1
    return {
        "seq": sim["idx"], "diterima": datetime.now(), "ts": 0,
        "temperature": float(baris["temperature"]), "humidity": float(baris["humidity"]), "sensor_ok": True,
        "label": label, "raw_label": mentah, "confidence": probs.get(label, 0.0), "probs": probs,
        "anomaly_score": None, "occupancy": occ, "occupancy_source": "simulasi",
        "fan_on": label == "PANAS" and occ == "ADA_ORANG",  # sama dengan aturan kipas di firmware
        "inference_ms": inf_ms,
        "sesi_sumber": baris["session_id"], "label_vote": baris["label"],
    }


# ==================== OLAH DATA ====================
def ke_dataframe(log: list) -> pd.DataFrame:
    if not log:
        return pd.DataFrame()
    df = pd.DataFrame(log)
    if "ts" not in df:
        df["ts"] = 0
    # Waktu = jam device (NTP) jika ada, selain itu waktu pesan diterima dashboard
    ts_angka = pd.to_numeric(df["ts"], errors="coerce").fillna(0)
    ts = pd.to_datetime(ts_angka, unit="s", utc=True).dt.tz_convert("Asia/Jakarta").dt.tz_localize(None)
    df["waktu"] = ts.where(ts_angka > 0, pd.to_datetime(df["diterima"]))
    for k in LABELS:
        df[f"prob_{k}"] = df["probs"].apply(lambda p, k=k: (p or {}).get(k) if isinstance(p, dict) else None)
    if "uptime_ms" in df:  # pesan kirim-ulang bisa dobel; buang yang sama persis
        df = df.drop_duplicates(subset=["seq", "uptime_ms"], keep="last")
    return df.sort_values("waktu").reset_index(drop=True)


def menit_saat(df: pd.DataFrame, kondisi: pd.Series) -> float:
    """Total menit selama kondisi benar; celah data > CELAH_MAKS_S detik tidak dihitung."""
    if len(df) < 2:
        return 0.0
    dt = df["waktu"].diff().dt.total_seconds().shift(-1).clip(lower=0, upper=CELAH_MAKS_S).fillna(0)
    return float(dt[kondisi].sum() / 60)


def menit_kipas_dihemat(df: pd.DataFrame) -> float:
    """Kelas PANAS tetapi ruangan KOSONG, sehingga kipas sengaja tidak dinyalakan."""
    kipas = df["fan_on"].astype(bool)
    return menit_saat(df, (df["label"] == "PANAS") & (df["occupancy"] == "KOSONG") & ~kipas)


def keterangan_kelas(a: pd.Series) -> str:
    """Teks kecil di bawah label pada kartu kelas. Untuk TIDAK_DIKENAL, sebutkan penyebabnya
    dengan urutan yang sama dengan firmware M5: sensor gagal, anomali, atau model ragu."""
    conf = a.get("confidence")
    conf = 0.0 if conf is None or pd.isna(conf) else conf
    mentah = a.get("raw_label", "-")
    p_mentah = (a.get("probs") or {}).get(mentah) if isinstance(a.get("probs"), dict) else None
    p_txt = f" {p_mentah:.0%}" if p_mentah is not None else ""
    if a["label"] == "TIDAK_DIKENAL":
        sensor_ok = a.get("sensor_ok", True)
        sensor_ok = True if sensor_ok is None or (isinstance(sensor_ok, float) and pd.isna(sensor_ok)) else bool(sensor_ok)
        anom = a.get("anomaly_score")
        if not sensor_ok:
            return "sensor gagal (DHT11 tidak terbaca)"
        if anom is not None and not pd.isna(anom) and anom > AMBANG_ANOMALI:
            return f"anomali {anom:.2f} > {AMBANG_ANOMALI:.2f} · model {mentah}{p_txt}"
        if p_mentah is not None and p_mentah < SMOOTH_MIN_CONF:
            return f"model ragu · condong {mentah}{p_txt}"
        # baru menyala / kelas lama baru gugur: menunggu SMOOTH_N prediksi yakin berturut-turut
        return f"menunggu {SMOOTH_N}× berturut · {mentah}{p_txt}"
    if mentah == a["label"]:
        return f"confidence {conf:.0%}"
    # smoothing masih menahan kelas lama sampai kelas baru muncul 3x berturut-turut
    return f"ditahan smoothing · model sekarang {mentah}{p_txt}"


def chip(teks: str, warna: str) -> str:
    return f'<span class="aura-chip" style="background:{warna}">{teks}</span>'


def grafik(df: pd.DataFrame) -> None:
    skala = alt.Scale(domain=SEMUA_LABEL, range=[WARNA[k] for k in SEMUA_LABEL])
    warna = alt.Color("label:N", scale=skala, title="Prediksi")
    tip = [alt.Tooltip("waktu:T", format="%H:%M:%S"), "temperature:Q", "humidity:Q", "label:N",
           alt.Tooltip("confidence:Q", format=".2f"),
           "occupancy:N", "fan_on:N"]
    kiri, kanan = st.columns(2)
    for kolom, fitur, judul, garis in [(kiri, "temperature", "Suhu (°C)", "#495057"),
                                       (kanan, "humidity", "Kelembapan (%RH)", "#1c7ed6")]:
        dasar = alt.Chart(df).encode(x=alt.X("waktu:T", title=None, axis=alt.Axis(format="%H:%M:%S")))
        lapis = (dasar.mark_line(color=garis, strokeWidth=2).encode(
                     y=alt.Y(f"{fitur}:Q", title=judul, scale=alt.Scale(zero=False)))
                 + dasar.mark_circle(size=55, opacity=0.9).encode(y=f"{fitur}:Q", color=warna, tooltip=tip))
        kolom.altair_chart(lapis.properties(height=260, title=f"{judul} dengan penanda kelas prediksi"),
                           width="stretch")
    tl = df[["waktu", "label"]].copy()
    tl["akhir"] = tl["waktu"].shift(-1).fillna(tl["waktu"].iloc[-1] + pd.Timedelta(seconds=2))
    tl["baris"] = "kelas"
    st.altair_chart(alt.Chart(tl).mark_rect().encode(
        x=alt.X("waktu:T", title=None, axis=alt.Axis(format="%H:%M:%S")), x2="akhir:T",
        y=alt.Y("baris:N", title=None, axis=None),
        color=alt.Color("label:N", scale=skala, legend=None),
        tooltip=[alt.Tooltip("waktu:T", format="%H:%M:%S"), "label:N"],
    ).properties(height=120, title="Timeline kelas prediksi (warna sama dengan legenda di atas)"), width="stretch")


# ==================== HALAMAN ====================
args = baca_argumen()
cfg = baca_config(Path(args.config))
ada_model = Path(args.model).exists() and Path(args.dataset).exists()

with st.sidebar:
    st.header("⚙️ Sumber data")
    pilihan = ["MQTT live", "Simulasi"]
    awal = 0 if (args.mode == "mqtt" or (args.mode is None and cfg)) else 1
    mode = st.radio("Mode", pilihan, index=awal, key="mode")
    if cfg:
        st.caption(f"Broker `{cfg['broker']}:{cfg.get('port', 1883)}`  \nPrefix `{cfg['topic_prefix']}`")
    else:
        st.caption(f"Konfigurasi MQTT belum ada di `{args.config}`. Salin dari `secrets.toml.example`.")
    sesi_awal = None
    if mode == "Simulasi" and ada_model:
        daftar_sesi = list(dict.fromkeys(muat_dataset(args.dataset)["session_id"]))
        sesi_awal = st.selectbox("Putar mulai dari sesi", daftar_sesi,
                                 help="Pilih sesi yang panas untuk memperlihatkan kipas ON/OFF saat demo.")
    if mode == "Simulasi":
        kosong_berkala = st.checkbox("Simulasikan ruangan kosong berkala", value=True,
                                     help="Okupansi simulasi: 15 langkah ADA_ORANG lalu 8 langkah KOSONG, berulang.")
        if st.button("🔄 Ulang simulasi", width="stretch"):
            st.session_state.pop("sim", None)
            st.session_state.pop("log_sim", None)
    jendela_menit = st.slider("Rentang grafik (menit terakhir)", 1, 60, 10)
    st.caption(f"Refresh otomatis tiap {args.refresh:g} detik.")

st.title("🌡️ AURA · Kenyamanan Termal Kelas")

if mode == "MQTT live" and not cfg:
    st.error("Mode MQTT butuh `dashboard/.streamlit/secrets.toml` berisi bagian [mqtt]. Pilih Simulasi atau isi konfigurasinya.")
    st.stop()
if mode == "Simulasi" and not ada_model:
    st.error(f"Mode simulasi butuh `{args.dataset}` dan `{args.model}`. Jalankan notebook M3 dulu.")
    st.stop()


@st.fragment(run_every=args.refresh)
def panel_live() -> None:
    if mode == "Simulasi":
        df_data, bundle = muat_dataset(args.dataset), muat_model(args.model)
        sim = st.session_state.get("sim")
        if sim is None or sim.get("sesi") != sesi_awal:  # mulai ulang dari baris pertama sesi terpilih
            mulai = int(df_data.index[df_data["session_id"] == sesi_awal][0]) if sesi_awal else 0
            sim = {"idx": mulai, "langkah": 0, "kandidat": None, "hitung": 0, "stabil": None, "sesi": sesi_awal}
            st.session_state["sim"] = sim
            st.session_state["log_sim"] = deque(maxlen=MAKS_LOG)
        log = st.session_state["log_sim"]
        log.append(langkah_simulasi(df_data, bundle, sim, kosong_berkala))
        info = {"status": "simulasi", "tersambung": True, "error": None}
        log = list(log)
    else:
        penyimpan = mulai_mqtt(cfg["broker"], int(cfg.get("port", 1883)), cfg.get("username", ""),
                               cfg.get("password", ""), cfg["topic_prefix"])
        log, info = penyimpan.snapshot()

    df = ke_dataframe(log)
    st.session_state["log_df"] = df  # data terakhir disimpan di session_state

    # ---------- Header status ----------
    if mode == "Simulasi":
        st.markdown('<div class="aura-sim">🧪 MODE SIMULASI · memutar ulang dataset.csv, bukan data sensor live</div>',
                    unsafe_allow_html=True)
        status_html = chip("SIMULASI", "#7048e8")
    else:
        online = info["status"] == "online"
        status_html = chip("DEVICE ONLINE" if online else ("DEVICE OFFLINE" if info["status"] else "STATUS BELUM ADA"),
                           "#2a9d3a" if online else "#d62828")
        status_html += chip("BROKER TERHUBUNG" if info["tersambung"] else "BROKER TERPUTUS",
                            "#1c7ed6" if info["tersambung"] else "#868e96")
    terakhir = df["diterima"].max() if not df.empty else None
    umur = (datetime.now() - terakhir).total_seconds() if terakhir is not None else None
    teks_update = "belum ada data" if terakhir is None else f"{terakhir:%H:%M:%S} ({umur:.0f} detik lalu)"
    if mode == "MQTT live":
        status_html += chip("MQTT LIVE", "#343a40")
    st.markdown(f"{status_html} &nbsp; Update terakhir: **{teks_update}**", unsafe_allow_html=True)
    if mode == "MQTT live" and info.get("error"):
        st.warning(f"Koneksi broker gagal: {info['error']}")
    if mode == "MQTT live" and umur is not None and umur > 30:
        st.warning("Tidak ada telemetry baru lebih dari 30 detik. Cek ESP32 dan WiFi.")

    if df.empty:
        st.info(f"Menunggu telemetry di topik `{cfg['topic_prefix']}/telemetry` ..." if mode == "MQTT live"
                else "Menyiapkan simulasi ...")
        return

    a = df.iloc[-1]
    # ---------- Kartu real-time ----------
    k1, k2, k3, k4, k5, k6 = st.columns([0.8, 0.8, 1.45, 1.25, 0.75, 0.8])  # cukup untuk "NYAMAN" dan "🚪 KOSONG" di layar 1366 px
    k1.metric("Suhu", "–" if pd.isna(a["temperature"]) else f"{a['temperature']:.1f} °C")
    k2.metric("Kelembapan", "–" if pd.isna(a["humidity"]) else f"{a['humidity']:.0f} %")
    ket = keterangan_kelas(a)
    ukuran = "" if len(str(a["label"])) <= 6 else ' style="font-size:1.35rem"'  # TIDAK_DIKENAL muat satu baris
    k3.markdown(f'<div class="aura-kelas" style="background:{WARNA.get(a["label"], "#868e96")}">'
                f'<div class="nama"{ukuran}>{a["label"]}</div><div class="conf">{ket}</div></div>',
                unsafe_allow_html=True)
    k4.metric("Okupansi", "👥 ADA" if a["occupancy"] == "ADA_ORANG" else "🚪 KOSONG",
              help="ADA = ADA_ORANG. Sumber: camera = model ESP32-CAM; pir = sensor gerak HC-SR501 (cadangan, "
                   "ADA selama ada gerakan dalam 60 detik terakhir, PIR_TAHAN_MS di firmware); pir_warmup = PIR baru menyala; "
                   "default/timeout = tidak ada sumber, dianggap ada orang.")
    diam = a.get("pir_idle_s")
    k4.caption(f"sumber: {a.get('occupancy_source', '-')}"
               + ("" if diam is None or pd.isna(diam) else f" · gerak terakhir {diam:.0f} dtk lalu"))
    k5.metric("Kipas", "🌀 ON" if bool(a["fan_on"]) else "⏸️ OFF")
    inf = a.get("inference_ms")
    k6.metric("Inferensi", "–" if inf is None or pd.isna(inf) else f"{inf:.2f} ms",
              help="Simulasi: waktu prediksi model scikit-learn di laptop. Live: waktu run_classifier di ESP32.")

    # ---------- Grafik historis ----------
    batas = df["waktu"].max() - pd.Timedelta(minutes=jendela_menit)
    grafik(df[df["waktu"] >= batas])

    # ---------- Hemat energi + ringkasan ----------
    m1, m2, m3 = st.columns(3)
    hemat = menit_kipas_dihemat(df)
    m1.metric("⚡ Kipas sengaja tidak dinyalakan", f"{hemat:.1f} menit",
              help="Total waktu kelas PANAS tetapi ruangan KOSONG, sejak dashboard mulai mencatat.")
    m2.metric("🌀 Kipas menyala", f"{menit_saat(df, df['fan_on'].astype(bool)):.1f} menit")
    m3.metric("Pesan tercatat", f"{len(df)}")
    if mode == "Simulasi" and "sesi_sumber" in a:
        st.caption(f"Simulasi baris ke-{int(a['seq'])} dari sesi `{a['sesi_sumber']}` (label vote asli: {a['label_vote']}). "
                   "Okupansi pada mode simulasi juga disimulasikan.")

    # ---------- Tabel + unduh ----------
    kolom = ["waktu", "temperature", "humidity", "label", "confidence", "occupancy", "occupancy_source",
             "fan_on", "inference_ms", "anomaly_score"]
    tampil = df[[k for k in kolom if k in df]].tail(20).iloc[::-1]
    st.dataframe(tampil, hide_index=True, width="stretch",
                 column_config={"confidence": st.column_config.NumberColumn(format="%.2f"),
                                "inference_ms": st.column_config.NumberColumn(format="%.3f")})
    st.download_button("⬇️ Unduh log CSV", df.drop(columns=["probs"], errors="ignore").to_csv(index=False),
                       file_name=f"aura_log_{datetime.now():%Y%m%d_%H%M%S}.csv", mime="text/csv",
                       on_click="ignore")


panel_live()
