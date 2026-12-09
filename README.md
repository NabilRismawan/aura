# AURA — Adaptive User-Voted Room Atmosphere

> **Samsung Innovation Campus (SIC) Batch 8 — Stage 3**  
> Sistem Klasifikasi dan Kendali Kenyamanan Termal Ruang Kelas Berbasis *Occupant-Centric Edge AI (TinyML)* & IoT.

---

## Deskripsi Proyek
**AURA** (*Adaptive User-Voted Room Atmosphere*) mengklasifikasikan kenyamanan termal ruang kelas tanpa AC menjadi tiga kondisi (**`NYAMAN`**, **`PANAS`**, dan **`LEMBAP`**) menggunakan model Machine Learning yang dilatih dari **data voting nyata penghuni kelas** (bukan aturan ambang batas `if-else` statis). Model di-deploy langsung ke **ESP32** menggunakan **Edge Impulse** dengan arsitektur **offline-first**, sehingga inferensi dan kendali aktuator tetap berjalan meskipun koneksi WiFi atau broker MQTT terputus.

Model kedua berjalan di **ESP32-CAM** untuk mendeteksi okupansi (**`KOSONG`** / **`ADA_ORANG`**) langsung di board, lalu hanya mengirim labelnya ke ESP32 utama lewat UART. **Kipas hanya menyala jika kelas `PANAS` dan ruangan `ADA_ORANG`.** Kedua syarat itu adalah hasil prediksi model, bukan ambang nilai sensor.

```text
DHT11 -> ESP32 (inferensi Edge Impulse) -> LED + relay kipas -> MQTT -> Dashboard Streamlit (+ LLM opsional)
ESP32-CAM (model okupansi) -> UART -> ESP32
```

---

## Pemetaan Hardware & Pin (ESP32 DevKit V1)

| Komponen | Pin ESP32 | Tegangan / Catatan | Fungsi |
| :--- | :--- | :--- | :--- |
| **DHT11 (modul 3-pin)** | `GPIO4` | `VCC` → `3V3`, `GND` → `GND` (pull-up sudah ada di modul) | Sensor suhu & kelembapan udara |
| **LED Hijau** | `GPIO18` | + Resistor `220 Ω` ke `GND` | Indikator prediksi **`NYAMAN`** |
| **LED Kuning** | `GPIO19` | + Resistor `220 Ω` ke `GND` | Indikator prediksi **`LEMBAP`** |
| **LED Merah** | `GPIO21` | + Resistor `220 Ω` ke `GND` | Indikator prediksi **`PANAS`** |
| **Relay CH1 (`IN1`)** | `GPIO26` | `VCC` → `VIN (5V)`, `GND` → `GND` | Kipas, menyala **hanya** saat **`PANAS`** dan **`ADA_ORANG`** |
| **UART2 RX** ← TX ESP32-CAM | `GPIO16` | Logika 3.3V, `GND` disatukan | Menerima label okupansi (dipakai mulai M7) |
| **UART2 TX** → RX ESP32-CAM | `GPIO17` | Logika 3.3V, opsional | Cadangan (dipakai mulai M7) |

- **Kipas** mendapat daya dari **suplai terpisah** dan disambung lewat kontak `COM`–`NO` relay CH1, **bukan** dari pin `3V3`/`VIN` ESP32. Jika modul relay 2-channel, CH2 dibiarkan sebagai cadangan.
- **Pin yang sengaja dihindari:** `GPIO6–11` (flash), `GPIO34–39` (input-only), `GPIO0/2/5/12/15` (strapping saat boot), dan `GPIO1/3` (Serial USB).
- **Skematik rangkaian:** [`docs/figures/m1_skematik.svg`](docs/figures/m1_skematik.svg).
- Daftar barang, langkah rakit dan uji bertahap, alasan pemilihan tiap pin, tabel wiring lengkap, checklist keselamatan relay & kipas, serta tips foto wiring ada di [`docs/m1_wiring.md`](docs/m1_wiring.md).

> **Catatan Keamanan Boot Relay:** Modul relay umumnya bersifat *Active-LOW*. Seluruh firmware AURA menginisialisasi register output `GPIO26` ke `HIGH` sebelum `pinMode(OUTPUT)` untuk mencegah kipas menyala sesaat ketika ESP32 baru dinyalakan.

---

## Struktur Direktori

```text
aura/
├── firmware/
│   ├── hw_test/           # M1: Sketch uji fungsi DHT11, 3 LED, dan relay kipas
│   ├── data_logger/       # M2: Mode logging, JSON sensor tiap 10 detik lewat Serial
│   └── esp32_comfort/     # M5: Inferensi Edge Impulse + aktuator + MQTT (Offline-First)
├── data/
│   ├── raw/               # Data mentah: sensor_<sesi>.csv dan votes_<sesi>.csv
│   ├── labeled/           # Dataset berlabel (NYAMAN, PANAS, LEMBAP) + detail ronde
│   ├── edge_impulse/      # Dataset siap unggah ke Edge Impulse Studio
│   └── sesi_log.csv       # Catatan kondisi tiap sesi pengambilan data
├── tools/                 # M2: logger Serial dan script penggabung vote + sensor
├── notebooks/             # Cleaning, EDA, dan evaluasi model ML vs Rule-Based
├── models/                # Artefak model terlatih
├── dashboard/             # Aplikasi Streamlit: vote M2, lalu dashboard real-time MQTT + Mode Simulasi + AI
└── docs/                  # Dokumentasi wiring, pengujian, dan bahan laporan
    └── figures/           # Confusion matrix, grafik EDA, foto wiring, screenshot dashboard
```

---

## Setup Python

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Pengambilan Data (M2)

Label dataset berasal dari vote kenyamanan anggota tim lewat HP, bukan dari ambang angka. Ringkasnya, dengan ID sesi yang sama di kedua perintah:

```powershell
# Terminal 1: simpan data sensor dari ESP32 (firmware data_logger)
.\.venv\Scripts\python.exe tools\serial_logger.py --port COM8 --session S01_pagi
# Terminal 2: aplikasi vote, dibuka dari HP di WiFi yang sama
.\.venv\Scripts\python.exe -m streamlit run dashboard\vote_app.py --server.address 0.0.0.0 -- --session S01_pagi
# Setelah sesi: gabungkan menjadi data/labeled/dataset.csv
.\.venv\Scripts\python.exe tools\merge_votes.py
```

Protokol lengkap, rencana sesi, dan perhitungan jumlah baris ada di [`docs/m2_protokol_data.md`](docs/m2_protokol_data.md).

---

## Topik MQTT
Semua topik memakai satu **prefix** yang diatur di file konfigurasi (bukan di-*hard-code*):

| Topik | Isi |
| :--- | :--- |
| `<prefix>/telemetry` | JSON hasil tiap siklus: suhu, kelembapan, label, confidence, okupansi, status kipas, `inference_ms`, dll. |
| `<prefix>/status` | `online` saat tersambung, `offline` lewat *Last Will* |

Karena broker publik (mis. `broker.hivemq.com`) bisa dibaca siapa saja, gunakan prefix yang unik untuk tim, misalnya `sic8/<nama-tim>/kelas01`.

---

## Konfigurasi Kredensial (Keamanan)
Kredensial WiFi, Broker MQTT, dan API Key **dilarang** ditulis langsung di dalam source code:
1. **Firmware ESP32**: Salin `firmware/esp32_comfort/secrets.h.example` menjadi `secrets.h`.
2. **Dashboard Streamlit**: Salin `dashboard/.streamlit/secrets.toml.example` menjadi `secrets.toml`.
3. File `secrets.h` dan `secrets.toml` otomatis diabaikan oleh `.gitignore`.
