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
| **PIR HC-SR501** (`OUT`) | `GPIO27` | `VCC` → `VIN (5V)`, output 3.3V | Okupansi cadangan (sensor gerak) jika ESP32-CAM belum ada |
| **OLED 0.96" I2C** (`SDA`/`SCL`) | `GPIO32` / `GPIO33` | `VCC` → `3V3` | Status lokal: kelas, suhu, okupansi, kipas, WiFi/MQTT |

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
│   ├── hw_test_pir_oled/  # Uji PIR HC-SR501 + OLED 0.96" sebelum dipakai firmware M5
│   ├── data_logger/       # M2: Mode logging, JSON sensor tiap 10 detik lewat Serial
│   ├── esp32_comfort/     # M5: Inferensi Edge Impulse + aktuator + MQTT (Offline-First)
│   ├── cam_capture/       # M7: ESP32-CAM mengirim foto ke laptop untuk dataset okupansi
│   └── cam_occupancy/     # M7: inferensi okupansi di ESP32-CAM, kirim OCC lewat UART ke ESP32 utama
├── data/
│   ├── raw/               # Data mentah: sensor_<sesi>.csv dan votes_<sesi>.csv
│   ├── images/            # M7: foto KOSONG / ADA_ORANG (diabaikan git, berisi orang)
│   ├── labeled/           # Dataset berlabel (NYAMAN, PANAS, LEMBAP) + detail ronde + dataset_ashrae.csv
│   ├── external/          # Dataset publik mentah (ASHRAE DB II), diunduh sendiri, diabaikan git
│   ├── edge_impulse/      # Dataset siap unggah ke Edge Impulse Studio
│   └── sesi_log.csv       # Catatan kondisi tiap sesi pengambilan data
├── tools/                 # M2: logger Serial dan penggabung vote + sensor; M3: konversi ASHRAE; M4: unggah ke Edge Impulse; M7: pengambil foto & live preview ESP32-CAM
├── notebooks/             # M3: cleaning, EDA, split per sesi, ML vs aturan if-else
├── models/                # Artefak model terlatih (comfort_rf.joblib untuk mode simulasi)
├── dashboard/             # Aplikasi Streamlit: vote M2, lalu dashboard real-time MQTT + Mode Simulasi + AI
└── docs/                  # Dokumentasi wiring, pengujian, bahan laporan (M10), dan script video demo (M11)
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

## Analisis Data & Baseline ML (M3)

Notebook [`notebooks/m3_eda_baseline.ipynb`](notebooks/m3_eda_baseline.ipynb) membaca `data/labeled/dataset.csv`, lalu menjalankan cleaning, EDA, split train/test **per sesi**, perbandingan Decision Tree / Random Forest / KNN dengan `GroupKFold`, evaluasi di test set, dan perbandingan dengan baseline aturan if-else terbaik.

```powershell
.\.venv\Scripts\python.exe -m jupyter lab notebooks\m3_eda_baseline.ipynb
# atau jalankan tanpa membuka browser (hasil tersimpan di notebook):
.\.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute --inplace notebooks\m3_eda_baseline.ipynb
```

Keluaran: grafik dan confusion matrix di `docs/figures/m3_*.png`, `data/edge_impulse/train.csv` + `test.csv` (untuk M4), `models/comfort_rf.joblib` (untuk mode simulasi dashboard M6), dan tabel siap tempel di `docs/m3_ringkasan_metrik.md`. Jalankan ulang notebook setiap kali dataset bertambah.

**Dataset tambahan ASHRAE.** Karena waktu pengambilan sesi terbatas, notebook juga memakai ASHRAE Global Thermal Comfort Database II (CC BY 4.0). Labelnya diambil dari vote asli responden: −1/0 → NYAMAN, +1 → LEMBAP, +2/+3 → PANAS. Sesi AURA sendiri selalu masuk test. File mentahnya diunduh sendiri ke `data/external/ashrae_db2/`, lalu jalankan:

```powershell
.\.venv\Scripts\python.exe tools\ashrae_ke_aura.py   # menghasilkan data/labeled/dataset_ashrae.csv
```

Cara unduh, pemetaan label, sitasi, dan batasan yang wajib ditulis di laporan ada di [`docs/m3_dataset_ashrae.md`](docs/m3_dataset_ashrae.md).

Jika data asli masih kurang, notebook punya opsi **augmentasi data train** (bagian 4b, `AUGMENTASI = True`, default mati). Labelnya tetap dari vote asli, test set tetap 100 % data asli, dan augmentasi hanya dipakai jika skor cross-validation naik. Pemakaiannya ditulis otomatis di ringkasan metrik dan wajib disebut di laporan. Lihat urutan pilihannya di [`docs/m2_protokol_data.md`](docs/m2_protokol_data.md#jika-waktu-habis-dan-data-masih-kurang).

## Model Edge Impulse (M4)

Model kenyamanan dilatih di Edge Impulse Studio dari `data/edge_impulse/train.csv` + `test.csv` (hasil M3). Split per sesi dari M3 dipakai apa adanya: `train.csv` masuk kategori Training, `test.csv` masuk Test.

```powershell
Copy-Item .env.example .env                                          # isi EI_API_KEY (Studio > Dashboard > Keys)
.\.venv\Scripts\python.exe tools\upload_edge_impulse.py --cek        # periksa data tanpa mengunggah
.\.venv\Scripts\python.exe tools\upload_edge_impulse.py              # unggah (aman dijalankan ulang)
```

Nama proyek harus **`AURA`** supaya header library-nya `AURA_inferencing.h`. Desain impulse, pelatihan, dan deployment ada di [`docs/m4_edge_impulse.md`](docs/m4_edge_impulse.md).

Uji *static buffer*: sketch [`firmware/m4_static_buffer`](firmware/m4_static_buffer/m4_static_buffer.ino) menjalankan ke-173 baris set Test di ESP32. Hasilnya sama dengan Studio (173/173 kelas, selisih skor ≤ 0,00001).

## Firmware Inferensi (M5)

[`firmware/esp32_comfort/esp32_comfort.ino`](firmware/esp32_comfort/esp32_comfort.ino) menjalankan model Edge Impulse **di ESP32** tiap 2 detik: DHT11 → `run_classifier` → smoothing → LED + relay kipas → telemetry (Serial + MQTT).

| Perilaku | Nilai default (konstanta di bagian PARAMETER) |
| :--- | :--- |
| Smoothing | kelas baru berlaku jika muncul **3× berturut-turut** dengan confidence **≥ 0,4** (model M4 jarang yakin di atas 0,6). Kelas yang sedang berlaku **gugur** jika 3 prediksi beruntun memberi argmax lain dan tidak ada kelas lain yang cukup yakin (ditambahkan 2026-12-11 setelah uji kipas: sebelumnya PANAS tertahan sampai 26,5 °C) |
| `TIDAK_DIKENAL` | skor anomali > `AMBANG_ANOMALI` (0,30), DHT11 gagal 3× beruntun, atau model ragu (kelas lama gugur, belum ada kelas baru yang yakin) → ketiga LED berkedip, **kipas OFF**. Dashboard menuliskan penyebabnya di kartu kelas: `sensor gagal`, `anomali`, `model ragu · condong <kelas> <peluang>`, atau `menunggu 3× berturut` (baru menyala). Kondisi ragu sengaja **tidak** dialihkan ke kelas lain seperti `LEMBAP`, karena itu bukan keluaran model |
| Okupansi | prioritas: ESP32-CAM (baris UART `OCC,ADA_ORANG,0.93`, `camera`) → PIR HC-SR501 jika `PAKAI_PIR` (`pir`: `ADA_ORANG` selama ada gerakan dalam 60 detik terakhir (`PIR_TAHAN_MS`), 1 menit pertama `pir_warmup`) → `ADA_ORANG` (`default`/`timeout`). **PIR aktif** (`PAKAI_PIR = true`) sejak modul pengganti lolos uji 2026-12-11 (modul lama gagal 2026-12-10); lihat [`docs/m1_wiring.md`](docs/m1_wiring.md). |
| Layar OLED | kelas + confidence, suhu & kelembapan, okupansi + sumbernya, status kipas, WiFi/MQTT/antrean; diperbarui tiap siklus |
| Kipas | ON hanya jika label `PANAS` **dan** okupansi `ADA_ORANG` |
| Offline-first | WiFi/MQTT tidak memblokir loop; maks 50 pesan (±100 detik) disimpan saat offline lalu dikirim ulang bertahap ±1 pesan/detik (pesan diserahkan ke outbox esp-mqtt sedikit demi sedikit agar tidak kedaluwarsa setelah 30 detik); jika penuh, pesan tertua dibuang. Pesan beberapa detik sebelum putus terdeteksi bisa hilang (QoS 0) |

Langkah sebelum upload:
1. Salin `secrets.h.example` → `secrets.h`, isi WiFi dan MQTT.
2. Di Edge Impulse: **Deployment → Arduino library** → unduh `.zip` → Arduino IDE: *Sketch → Include Library → Add .ZIP Library*.
3. Sesuaikan baris `#include <AURA_inferencing.h>` dengan nama header library (nama proyek EI + `_inferencing.h`).
4. Library Manager: pasang **Adafruit SSD1306** (Adafruit GFX + BusIO ikut terpasang). Jika OLED tidak dipakai, ubah `#define PAKAI_OLED 1` menjadi `0`. `PAKAI_PIR` sekarang `true`. Jika PIR dilepas atau diganti, ubah ke `false` dan nyalakan lagi hanya setelah modulnya lolos sketch uji [`firmware/hw_test_pir_oled`](firmware/hw_test_pir_oled/hw_test_pir_oled.ino).
5. Board **ESP32 Dev Module**, port ESP32 (bukan Arduino Uno), lalu Upload. Buka Serial Monitor 115200.

Firmware ini sudah lolos uji compile (core esp32 3.3.13) dengan library Edge Impulse asli (2026-12-11) dan memakai 84 % flash pada partisi bawaan. Hasil uji di perangkat (uji kipas `PANAS` + okupansi, temuan dan perbaikan smoothing) ada di [`docs/m5_uji_firmware.md`](docs/m5_uji_firmware.md). Jika nanti flash penuh, pilih *Tools → Partition Scheme → Huge APP (3MB No OTA)*.

## Dashboard Real-time (M6)

```powershell
# MQTT live (butuh dashboard\.streamlit\secrets.toml bagian [mqtt])
.\.venv\Scripts\python.exe -m streamlit run dashboard\app.py
# Simulasi tanpa ESP32/broker: memutar ulang dataset.csv + models\comfort_rf.joblib
.\.venv\Scripts\python.exe -m streamlit run dashboard\app.py -- --mode simulasi
```

Hasil cek dashboard dengan data uji perangkat (2026-12-11) ada di [`docs/m5_uji_firmware.md`](docs/m5_uji_firmware.md#cek-dashboard-m6-dengan-data-uji-ini-2026-12-11).

Isi dashboard: status device/broker, kartu suhu-kelembapan-kelas-okupansi-kipas-`inference_ms`, grafik suhu & kelembapan bertanda kelas, timeline kelas, menit kipas sengaja tidak dinyalakan (`PANAS` + `KOSONG`), tabel 20 data terakhir, unduh log CSV, serta **Asisten AI (M9, opsional)** di bagian bawah halaman. Mode bisa diganti dari sidebar. Mode simulasi diberi label besar **MODE SIMULASI**, dan okupansinya juga disimulasikan (15 langkah ada orang, 8 langkah kosong).

**Asisten AI Dashboard (M9, opsional):** aktif otomatis jika `api_key` diisi pada bagian `[llm]` di `dashboard/.streamlit/secrets.toml` (mendukung `provider = "gemini"`, `"groq"`, atau `"openai"`, atau input API key sementara per sesi di sidebar). Asisten menerima ringkasan telemetry nyata dari dashboard (bacaan terbaru, tren suhu/RH, distribusi kelas, dan menit penghematan kipas) untuk menjawab pertanyaan pengguna tanpa mengarang angka. Keputusan LED & relay kipas tetap dijalankan 100 % oleh model Edge Impulse di ESP32 secara *offline-first*.

Opsi setelah `--`: `--mode mqtt|simulasi`, `--config <secrets.toml>`, `--dataset <csv>`, `--model <joblib>`, `--refresh <detik>`.

## Dataset Kamera Okupansi (M7, bagian 1)

Model okupansi di ESP32-CAM dilatih dari foto kelas asli berlabel `KOSONG` / `ADA_ORANG`. Firmware [`firmware/cam_capture`](firmware/cam_capture/cam_capture.ino) (board **AI Thinker ESP32-CAM**, upload lewat programmer ESP32-CAM-MB) mengirim foto JPEG 320×240 saat diminta, lalu [`tools/ambil_foto_cam.py`](tools/ambil_foto_cam.py) menyimpannya:

```powershell
.\.venv\Scripts\python.exe tools\ambil_foto_cam.py --list                       # cari port CH340 ESP32-CAM-MB
.\.venv\Scripts\python.exe tools\preview_cam.py --port COM9                     # live video (+ tombol flash) di browser untuk mengatur posisi kamera
.\.venv\Scripts\python.exe tools\ambil_foto_cam.py --port COM9 --uji            # 1 foto untuk cek posisi kamera
.\.venv\Scripts\python.exe tools\ambil_foto_cam.py --port COM9 --label ADA_ORANG --sesi S02_pagi
```

Foto disimpan di `data/images/<LABEL>/` dengan nama diawali label (Edge Impulse: *Upload data → Infer from filename*). Folder ini **tidak ikut di-commit** karena berisi orang. Aturan label, jumlah foto, dan izin orang yang terfoto ada di [`docs/m7_dataset_kamera.md`](docs/m7_dataset_kamera.md).

## Model Okupansi di ESP32-CAM (M7, bagian 2)

Firmware [`firmware/cam_occupancy`](firmware/cam_occupancy/cam_occupancy.ino) menjalankan model okupansi Edge Impulse langsung di ESP32-CAM (pengaturan kamera sama persis dengan `cam_capture`), lalu mengirim satu baris `OCC,<label>,<confidence>` per hasil inferensi (±6 detik) lewat `GPIO13` ke `GPIO16` ESP32 utama. Label sudah distabilkan di ESP32-CAM: `ADA_ORANG` setelah 2 frame yakin, `KOSONG` setelah 3 frame yakin dan 15 detik tanpa orang. Sebelum ada keputusan pertama tidak ada baris yang dikirim, jadi ESP32 utama tetap memakai PIR.

Pengaturan proyek Edge Impulse (`AURA_OKUPANSI`, terpisah dari model kenyamanan), wiring, cek urutan warna (perintah `W`), dan langkah uji ada di [`docs/m7_inferensi_kamera.md`](docs/m7_inferensi_kamera.md). Model v2 (MobileNetV1 0.25, grayscale 96×96, float32) mencapai akurasi 97,5 % pada sesi Testing `cam05_siang` (lampu mati, tidak ikut dilatih). Di ESP32-CAM satu inferensi ±5,6 detik. Sketch ini butuh file [`build_opt.h`](firmware/cam_occupancy/build_opt.h) di foldernya (batas buffer library dinaikkan). Hasil uji meja dan keterbatasannya ada di bagian 4 dokumen M7.

---

## Uji Integrasi (M8) dan Bahan Laporan (M10)

- Rencana uji integrasi, log hasil, cara mengambil bukti, dan daftar bug (bahan *Kendala & Solusi*): [`docs/m8_rencana_uji.md`](docs/m8_rencana_uji.md).
- Bahan laporan `.docx` per bagian (14 bagian), lengkap dengan sumber angka dan daftar bahan yang masih **[PERLU DATA]**: [`docs/m10_bahan_laporan.md`](docs/m10_bahan_laporan.md).
- Log Serial hasil uji: [`docs/log_uji/`](docs/log_uji/).

---

## Topik MQTT
Semua topik memakai satu **prefix** yang diatur di file konfigurasi (bukan di-*hard-code*):

| Topik | Isi |
| :--- | :--- |
| `<prefix>/telemetry` | JSON hasil tiap siklus: suhu, kelembapan, label, confidence, okupansi, status kipas, `inference_ms`, dll. |
| `<prefix>/status` | `online` saat tersambung, `offline` lewat *Last Will* (retained) |

Contoh satu pesan `<prefix>/telemetry` (dikirim firmware M5, dibaca dashboard M6):

```json
{"seq":128,"ts":1797310000,"uptime_ms":256004,"temperature":31.2,"humidity":58.0,"sensor_ok":true,
 "label":"PANAS","raw_label":"PANAS","confidence":0.912,
 "probs":{"NYAMAN":0.061,"PANAS":0.912,"LEMBAP":0.027},
 "anomaly_score":0.084,"occupancy":"ADA_ORANG","occupancy_source":"camera",
 "fan_on":true,"inference_ms":0.042,"pir_motion":false,"pir_idle_s":41}
```

`ts` = waktu Unix dari NTP (0 jika jam belum sinkron; dashboard lalu memakai waktu terima). `label` adalah hasil setelah smoothing (bisa `TIDAK_DIKENAL`), `raw_label` adalah argmax model saat itu. Nilai sensor gagal dikirim sebagai `null`. `occupancy_source` berisi `camera`, `pir`, `pir_warmup`, `default`, atau `timeout`; `pir_idle_s` = detik sejak gerakan terakhir (`null` jika belum ada).

Karena broker publik (mis. `broker.hivemq.com`) bisa dibaca siapa saja, gunakan prefix yang unik untuk tim, misalnya `sic8/<nama-tim>/kelas01`.

---

## Konfigurasi Kredensial (Keamanan)
Kredensial WiFi, Broker MQTT, dan API Key **dilarang** ditulis langsung di dalam source code:
1. **Firmware ESP32**: Salin `firmware/esp32_comfort/secrets.h.example` menjadi `secrets.h`.
2. **Dashboard Streamlit**: Salin `dashboard/.streamlit/secrets.toml.example` menjadi `secrets.toml`.
3. File `secrets.h` dan `secrets.toml` otomatis diabaikan oleh `.gitignore`.
