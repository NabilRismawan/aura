# AURA — Adaptive User-Voted Room Atmosphere

> **Samsung Innovation Campus (SIC) Batch 8 — Stage 3**  
> Sistem Klasifikasi dan Kendali Kenyamanan Termal Ruang Kelas Berbasis *Occupant-Centric Edge AI (TinyML)* & IoT.

---

## Deskripsi Proyek
**AURA** (*Adaptive User-Voted Room Atmosphere*) mengklasifikasikan kenyamanan termal ruang kelas menjadi tiga kondisi (**`NYAMAN`**, **`PANAS`**, dan **`LEMBAP`**) menggunakan model Machine Learning yang dilatih dari **data voting nyata penghuni kelas** (bukan aturan ambang batas `if-else` statis). Model di-deploy langsung ke **ESP32** menggunakan **Edge Impulse** dengan arsitektur **offline-first**, sehingga inferensi dan kendali aktuator tetap berjalan meskipun koneksi WiFi atau broker MQTT terputus.

---

## Pemetaan Hardware & Pin (ESP32 DevKit V1)

| Komponen | Pin ESP32 | Tegangan / Catatan | Fungsi |
| :--- | :--- | :--- | :--- |
| **DHT11 (3-pin)** | `GPIO4` | `VCC` → `3V3`, `GND` → `GND` | Sensor suhu & kelembapan udara |
| **LED Hijau** | `GPIO18` | + Resistor `220 Ω` | Indikator prediksi **`NYAMAN`** |
| **LED Kuning** | `GPIO19` | + Resistor `220 Ω` | Indikator prediksi **`LEMBAP`** |
| **LED Merah** | `GPIO21` | + Resistor `220 Ω` | Indikator prediksi **`PANAS`** |
| **Relay 1-Channel** | `GPIO26` | `VCC` → `VIN (5V)`, `GND` → `GND` | Aktuator lampu (menyala **hanya** saat **`PANAS`**) |

> **Catatan Keamanan Boot Relay:** Modul relay umumnya bersifat *Active-LOW*. Seluruh firmware AURA menginisialisasi register output `GPIO26` ke `HIGH` sebelum `pinMode(OUTPUT)` untuk mencegah lampu berkedip sesaat ketika ESP32 baru dinyalakan.

---

## Struktur Direktori

```text
aura/
├── firmware/
│   ├── hw_test/           # Tahap 1: Sketch uji fungsi DHT11, 3 LED, dan Relay
│   ├── data_logger/       # Tahap 2: Pengiriman data JSON sensor tiap 10 detik
│   └── esp32_comfort/     # Firmware utama: Inferensi Edge Impulse + MQTT (Offline-First)
├── data/
│   ├── raw/               # Data mentah pembacaan sensor & hasil voting
│   ├── labeled/           # Dataset bersih berlabel (NYAMAN, PANAS, LEMBAP)
│   └── edge_impulse/      # Dataset siap unggah ke Edge Impulse Studio
├── notebooks/             # Cleaning, EDA, dan evaluasi model ML vs Rule-Based
├── models/                # Artefak model terlatih
└── dashboard/             # Aplikasi Streamlit real-time MQTT + Mode Simulasi + AI
```

---

## Konfigurasi Kredensial (Keamanan)
Kredensial WiFi, Broker MQTT, dan API Key **dilarang** ditulis langsung di dalam source code:
1. **Firmware ESP32**: Salin `firmware/esp32_comfort/secrets.h.example` menjadi `secrets.h`.
2. **Dashboard Streamlit**: Salin `dashboard/.streamlit/secrets.toml.example` menjadi `secrets.toml`.
3. File `secrets.h` dan `secrets.toml` otomatis diabaikan oleh `.gitignore`.
