# M8: Rencana Uji Integrasi dan Log Bukti

Dokumen ini berisi rencana uji dan log M8 untuk sistem lengkap: DHT11 → ESP32 (model kenyamanan) → LED + relay kipas → MQTT → dashboard, ditambah ESP32-CAM (model okupansi) → UART → ESP32. Tabel uji ini nanti diringkas menjadi bagian **Hasil Pengujian** di laporan, dan daftar bug menjadi bagian **Kendala & Solusi**.

Kolom *Hasil aktual* yang sudah terisi berasal dari uji meja 2026-12-11 di [`m5_uji_firmware.md`](m5_uji_firmware.md), sebelum ESP32-CAM tersambung. Baris lain diisi tim setelah uji.

Aturan pengisian:
- Tulis hasil apa adanya, termasuk yang gagal. Uji yang gagal ditulis `Gagal` beserta dugaan penyebabnya. Ini bahan bagian Kendala & Solusi.
- Jangan mengubah firmware, ambang, atau model di tengah uji tanpa mencatatnya. Jika ada perubahan, ulangi uji yang terdampak.
- Status: **Lolos** (hasil sesuai harapan), **Sebagian** (ada hasil, tapi kondisinya belum sama dengan skenario, misalnya okupansi masih dari PIR), **Gagal**, **Belum**.
- Kolom *Bukti* diisi nama file foto, video, log, atau screenshot. M8 baru selesai jika setiap baris punya hasil aktual **dan** bukti.

## Ringkasan status (2026-12-11)

| Status | Jumlah | Skenario |
| :--- | ---: | :--- |
| Lolos | 10 | B2, D1, D2, D4, D5, E1, E4, F1, F2, F3 |
| Sebagian | 10 | A1, A2, B1, B3, B4, C1, C2, D3, E2, E5 |
| Belum | 6 | A3, C3, C4, E3, F4, F5 |
| Gagal | 0 | |

Belum ada satu pun skenario yang punya bukti **foto atau video**. Log Serial uji kamera (B4, F2) dan uji *static buffer* M4 sudah diarsipkan di [`log_uji/`](log_uji/). Log Serial dan MQTT uji M5 2026-12-11 masih tersimpan di laptop Alfin dan belum diarsipkan.

## Persiapan

- [ ] ESP32 utama (COM8) berisi `esp32_comfort` versi terbaru, dan ESP32-CAM berisi `cam_occupancy` dengan model okupansi asli.
- [ ] Wiring ESP32-CAM: `IO13` → `GPIO16` ESP32, GND disatukan, 5V dari suplai terpisah. ESP32-CAM dilepas dari board ESP32-CAM-MB, karena MB menutup `IO13`. Rinciannya ada di [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md).
- [ ] Kamera di posisi yang sama dengan saat pengambilan foto dataset M7. Model belajar dari sudut dan latar itu.
- [ ] Dashboard berjalan dengan `--mode mqtt`, broker dan prefix sama dengan firmware.
- [ ] Serial Monitor Arduino IDE (115200) dengan *timestamp* dinyalakan. Jam laptop disinkronkan (*Settings → Time & language → Sync now*), supaya waktu Serial, dashboard, dan video bisa dicocokkan.
- [ ] HP di tripod, perekam layar laptop siap, stopwatch.
- [ ] Hair dryer, kain basah yang sudah diperas.
- [ ] Kondisi awal **K0**: ruangan normal, label stabil (catat kelasnya), okupansi bersumber `camera`, kipas OFF, dashboard `DEVICE ONLINE`.

**Keselamatan:**
- Hair dryer pada setelan hangat atau rendah, dari jarak minimal ±30 cm, paling lama ±1 menit sekali semburan. Jangan arahkan terus ke kabel, relay, atau breadboard. DHT11 hanya dirancang untuk 0–50 °C.
- Kain basah tidak boleh menyentuh modul atau meneteskan air ke breadboard dan relay.
- Matikan adaptor 12V kipas sebelum memindah kabel.

## A. Perubahan input sensor

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| A1 | Ruangan normal | Kondisi K0, biarkan 2 menit tanpa diganggu. Catat suhu, RH, label, dan confidence. | Suhu dan RH stabil tanpa `SENSOR GAGAL`. Label stabil dan LED sesuai label. Kipas OFF jika label bukan `PANAS`. | 2026-12-11 03:34, setelah upload firmware perbaikan smoothing: 2 pesan pertama `TIDAK_DIKENAL`, lalu `NYAMAN` mulai pesan ke-3 (25,0–25,3 °C, 51–53 %RH, confidence 0,52–0,61). Kipas OFF. | Log Serial 2026-12-11 (belum diarsipkan). Video belum ada. | Sebagian |
| A2 | Sensor dihangatkan | Orang tetap di depan kamera. Arahkan hair dryer ke DHT11 ±30–60 detik, lalu matikan dan biarkan sensor dingin. | Suhu naik, argmax model menjadi `PANAS`, label `PANAS` setelah 3 prediksi beruntun, LED merah, kipas ON. Setelah dingin, label kembali (boleh lewat `TIDAK_DIKENAL` saat model ragu) dan kipas OFF. | Uji 2026-12-11 03:18–03:32 (sumber panas tidak dicatat, firmware sebelum perbaikan smoothing, okupansi dari PIR): label `PANAS` tercapai dua kali, 03:19:45 pada 34,2 °C dan 03:27:42 pada 35,7 °C. Dengan firmware setelah perbaikan hanya ada pengamatan dari tangkapan layar ±08:59–09:01 (log tidak direkam): `PANAS` berhenti di sekitar 30 °C, `TIDAK_DIKENAL` di ±28 °C, `NYAMAN` di 27 °C. | Log MQTT 03:18–03:32 (belum diarsipkan), tangkapan layar dashboard ±09:00. Video belum ada. | Sebagian |
| A3 | Kelembapan dinaikkan | Gantung kain basah ±5–10 cm dari DHT11 tanpa menyentuh modul, ±2–5 menit, lalu angkat kainnya. | RH naik, argmax `LEMBAP`, label `LEMBAP` setelah 3 prediksi beruntun, LED kuning, kipas OFF. | LED kuning menyala saat `LEMBAP`, menurut laporan tim (2026-12-11). Waktu, suhu, RH, dan cara membuat kondisi `LEMBAP` tidak dicatat. Log tidak direkam. | Tidak ada. | Belum |

**Risiko A3:** model akhir M4 dilatih 100 % dari data ASHRAE. Di sana, `LEMBAP` berasal dari vote "agak hangat" (TSV +1), bukan dari rasa lembap, karena ASHRAE tidak punya vote kelembapan (lihat [`m3_dataset_ashrae.md`](m3_dataset_ashrae.md)). Jadi menaikkan RH saja belum tentu menghasilkan `LEMBAP`. Coba A3 **sebelum** hari rekam video. Jika hasilnya bukan `LEMBAP`, tulis apa adanya dan bahas di laporan. Jangan mengubah model atau ambang demi video.

Pemanas membuat udara kering (RH turun sampai ±37 % saat pengamatan ±09:00), jadi kondisi `LEMBAP` tidak bisa diuji bersamaan dengan A2.

## B. Respons model

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| B1 | Prediksi sesuai kelas | Saat A1–A3, catat argmax mentah, confidence, dan label stabil dari Serial (bagian `model <argmax> <conf> -> <label>`). | A1: kelas sesuai kondisi ruangan. A2: `PANAS`. A3: `LEMBAP`. | A2 terpenuhi (lihat A2). A1 menghasilkan `NYAMAN`, tetapi kondisi ruangan saat itu tidak dinilai lewat vote. A3 belum. | Sama dengan A1–A3. | Sebagian |
| B2 | Confidence dan skor tercatat | Buka tabel 20 data terakhir di dashboard atau unduh log CSV-nya. | Setiap pesan berisi `label`, `confidence`, peluang tiap kelas, `anomaly_score`, `inference_ms`, `occupancy`, `occupancy_source`, `fan_on`. | Tercatat di semua pesan uji kipas 2026-12-11 03:18–03:32. Skor anomali maksimum 0,003 (ambang 0,30). | Log MQTT (belum diarsipkan). CSV dashboard belum diunduh. | Lolos |
| B3 | Model ragu → `TIDAK_DIKENAL` | Setelah A2, amati saat sensor mendingin. | Jika 3 prediksi beruntun memberi argmax selain kelas stabil dan tidak ada kelas yang cukup yakin, label menjadi `TIDAK_DIKENAL`: tiga LED berkedip, kipas OFF. | Dicek dengan memutar ulang log (63 pesan menjadi `TIDAK_DIKENAL`) dan satu pengamatan dari tangkapan layar ±09:00 (±28 °C, 44 %RH). Belum ada log dari perangkat. | Tangkapan layar ±09:00. | Sebagian |
| B4 | Okupansi dari kamera | Orang masuk dan keluar dari bidang pandang kamera. Amati Serial ESP32-CAM (lewat USB) dan dashboard. | Serial ESP32-CAM mencetak peluang `ADA_ORANG`/`KOSONG`, label, dan waktu `dsp`/`nn`. ESP32 utama menerima `OCC,<label>,<conf>`, dan dashboard menampilkan sumber `camera`. | Uji meja 2026-12-11 (ESP32-CAM masih di board MB, belum disambung ke ESP32 utama): Serial mencetak peluang, label, `dsp`/`nn`, dan 72 baris `OCC` terkirim. Ruangan rapi: keluar → `KOSONG` ±17–23 detik, masuk → `ADA_ORANG` ±6–12 detik. Saat ada yang berubah di ruangan setelah orang keluar, model terus memberi `ADA_ORANG` 0,54–0,71 dan status tidak pernah `KOSONG` (bug 17). Penerimaan `OCC` di ESP32 utama dan sumber `camera` di dashboard belum diuji. | Log 6 dan 7 di [`log_uji/m7_kamera_2026-12-11/`](log_uji/m7_kamera_2026-12-11/) | Sebagian |

## C. Respons aktuator

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| C1 | LED sesuai kelas | Amati LED saat A1–A3 dan saat `TIDAK_DIKENAL`. | `NYAMAN` hijau, `PANAS` merah, `LEMBAP` kuning, masing-masing hanya satu LED. `TIDAK_DIKENAL`: ketiganya berkedip. | Hijau, merah, dan berkedip dilihat tim (2026-12-11). Kuning menyala menurut laporan tim, tanpa log. | Belum ada foto atau video. | Sebagian |
| C2 | Kipas ON hanya saat `PANAS` + `ADA_ORANG` | Gabungkan A2 dengan orang di depan kamera, lalu dengan ruangan kosong. | `PANAS` + `ADA_ORANG` → ON. `PANAS` + `KOSONG` → OFF. Kelas lain → OFF apa pun okupansinya. | Dengan okupansi dari PIR (2026-12-11 03:18–03:32): `PANAS` + `ADA_ORANG` 70/70 pesan ON, `PANAS` + `KOSONG` 94/94 OFF, `NYAMAN` 226/226 OFF. Pada jendela ON pertama relay tidak klik karena sambungan; diperbaiki tim. | Log MQTT (belum diarsipkan). | Sebagian (ulang dengan sumber `camera`) |
| C3 | Kipas OFF saat orang keluar walau masih `PANAS` | Dari kondisi `PANAS` + `ADA_ORANG` + kipas ON, orang keluar dari bidang pandang kamera. Pertahankan `PANAS` dengan hair dryer sesekali. Ukur waktu dari orang keluar sampai kipas OFF. | Label tetap `PANAS`. Okupansi menjadi `KOSONG` setelah ≥3 frame KOSONG dan ≥15 detik sejak frame ADA terakhir, lalu kipas OFF di siklus berikutnya. Uji meja kamera saja (2026-12-11, ruangan rapi): `KOSONG` ±17–23 detik setelah orang keluar, ditambah ±2 detik sampai kipas OFF. Menit "kipas sengaja tidak dinyalakan" di dashboard bertambah. | Belum dengan kamera. Dengan PIR, `PANAS` + `KOSONG` pada 03:19:45–03:24:13 membuat kipas tetap OFF. | | Belum |
| C4 | Orang masuk lagi → kipas ON | Dari akhir C3, orang kembali ke bidang pandang kamera. | `ADA_ORANG` setelah 2 frame beruntun dengan P(ADA) ≥ 0,6 (uji meja: ±6–12 detik, karena satu frame ±6 detik), kipas ON di siklus berikutnya. Dalam gelap bisa lebih lambat. | Belum | | Belum |

C3 adalah adegan wajib video M11 dan harus direkam dalam satu adegan tanpa potong.

## D. Dashboard

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| D1 | Update real-time | Biarkan dashboard terbuka selama A1–A3. | Kartu suhu, RH, kelas, okupansi, kipas, dan `inference_ms` berubah tiap ±2 detik. Waktu update terakhir ikut berjalan. | Dashboard live 2026-12-11 sejak 03:04 menerima semua uji M5. Total kipas ON 2,3 menit, sama dengan 70 pesan × 2 detik. | Belum ada rekaman layar. | Lolos |
| D2 | Grafik berjalan | Amati grafik saat A2. | Grafik suhu dan RH bertambah, titik `PANAS` berwarna merah, timeline menampilkan blok tiap kelas termasuk `TIDAK_DIKENAL` (abu-abu). | Sesuai (2026-12-11): titik `PANAS` merah, blok `PANAS` dan `TIDAK_DIKENAL` tampil. | Screenshot belum disimpan. Ini juga syarat M6 untuk laporan. | Lolos |
| D3 | Status online/offline | Cabut daya ESP32 utama ±1 menit, lalu pasang lagi. | Saat dicabut: `DEVICE OFFLINE`, dari Last Will broker (setelah ±1,5 × keepalive 15 detik) atau dari peringatan "tidak ada telemetry > 30 detik". Setelah dipasang: `DEVICE ONLINE` lagi. | `DEVICE OFFLINE` muncul saat telemetry berhenti lebih dari 30 detik (2026-12-11). Pencabutan daya (jalur Last Will) belum diuji tersendiri. | Belum ada. | Sebagian |
| D4 | Metrik hemat energi | Saat C3, lihat kartu menit kipas sengaja tidak dinyalakan. | Nilainya bertambah selama `PANAS` + `KOSONG`. | 3,4 menit pada uji PIR 2026-12-11. Perekam mencatat 94 pesan (±3,1 menit), tetapi perekam kehilangan sebagian pesan, jadi angkanya sejalan. | Belum ada. | Lolos |
| D5 | Mode simulasi | Jalankan dashboard dengan `--mode simulasi`. | Label SIMULASI terlihat jelas, data berjalan, tanpa error. | Berjalan tanpa error setelah aturan smoothing diubah (2026-12-11): `TIDAK_DIKENAL` di 2 langkah awal, lalu `NYAMAN`. | Belum ada. | Lolos |

## E. Ketahanan

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| E1 | WiFi dimatikan | Matikan hotspot atau router ±1–2 menit saat kondisi stabil, lalu nyalakan lagi. | Serial menampilkan `WiFi putus`. Pembacaan, model, LED, dan kipas tetap berjalan tiap 2 detik. Antrean naik (maks 50). Setelah tersambung, antrean terkirim berurutan. | Lolos (2026-12-11, uji ulang setelah perbaikan antrean). WiFi mati 03:55:04 sampai ±03:57:16. Loop tetap tiap 2 detik. Antrean penuh 50, dan 18 pesan terlama dibuang sesuai rancangan. Setelah tersambung, antrean turun 50 → 0 dalam 82 detik. Perekam menerima 59 pesan berurutan tanpa celah, termasuk pesan yang menunggu 61 detik. Seq 65–101 tidak bisa diverifikasi karena perekam belum tersambung. | Log Serial dan MQTT 03:53–04:33 (belum diarsipkan). | Lolos |
| E2 | Broker mati atau tidak terjangkau | Broker publik `broker.hivemq.com` tidak bisa kita matikan. Pilih salah satu: (a) pakai broker lokal (mis. Mosquitto di laptop), lalu hentikan servisnya ±1 menit; atau (b) catat kejadian MQTT putus sendiri saat WiFi tetap tersambung. | Serial: `MQTT putus` sementara WiFi `ok`. Inferensi dan aktuator tetap berjalan. Antrean terkirim setelah tersambung. Dashboard `DEVICE OFFLINE`, lalu `ONLINE` lagi. | Cara (b), 2026-12-11: MQTT putus sendiri 10 kali dalam ±26 menit ("No PING_RESP"). Antrean dari putus singkat terkirim utuh (5, 6, dan 13 pesan), tetapi 3–9 pesan sebelum putus terdeteksi hilang (QoS 0). | Log Serial (belum diarsipkan). | Sebagian |
| E3 | ESP32-CAM dicabut | Saat okupansi bersumber `camera`, cabut 5V ESP32-CAM. Tunggu 1–2 menit, lalu pasang lagi. | Sampai 15 detik: okupansi masih nilai kamera terakhir. Setelah 15 detik: sumber pindah ke PIR (`pir`, karena `PAKAI_PIR` = true), `ADA_ORANG` selama 60 detik sejak gerakan terakhir. Tanpa PIR: sumber `timeout` dengan `ADA_ORANG` (fail-safe kenyamanan). Setelah dipasang lagi: sumber kembali `camera` begitu baris OCC pertama masuk (kamera perlu boot dan 2–3 frame stabil). | Belum | | Belum |
| E4 | DHT11 dicabut | Cabut kabel DATA DHT11 ±20 detik, lalu pasang lagi. | 1–2 kali gagal baca: memakai nilai terakhir. Setelah itu `SENSOR GAGAL` → `TIDAK_DIKENAL`, tiga LED berkedip, kipas OFF. Setelah dipasang, kembali normal. | Lolos (2026-12-11 03:37:47–03:38:09). 2 pesan memakai nilai terakhir, lalu `SENSOR GAGAL` / `TIDAK_DIKENAL` pada pesan [98]–[106], LED berkedip (dilihat tim), kipas OFF. Pesan [107] langsung `NYAMAN`. | Log Serial (belum diarsipkan). Video belum ada. | Lolos |
| E5 | ESP32 di-reset | Tekan tombol `EN` saat kipas OFF, lalu sekali lagi saat kipas ON. | Kipas tidak menyala sesaat saat boot. 2 pesan awal `TIDAK_DIKENAL`, kelas stabil mulai pesan ke-3. Status MQTT `online` lagi. Okupansi `pir_warmup` (`ADA_ORANG`) sampai baris OCC kamera masuk. | Boot setelah upload 03:34 (2026-12-11) sesuai harapan: `TIDAK_DIKENAL` 2 pesan, `NYAMAN` dari pesan ke-3, kipas OFF. Kipas tidak menyala sesaat saat reset sudah dicek dengan firmware `data_logger` (M1, 2026-12-10), belum dengan `esp32_comfort`. | Log Serial. | Sebagian |

Catatan E3: firmware mendahulukan PIR sebelum fail-safe `timeout`, jadi urutannya berbeda sedikit dari prompt M8 ("timeout lalu fail-safe"). Jika kabel PIR juga lepas, pull-down internal membuat PIR terbaca diam, sehingga okupansi menjadi `KOSONG` setelah 60 detik dan kipas tidak menyala walau `PANAS`.

## F. Latency

| No | Skenario | Langkah | Hasil yang diharapkan | Hasil aktual | Bukti foto/video | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| F1 | Inferensi model kenyamanan di ESP32 | Baca baris `[INFERENSI]` di Serial (dicetak tiap 30 siklus). | Perkiraan Studio (ESP-EYE): 2 ms. | 1.200 inferensi (2026-12-11 03:53–04:33): min 0,789 ms, rata-rata 0,843 ms, maks 1,084 ms. | Log Serial (belum diarsipkan). | Lolos |
| F2 | Inferensi model okupansi di ESP32-CAM | Catat waktu `dsp` dan `nn` dari Serial ESP32-CAM untuk ±20 inferensi. | Perkiraan Studio (ESP-EYE, float32): 2.664 ms, RAM 227 KB, flash 873 KB. Angka di perangkat bisa berbeda. | 88 inferensi (2026-12-11 15:43–15:59): `nn` 5.635–5.642 ms (rata-rata 5.640), `dsp` 16 ms, satu frame tiap ±6 detik. ±2,1× lebih lambat dari perkiraan Studio. Firmware 1.277.834 B (40 %), RAM global 42.644 B (13 %). | Log 3–7 di [`log_uji/m7_kamera_2026-12-11/`](log_uji/m7_kamera_2026-12-11/) | Lolos |
| F3 | Prediksi → LED (smoothing) | Dari Serial bertimestamp: waktu argmax mentah pertama berubah, lalu waktu label stabil berubah. | 2 siklus (±4 detik), karena kelas baru butuh 3 prediksi beruntun. | Dua transisi ke `PANAS` (2026-12-11, seq 189 → 191 dan 415 → 417): keduanya 2 siklus setelah argmax `PANAS` pertama, ±4 detik. | Log MQTT (belum diarsipkan). | Lolos |
| F4 | Perubahan sensor → LED | Dari video HP: waktu hair dryer dinyalakan sampai LED merah. | Tidak ada target. Hasilnya bergantung pada kecepatan DHT11 memanas, ditambah ±4 detik smoothing. Catat apa adanya. | Belum | | Belum |
| F5 | LED → dashboard | Bandingkan kolom `ts` (jam ESP32 dari NTP) dengan `diterima` (jam laptop) di log CSV dashboard, atau pakai video yang memperlihatkan LED dan layar sekaligus. | Beberapa detik (pengiriman MQTT ditambah refresh dashboard tiap 2 detik). Selisih jam ESP32 dan laptop bisa beberapa ratus ms, jadi cocokkan juga dengan video. | Belum. Rekaman MQTT uji M5 tidak menyimpan `ts`. | | Belum |

Waktu dari orang keluar sampai kipas OFF diukur di C3.

## Urutan uji yang disarankan

Urutan ini mengurangi bongkar-pasang:
1. Persiapan dan K0, lalu A1, B2, D1.
2. A2 bersama B1, C2, F3, F4, D2. Rekam video.
3. C3 dan C4 bersama D4. Rekam video dalam satu adegan tanpa potong.
4. A3 dan C1 (kuning).
5. E1, E2, E4, E5, lalu D3.
6. E3, B4, F2 (perlu Serial ESP32-CAM lewat USB).
7. Unduh log CSV dashboard, lalu isi F5.

## Cara mengambil bukti

- **Satu frame:** HP di tripod merekam breadboard (LED, relay, kipas) dan layar laptop (dashboard + Serial Monitor) sekaligus. Dengan begitu respons hardware dan dashboard terlihat bersamaan, dan latency bisa dihitung dari video.
- **Rekaman layar terpisah** (opsional, gambar lebih tajam): Snipping Tool Windows 11 (mode rekam) atau Xbox Game Bar (`Win + Alt + R`). Tepuk tangan di depan HP dan laptop di awal rekaman supaya kedua video mudah diselaraskan.
- **Jam terlihat:** nyalakan timestamp Serial Monitor. Dashboard menampilkan waktu update terakhir.
- **Nama file:** `M8-<No>_<YYYYMMDD>_<HHMM>`, mis. `M8-C3_20261212_0930.mp4`. Tulis nama file ini di kolom *Bukti*.
- **Tempat simpan:** video dan foto yang memperlihatkan wajah **tidak** masuk repo publik (sama seperti foto dataset M7). Simpan di drive tim. Screenshot dashboard tanpa wajah boleh disimpan di `docs/figures/`.
- **Log:** unduh log CSV dashboard setelah tiap blok uji, dan salin isi Serial Monitor ke file teks.
- Rekaman C3, A2, dan A3 sekaligus menjadi bahan adegan wajib video M11 (hair dryer → kipas ON, orang keluar → kipas OFF walau masih `PANAS`, kain basah → `LEMBAP`).

## Bug yang sudah ditemukan (bahan Kendala & Solusi)

| No | Gejala | Penyebab | Solusi | Status |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Relay ON terus sejak boot (sketch `data_logger`, 2026-12-10) | Di core arduino-esp32 3.x, `digitalWrite` sebelum `pinMode` diabaikan | Urutan `gpio_set_level` → `pinMode` → `digitalWrite` di semua sketch yang menyentuh relay | Selesai |
| 2 | Relay klik tapi kipas diam (2026-12-10) | Kabel beban di grup sekrup relay yang salah, atau pin dupont di terminal sekrup | Sambungan diperbaiki (cara diagnosisnya di [`m1_wiring.md`](m1_wiring.md)) | Selesai |
| 3 | Relay tidak klik padahal GPIO26 diperintah ON (uji kipas 2026-12-11) | Sambungan relay | Diperbaiki tim (rincian perbaikan tidak dicatat) | Selesai |
| 4 | Label `PANAS` tertahan saat model ragu, kipas ON sampai 26,8 °C | Smoothing: prediksi ragu (< 0,4) tidak bisa menggantikan kelas lama | Kelas stabil gugur ke `TIDAK_DIKENAL` setelah 3 argmax beruntun yang berbeda | Selesai, dicek dengan memutar ulang log. Belum diuji ulang di perangkat dengan log. |
| 5 | 11 dari 46 pesan antrean hilang setelah WiFi kembali | Antrean dipindah sekaligus ke outbox esp-mqtt, dan pesan yang menunggu > 30 detik di outbox dihapus tanpa pemberitahuan | Pesan dipindah bertahap, hanya selama isi outbox ≤ ±4 pesan | Selesai (uji ulang 03:55) |
| 6 | Pesan sesaat sebelum koneksi putus hilang | Sifat QoS 0: pesan dianggap terkirim begitu masuk socket | Butuh QoS 1 atau broker yang lebih stabil | Dicatat sebagai batasan |
| 7 | MQTT putus 10 kali dalam ±26 menit ("No PING_RESP") padahal WiFi tersambung | Belum diketahui; kemungkinan sinyal WiFi di ESP32 lemah atau broker publik | Usulan: tambahkan RSSI WiFi ke telemetry | Terbuka |
| 8 | Nilai "KOSONG" di kartu dashboard terpotong di layar 1366 px | Lebar kolom kartu | Lebar kolom diubah, label panjang memakai huruf lebih kecil | Selesai |
| 9 | `secrets.toml` dashboard tidak terbaca | File dibuat PowerShell 5.1 dengan BOM | Dibaca dengan encoding `utf-8-sig` | Selesai |
| 10 | Output PIR selalu HIGH, juga saat kubah ditutup | Modul lama kemungkinan rusak | Modul diganti, lolos uji 2026-12-11 | Selesai |
| 11 | Port COM8 hilang saat uji | Kabel USB ESP32 mudah tergeser | Kabel dipasang ulang; tidak ada perbaikan permanen yang dicatat | Dicatat |
| 12 | Model okupansi v1 underfit (validasi float32 79,0 %) | Pelatihan terlalu singkat (20 epoch) | Dilatih ulang 60 cycles **sebelum** data Testing dipakai | Selesai |
| 13 | Model okupansi int8 hanya 70 % di data Testing (float32 97,5 %) | Kuantisasi menggeser skor `ADA_ORANG` ke bawah | Dipakai float32, sesuai aturan yang ditetapkan sebelum pengujian. Akibatnya inferensi lebih lambat (perkiraan Studio ±2,7 detik, di perangkat ±5,6 detik) | Selesai |
| 14 | ESP32-CAM crash `assert failed: block_trim_free` di inferensi pertama, lalu reboot terus | Mode resize *fit shortest* memotong frame ke 240×240×3 di buffer tujuan sebelum diperkecil. Buffer hanya 96×96×3, meluap ±145 KB dan merusak heap | Buffer dibuat seukuran frame penuh (di PSRAM) | Selesai (uji 15:43) |
| 15 | ±33 baris `Failed to allocate persistent buffer` per inferensi di ESP32-CAM | Model butuh ±50 buffer tambahan, batas bawaan library 10 | `build_opt.h` di folder sketch: `-DEI_MAX_OVERFLOW_BUFFER_COUNT=64` | Selesai (0 error di 88 inferensi) |
| 16 | Urutan warna kamera terbalik (B > R di ruangan kosong) | `TUKAR_BGR=true` mengikuti contoh Edge Impulse, padahal di core 3.3.13 keluaran decoder sudah R,G,B | `TUKAR_BGR=false`. Dicek dengan warna ruangan kosong dibandingkan foto dataset | Selesai. Dampaknya kecil karena model memakai grayscale |
| 17 | Status kamera tidak pernah `KOSONG` setelah orang keluar (uji 15:50) | Ada yang berubah di ruangan setelah orang keluar. Foto `KOSONG` di dataset hanya berisi ruangan rapi, jadi model memberi `ADA_ORANG` lemah (0,54–0,71) | Usulan: tambah foto `KOSONG` dengan kursi bergeser dan barang tertinggal, lalu latih ulang. Untuk demo, kembalikan ruangan seperti semula setelah orang keluar | Dicatat sebagai batasan |

Tambahkan bug baru dari uji M8 ke tabel ini.

## Bug umum saat integrasi dan cara diagnosis

| Gejala | Yang dicek |
| :--- | :--- |
| Sumber okupansi tetap `pir`/`default` walau ESP32-CAM menyala | Buka Serial ESP32-CAM lewat USB: apakah ada baris `OCC,`? Kamera baru mengirim setelah status stabil pertama. Cek kabel `IO13` CAM ke `GPIO16` ESP32 (bukan ke `GPIO17`), GND disatukan, baud 115200 di kedua sisi. |
| ESP32-CAM reset berulang, Serial menampilkan `Brownout detector was triggered` | Suplai 5V kurang kuat atau kabel terlalu panjang. Pakai adaptor 5V terpisah yang cukup kuat dan kabel pendek, GND tetap disatukan. |
| `ERROR kamera gagal init` | Kabel pita kamera belum terkunci. Pastikan board **AI Thinker ESP32-CAM** dipilih. |
| `ERROR PSRAM tidak terdeteksi` | Board yang dipilih salah. Pilih AI Thinker ESP32-CAM. |
| Okupansi sering salah | Posisi kamera bergeser dari saat pengambilan dataset, atau cahaya jauh berbeda. Cek urutan warna dengan perintah `W`. |
| `SENSOR GAGAL` berulang | Kabel DATA DHT11 (`GPIO4`), pull-up, dan sambungan di expansion board (hanya kolom `S` yang tersambung ke GPIO). |
| Relay klik tapi kipas diam | Kabel beban di `COM`–`NO` relay yang benar, adaptor 12V menyala, polaritas kipas. |
| Kipas menyala sesaat saat boot | Urutan inisialisasi pin relay (bug no. 1). |
| Dashboard tidak menerima data | Broker, port, dan prefix topic sama di `secrets.h` dan `.streamlit/secrets.toml`. Dua klien dengan client ID sama akan saling memutus. |
| Dashboard `OFFLINE` padahal Serial berjalan | Lihat Serial: `MQTT putus` dan `antrean` naik berarti masalah jaringan atau broker, bukan firmware. |
| Upload gagal `Failed to connect` | ESP32: tahan tombol `BOOT` saat upload dimulai. ESP32-CAM di board MB: tahan `IO0`, tekan `RST`, lalu lepas. |
| Waktu `ts` bernilai 0 | Jam NTP ESP32 belum sinkron. Dashboard otomatis memakai waktu pesan diterima. |

## Setelah uji

Setelah semua baris terisi, tabel ini diringkas menjadi tabel **Hasil Pengujian** untuk laporan (bagian 10), dan tabel bug menjadi bagian **Kendala & Solusi** (bagian 13).
