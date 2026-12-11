# M10: Bahan Laporan

Dokumen ini adalah bahan untuk penulis laporan akhir `.docx`. Isinya mengikuti 14 bagian wajib di prompt M10. Setiap bagian berisi bahan yang sudah ada, tautan ke sumbernya di repo, dan bahan yang masih kurang.

**Aturan dari prompt M10 dan aturan lomba:**
- Bahasa Indonesia formal, kalimat jelas.
- Tidak menempel kode mentah. Logika dijelaskan dengan diagram alir atau pseudocode singkat.
- Tidak mengarang angka. Bahan yang belum ada ditulis **[PERLU DATA]** sampai datanya tersedia.
- Angka di laporan harus sama dengan yang tampil di video demo (M11).
- Tidak ada API key, password, atau kredensial di laporan.

Kutip angka dari dokumen sumber yang ditautkan, bukan dari ingatan. Jika angka di sini berbeda dengan dokumen sumber, yang benar adalah dokumen sumber. Status bahan per 2026-12-11.

## Bahan yang masih kurang

| Bahan | Untuk bagian | Siapa / dari mana |
| :--- | :--- | :--- |
| Nama lengkap dan NIM anggota | 1 | Tim. Ditulis langsung di `.docx`, tidak di repo publik. |
| Rujukan ilmiah dampak suhu pada belajar | 2 | Penulis laporan |
| Target angka (metrik, respons aktuator, latency) | 3 | Tim. Jika target ditetapkan setelah hasil keluar, tulis begitu. |
| Biaya alat dan nilai resistor LED yang dipakai | 4 | Tim |
| Foto wiring yang rapi | 6, 10 | Tim (syarat M1, rubrik hardware 20 %) |
| Gambar diagram alur | 7 | Penulis laporan, dari deskripsi di bagian 7 |
| Screenshot confusion matrix Edge Impulse (model kenyamanan dan model kamera) | 9 | Edge Impulse Studio |
| Hasil uji integrasi M8 lengkap dengan bukti | 10, 13 | Uji tim, dicatat di [`m8_rencana_uji.md`](m8_rencana_uji.md) |
| Screenshot dashboard (grafik historis) | 10 | Tim (syarat M6) |
| Latency end-to-end dan respons kipas dengan kamera | 3, 11 | Uji M8 (C3, C4, F4, F5) |
| Pembagian peran | 12 | Tim |
| Kondisi sesi yang tercatat "tidak dicatat" (cuaca, kipas ruangan, jumlah orang) | 5 | Hanya jika tim ingat pasti. Jika tidak, biarkan "tidak dicatat". |

## 1. Cover

- **Judul:** AURA (Adaptive User-Voted Room Atmosphere): Sistem Klasifikasi dan Kendali Kenyamanan Termal Ruang Kelas Berbasis *Occupant-Centric Edge AI* (TinyML) dan IoT. Sumber: [`README.md`](../README.md).
- **Acara:** Samsung Innovation Campus Batch 8, Stage 3 (AI: Crafting Thoughts for Machines).
- **Tim:** PAA, Institut Teknologi Bandung.
- **Anggota:** Faiz, Nabil, Alfin, Rafi. Nama lengkap dan NIM: **[PERLU DATA]**.

## 2. Latar belakang masalah

Bahan:
- Ruang kelas tanpa AC di iklim tropis bisa terasa panas atau gerah, dan itu mengganggu konsentrasi. Rujukan ilmiah: **[PERLU DATA]**.
- Kipas sering dibiarkan menyala saat kelas kosong. AURA hanya menyalakan kipas jika model memprediksi `PANAS` **dan** kamera mendeteksi ada orang.
- **Mengapa label dari vote, bukan ambang angka:** rasa nyaman dipengaruhi pakaian, aktivitas, dan aliran udara, yang tidak diukur sensor suhu-kelembapan. Di data ASHRAE, dari 1.586 titik suhu-RH yang punya lebih dari satu vote, 58 % votenya tidak sepakat ([`m4_edge_impulse.md`](m4_edge_impulse.md), bagian *Batas akurasi dari data ini*).
- **Mengapa ML, bukan if-else:** rentang suhu `NYAMAN` (19,0–37,0 °C) dan `PANAS` (20,8–39,4 °C) tumpang tindih 16,2 °C, jadi satu ambang suhu tidak cukup ([`m3_ringkasan_metrik.md`](m3_ringkasan_metrik.md), *Insight EDA*). Pada 173 baris data tim, model Edge Impulse mencapai akurasi 82,7 %, sedangkan aturan if-else terbaik 57,8 % (lihat bagian 9).

## 3. Tujuan proyek dan indikator keberhasilan

Tujuan (dari [`README.md`](../README.md)):
1. Mengklasifikasikan kenyamanan termal ruang kelas menjadi `NYAMAN`, `PANAS`, `LEMBAP` dengan model yang dilatih dari vote penghuni dan berjalan di ESP32.
2. Mendeteksi okupansi (`KOSONG` / `ADA_ORANG`) dengan model kedua yang berjalan di ESP32-CAM.
3. Menyalakan kipas hanya saat `PANAS` dan `ADA_ORANG`, berdasarkan dua hasil prediksi model.
4. Menampilkan data real-time di dashboard, dan sistem tetap berjalan walau internet putus.

Indikator yang sudah punya angka:

| Indikator | Hasil | Sumber |
| :--- | :--- | :--- |
| Akurasi / macro-F1 model kenyamanan (173 baris data tim) | 82,66 % / 0,829 | [`m4_edge_impulse.md`](m4_edge_impulse.md) |
| Akurasi model okupansi (data Testing `cam05_siang`, 80 foto) | 97,5 % (float32) | [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md) |
| Kipas mengikuti aturan `PANAS` + `ADA_ORANG` (okupansi dari PIR) | 70/70 pesan ON, 94/94 pesan `PANAS` + `KOSONG` OFF | [`m5_uji_firmware.md`](m5_uji_firmware.md) |
| Waktu inferensi model kenyamanan di ESP32 | rata-rata 0,843 ms (1.200 inferensi) | [`m8_rencana_uji.md`](m8_rencana_uji.md), F1 |
| Prediksi → LED | 2 siklus (±4 detik) | [`m8_rencana_uji.md`](m8_rencana_uji.md), F3 |

Target angka: **[PERLU DATA]**. Latency end-to-end dan respons kipas dengan kamera: **[PERLU DATA]** (uji M8).

## 4. Komponen hardware dan software

**Hardware** (sumber: [`m1_wiring.md`](m1_wiring.md), [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md)):

| Komponen | Spesifikasi | Fungsi |
| :--- | :--- | :--- |
| ESP32 DevKit V1 | WROOM-32, chip USB FT232R | Membaca sensor, menjalankan model kenyamanan, mengendalikan LED dan relay, MQTT |
| Modul DHT11 3-pin | | Suhu dan kelembapan |
| LED hijau, kuning, merah + resistor | Nilai resistor: **[PERLU DATA]** (220 Ω atau 330 Ω) | Indikator kelas |
| Modul 2 relay | JQC3F-05VDC-C, kontak 10 A 30 VDC, *active-LOW* | Saklar kipas |
| Kipas DC | NMB 3108KL-04W-B40, 12 V 0,23 A, dengan adaptor 12 V terpisah | Aktuator |
| ESP32-CAM AI-Thinker + ESP32-CAM-MB | Kamera OV2640, PSRAM | Model okupansi di board |
| PIR HC-SR501 | Okupansi cadangan jika kamera tidak mengirim data | Cadangan |
| OLED 0,96" SSD1306 (I2C) | | Tampilan lokal |
| Expansion board HW-777, breadboard, jumper | | Perakitan |

Biaya alat tambahan (batas lomba Rp1.000.000): **[PERLU DATA]**.

**Software:** Arduino IDE 2.3.10, core esp32 3.3.13, library DHT sensor (Adafruit) dan Adafruit SSD1306, Edge Impulse Studio (dua proyek: `AURA` untuk kenyamanan, `AURA_OKUPANSI` untuk kamera), Python 3.12.10 (pandas 3.1.2, scikit-learn 1.9.1, Streamlit 1.68.0, paho-mqtt 2.2.0), broker MQTT publik HiveMQ (`broker.hivemq.com`).

## 5. Dataset dan labeling

**Metode vote** (sumber: [`m2_protokol_data.md`](m2_protokol_data.md)):
- ESP32 membaca DHT11 tiap 2 detik dan mengirim data ke laptop. Logger menyimpannya ke CSV dengan waktu dari jam laptop.
- Empat anggota tim memberi vote lewat aplikasi Streamlit di HP: tombol `NYAMAN`, `PANAS`, `LEMBAP` dengan definisi singkat di bawahnya. Voter menilai ruangan, bukan sensor.
- Label tiap ronde = suara terbanyak. Ronde dibuang jika suaranya seri, vote kurang dari 2, atau data sensor di sekitar ronde kurang dari 3 pembacaan. Fitur = rata-rata suhu dan kelembapan di sekitar waktu ronde.

**Data tim** ([`data/labeled/dataset.csv`](../data/labeled/dataset.csv)): 173 baris dari 3 sesi.

| Sesi | `NYAMAN` | `PANAS` | `LEMBAP` | Total |
| :--- | ---: | ---: | ---: | ---: |
| S01_pagi | 16 | 0 | 0 | 16 |
| S02 | 35 | 37 | 49 | 121 |
| S03 | 0 | 19 | 17 | 36 |
| **Total** | **51** | **56** | **66** | **173** |

Jumlah vote per baris: 4 vote di 169 baris, 3 vote di 1 baris, 2 vote di 3 baris.

Contoh 5 baris:

| session_id | temperature | humidity | n_votes | label |
| :--- | ---: | ---: | ---: | :--- |
| S01_pagi | 26.00 | 65.33 | 4 | NYAMAN |
| S02 | 24.70 | 58.25 | 4 | NYAMAN |
| S02 | 34.20 | 34.00 | 4 | PANAS |
| S02 | 28.93 | 52.33 | 2 | LEMBAP |
| S03 | 27.47 | 59.33 | 4 | LEMBAP |

**Kondisi sesi** ([`data/sesi_log.csv`](../data/sesi_log.csv)). Semua sesi adalah uji prototipe, **bukan di ruang kelas**, dan ini wajib ditulis jelas:
- S01_pagi (2026-12-10, 10:59–11:45): di dalam ruangan.
- S02 (2026-12-10, 22:52–23:47): menurut tim, `NYAMAN` diambil di kamar anggota tim dengan AC menyala dan jendela dibuka, `LEMBAP` dengan jendela ditutup, `PANAS` di luar ruangan. Voter tahu kondisi yang sedang dibuat dan bisa melihat angka suhu di laptop. 19 ronde dibuang oleh filter lonjakan suhu.
- S03 (2026-12-11, 00:09–00:20): di luar ruangan. 3 ronde dibuang oleh filter lonjakan suhu.

**Data tambahan ASHRAE** (sumber: [`m3_dataset_ashrae.md`](m3_dataset_ashrae.md)): 12.324 baris dari ASHRAE Global Thermal Comfort Database II v2.1, 176 bangunan beriklim tropis tanpa AC penuh (Földváry Ličina et al., 2018, *Building and Environment* 142; Zenodo record 4993952, lisensi CC BY 4.0). Labelnya berasal dari vote sensasi termal asli responden: −1/0 → `NYAMAN`, +1 (agak hangat) → `LEMBAP`, +2/+3 → `PANAS`. ASHRAE tidak punya vote kelembapan, jadi `LEMBAP` di data ini berarti "agak hangat". Model kenyamanan akhir dilatih dengan data ASHRAE dan **diuji dengan 173 baris data tim**, yang tidak pernah dipakai melatih. Pembagian ini wajib dijelaskan, karena juri bisa mengira model dilatih dari data sensor tim.

**Dataset kamera** (sumber: [`m7_dataset_kamera.md`](m7_dataset_kamera.md)): 389 foto (192 `ADA_ORANG`, 197 `KOSONG`) dari 5 sesi dengan posisi kamera tetap. Training: `cam01_siang`, `cam01_malam`, `cam02_malam`, `cam03_malam`, `cam04_siang`. Testing: `cam05_siang` (lampu mati). Semua orang di foto sudah setuju. Foto tidak dipublikasikan.

## 6. Skema rangkaian

- Skematik: [`docs/figures/m1_skematik.svg`](figures/m1_skematik.svg).
- Pin map ESP32 dan alasan pemilihan tiap pin: [`m1_wiring.md`](m1_wiring.md), bagian 1.

| Fungsi | Pin ESP32 |
| :--- | :--- |
| DATA DHT11 | `GPIO4` |
| LED hijau / kuning / merah | `GPIO18` / `GPIO19` / `GPIO21` |
| Relay CH1 (kipas) | `GPIO26` |
| UART2 RX ← TX ESP32-CAM (`IO13`) | `GPIO16` |
| PIR OUT | `GPIO27` |
| OLED SDA / SCL | `GPIO32` / `GPIO33` |

- ESP32-CAM: `IO13` (TX) → `GPIO16` ESP32, GND disatukan, suplai 5V terpisah ([`m7_inferensi_kamera.md`](m7_inferensi_kamera.md)).
- Foto wiring rapi: **[PERLU DATA]**.

## 7. Alur sistem (deskripsi untuk digambar)

**Alur pembuatan model:**
Sensor DHT11 + vote penghuni (aplikasi di HP) → penggabungan per ronde → `dataset.csv` → cleaning, EDA, split per sesi, baseline scikit-learn (M3) → Edge Impulse (latih dan uji) → Arduino library → firmware ESP32.

**Alur saat berjalan:**
1. DHT11 → ESP32: baca suhu dan RH tiap 2 detik.
2. ESP32: model kenyamanan → smoothing → kelas `NYAMAN` / `PANAS` / `LEMBAP` / `TIDAK_DIKENAL`.
3. Kamera ESP32-CAM → model okupansi di ESP32-CAM → stabilisasi → baris teks `OCC,<label>,<confidence>` lewat UART → ESP32.
4. ESP32: keputusan kipas = kelas `PANAS` **dan** okupansi `ADA_ORANG` → relay kipas. LED sesuai kelas.
5. ESP32 → MQTT (JSON tiap 2 detik) → dashboard Streamlit (kartu real-time, grafik, metrik hemat energi).

Saran gambar: dua kotak model (ESP32 dan ESP32-CAM) diberi tanda "inferensi di edge", dan panah ke dashboard diberi keterangan "opsional, sistem tetap berjalan tanpa internet".

## 8. Penjelasan logika program

Ditulis dengan pseudocode atau diagram alir, bukan kode. Sumber: [`README.md`](../README.md), [`m5_uji_firmware.md`](m5_uji_firmware.md), [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md).

**Firmware ESP32 (`esp32_comfort`), setiap 2 detik:**
1. Baca DHT11. Gagal 1–2 kali: pakai nilai terakhir. Gagal terus: status `TIDAK_DIKENAL`.
2. Susun input model `[suhu, kelembapan]`, jalankan model Edge Impulse, ukur waktu inferensi.
3. Skor anomali di atas 0,30 → `TIDAK_DIKENAL`.
4. Smoothing: kelas baru berlaku jika muncul 3 kali berturut-turut dengan confidence minimal 0,4. Jika 3 prediksi beruntun tidak lagi mendukung kelas lama dan tidak ada kelas lain yang cukup yakin, status menjadi `TIDAK_DIKENAL`. Tujuannya mencegah relay kipas nyala-mati di batas kelas.
5. Okupansi: data ESP32-CAM jika masih segar (≤15 detik). Jika tidak, PIR sebagai cadangan. Tanpa keduanya: dianggap `ADA_ORANG` (fail-safe kenyamanan).
6. Kipas ON hanya jika kelas `PANAS` dan okupansi `ADA_ORANG`. Saat `TIDAK_DIKENAL`, kipas OFF. Keputusan ini memakai dua hasil prediksi model, bukan ambang nilai sensor.
7. LED: hijau `NYAMAN`, merah `PANAS`, kuning `LEMBAP`, ketiganya berkedip saat `TIDAK_DIKENAL`.
8. Kirim JSON ke MQTT. Jika WiFi atau broker putus, pesan disimpan di antrean (maks 50) dan dikirim ulang bertahap setelah tersambung. Loop tidak pernah menunggu koneksi.

**Firmware ESP32-CAM (`cam_occupancy`), sekitar tiap 6 detik (satu inferensi ±5,6 detik):**
1. Ambil foto 320×240, ubah ke 96×96 grayscale sesuai input model.
2. Jalankan model okupansi, dapatkan peluang `ADA_ORANG` dan `KOSONG`.
3. Stabilisasi: `ADA_ORANG` setelah 2 frame beruntun dengan peluang ≥ 0,6. `KOSONG` setelah 3 frame beruntun dengan peluang ≥ 0,6 **dan** minimal 15 detik sejak frame `ADA_ORANG` terakhir. Frame ragu mengulang hitungan.
4. Kirim satu baris `OCC,<label>,<confidence>` ke ESP32. Foto tidak disimpan atau dikirim ke mana pun, dan WiFi tidak dipakai.

Catatan: prompt M7 meminta smoothing mayoritas 3 prediksi terakhir dan inferensi tiap 3 detik. Firmware memakai aturan yang lebih ketat (2/3 frame + tahan 15 detik), supaya kipas tidak langsung mati saat orang diam atau sebentar tertutup. Inferensi tiap 3 detik tidak bisa dicapai, karena model float32 butuh ±5,6 detik per inferensi di ESP32-CAM (versi int8 lebih cepat, tapi akurasinya hanya 70 %). Kedua alasan ini perlu ditulis.

**Dashboard (`dashboard/app.py`):** klien MQTT berjalan di thread terpisah, data disimpan di `st.session_state`, tampilan diperbarui tiap 2 detik. Isinya: status device online/offline, kartu real-time, grafik suhu dan RH dengan penanda kelas, timeline kelas, menit kipas sengaja tidak dinyalakan (`PANAS` + `KOSONG`), tabel 20 data terakhir, dan unduh log CSV. Mode simulasi memutar ulang `dataset.csv` dengan model `comfort_rf.joblib` dan diberi label SIMULASI yang jelas.

## 9. Hasil training

**Baseline scikit-learn (M3)**, test set campuran ASHRAE + data tim (4.317 baris, split per sesi). Sumber: [`m3_ringkasan_metrik.md`](m3_ringkasan_metrik.md). Gambar confusion matrix: `docs/figures/m3_cm_*.png`.

| Model | Accuracy | Precision (macro) | Recall (macro) | F1 (macro) |
| :--- | ---: | ---: | ---: | ---: |
| Decision Tree (dipilih lewat cross-validation) | 0,575 | 0,503 | 0,515 | 0,506 |
| Random Forest | 0,560 | 0,499 | 0,509 | 0,500 |
| KNN | 0,571 | 0,480 | 0,456 | 0,463 |
| Aturan if-else terbaik | 0,499 | 0,418 | 0,453 | 0,428 |

**Model Edge Impulse akhir** (diuji dengan 173 baris data tim). Sumber: [`m4_edge_impulse.md`](m4_edge_impulse.md).

| Kelas | Precision | Recall | F1 |
| :--- | ---: | ---: | ---: |
| NYAMAN | 0,86 | 1,00 | 0,93 |
| PANAS | 0,79 | 0,82 | 0,81 |
| LEMBAP | 0,82 | 0,70 | 0,75 |
| Macro | 0,83 | 0,84 | 0,83 |

Akurasi 82,66 % (143/173). Confusion matrix (baris = vote, kolom = prediksi): `NYAMAN` [51, 0, 0], `PANAS` [0, 46, 10], `LEMBAP` [8, 12, 46].

Perbandingan di 173 baris yang sama: model Edge Impulse akhir 82,7 % / macro-F1 0,829; Decision Tree M3 78,6 % / 0,784; aturan if-else 57,8 % / 0,484.

Hal yang wajib ditulis jujur (rinciannya di [`m4_edge_impulse.md`](m4_edge_impulse.md)):
- Ada model v1 (akurasi 65,9 % di data tim). Keputusan melatih ulang diambil setelah hasil v1 terlihat. Pelatihan ulang dilakukan sekali dengan pengaturan yang sama, dan kedua hasil dilaporkan.
- Selang kepercayaan 95 % untuk 82,7 % pada n = 173 kira-kira ±6 poin. Data berasal dari 3 sesi uji prototipe.
- Kesalahan tersisa hampir semuanya `PANAS` ↔ `LEMBAP` di 29–32 °C, tempat vote S02 dan S03 bertentangan.

Perkiraan on-device dari Studio (ESP-EYE): inferensi 2 ms, RAM 1,3 KB, flash 11,8 KB.

**Model okupansi kamera** (MobileNetV1 96×96 0.25, grayscale, float32). Sumber: [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md).

| Data | Akurasi | Confusion matrix [ADA→ADA, ADA→KOS; KOS→ADA, KOS→KOS] |
| :--- | ---: | :--- |
| Validasi (acak dari sesi Training) | 96,8 % | [28, 1; 1, 32] |
| **Testing `cam05_siang` (80 foto, lampu mati, dipakai sekali)** | **97,5 %** | [38, 2; 0, 40] |

Precision / recall di data Testing: `ADA_ORANG` 1,000 / 0,950, `KOSONG` 0,952 / 1,000, AUC 1,000. Versi int8 hanya 70 % di data Testing, sehingga dipakai float32 sesuai aturan yang ditetapkan sebelum pengujian. Model v1 (20 epoch) underfit (validasi 79,0 %) dan dilatih ulang 60 cycles sebelum data Testing dipakai. Perkiraan Studio (ESP-EYE, float32): 2.664 ms, RAM 227 KB, flash 873 KB.

**Uji *static buffer* model kenyamanan** (syarat M4, 2026-12-11): ke-173 baris set Test dijalankan di ESP32 dan dibandingkan dengan hasil Studio. Kelas teratas sama **173 dari 173**, selisih skor kelas dan skor anomali paling besar 0,00001 (pembulatan). Jadi model di ESP32 berperilaku sama dengan model yang dievaluasi di Studio. Sumber: [`m4_edge_impulse.md`](m4_edge_impulse.md).

Masih kurang: screenshot confusion matrix dari Studio: **[PERLU DATA]**.

## 10. Hasil pengujian

Sumber: [`m8_rencana_uji.md`](m8_rencana_uji.md). Per 2026-12-11: 10 skenario lolos, 10 sebagian, 6 belum, belum ada bukti foto atau video. Bagian ini baru bisa ditulis setelah uji M8 selesai: **[PERLU DATA]**.

Yang sudah bisa dipakai: tabel keputusan kipas dari uji M5 ([`m5_uji_firmware.md`](m5_uji_firmware.md)):

| Label | Okupansi | Pesan | Kipas ON | Kipas OFF |
| :--- | :--- | ---: | ---: | ---: |
| `PANAS` | `ADA_ORANG` | 70 | 70 | 0 |
| `PANAS` | `KOSONG` | 94 | 0 | 94 |
| `NYAMAN` | `ADA_ORANG` | 75 | 0 | 75 |
| `NYAMAN` | `KOSONG` | 151 | 0 | 151 |

Okupansi saat uji itu berasal dari PIR, bukan kamera. Foto output dan screenshot dashboard: **[PERLU DATA]**.

Uji meja kamera saja (2026-12-11, ESP32-CAM belum disambung ke ESP32 utama, sumber [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md)):

| Kejadian | Hasil |
| :--- | :--- |
| Orang keluar, ruangan dikembalikan rapi | `KOSONG` ±17–23 detik setelah keluar |
| Orang masuk lagi | `ADA_ORANG` ±6–12 detik setelah masuk |
| Lonjakan `ADA_ORANG` dua frame saat ruangan kosong | Diredam, status tetap `KOSONG` |
| Orang keluar, tapi ada yang berubah di ruangan | Model memberi `ADA_ORANG` 0,54–0,71, status tidak pernah `KOSONG` (batasan dataset) |

## 11. Integrasi IoT dan AI

- **MQTT:** topic `sic8/aura/kelas01/telemetry` (JSON tiap 2 detik berisi waktu, suhu, kelembapan, label, confidence, peluang tiap kelas, skor anomali, okupansi dan sumbernya, status kipas, `inference_ms`). Topic `sic8/aura/kelas01/status`: `online` saat tersambung, dan Last Will `offline` dikirim broker jika ESP32 hilang. QoS 0, keepalive 15 detik, antrean offline 50 pesan.
- **UART:** ESP32-CAM → ESP32, 115200 baud, satu baris teks `OCC,<label>,<confidence>` per hasil.
- **Inferensi di edge:** kedua model berjalan di perangkat. Klasifikasi dan keputusan kipas tidak butuh internet.
- **Metrik edge model kenyamanan (ESP32):** waktu inferensi terukur rata-rata 0,843 ms (min 0,789, maks 1,084; 1.200 inferensi). Firmware versi terakhir 1.106.646 B (84 % flash, 2026-12-11 03:53). RAM global 78.084 B (23 %), tercatat pada versi sebelumnya (03:34) yang ukurannya hampir sama.
- **Metrik edge model okupansi (ESP32-CAM):** firmware 1.277.834 B (40 % dari 3 MB), RAM global 42.644 B (13 %), buffer gambar di PSRAM. Waktu inferensi di perangkat: `nn` rata-rata 5.640 ms (5.635–5.642 ms, 88 inferensi) ditambah `dsp` 16 ms, satu frame tiap ±6 detik. Ini ±2,1× lebih lambat dari perkiraan Studio (2.664 ms untuk ESP-EYE).
- **Latency end-to-end** (perubahan sensor → LED → dashboard): **[PERLU DATA]** (uji M8 F4 dan F5).

## 12. Pembagian peran

**[PERLU DATA]**: nama → tugas.

## 13. Kendala dan solusi

Sumber: tabel *Bug yang sudah ditemukan* di [`m8_rencana_uji.md`](m8_rencana_uji.md) (17 kendala per 2026-12-11), ditambah temuan dari uji M8 nanti. Kendala yang paling layak dibahas:
- Label `PANAS` tertahan saat model ragu, sehingga kipas tetap menyala → aturan smoothing diperbaiki.
- Pesan antrean hilang setelah WiFi kembali → pengiriman ulang dibuat bertahap.
- Relay tidak klik atau kipas diam karena sambungan → cara diagnosis sambungan relay.
- Relay menyala saat boot karena urutan inisialisasi pin di core ESP32 3.x.
- Model okupansi int8 turun ke 70 % → dipakai float32, dengan konsekuensi inferensi lebih lambat (±5,6 detik di ESP32-CAM).
- ESP32-CAM crash di inferensi pertama karena buffer gambar terlalu kecil untuk langkah potong-lalu-perkecil milik Edge Impulse → ditemukan dari backtrace, buffer diperbesar ke ukuran frame penuh.
- Ruangan yang berubah setelah orang keluar (kursi, barang) membuat kamera terus mendeteksi orang → dicatat sebagai batasan dataset, usulan menambah foto `KOSONG` yang tidak rapi.
- Data vote tim terbatas (3 sesi, bukan di ruang kelas) → ditambah data ASHRAE untuk melatih, dan data tim dipakai untuk menguji.

## 14. Pengembangan lanjutan

Bahan yang sudah tercatat di dokumen-dokumen repo:
- Mengambil data vote di ruang kelas sungguhan, dengan lebih banyak voter dan lebih banyak sesi, terutama di rentang 29–32 °C tempat `PANAS` dan `LEMBAP` tertukar.
- Menambah foto okupansi dengan beberapa orang, kondisi cahaya lain, dan ruangan kosong yang tidak rapi (kursi bergeser, barang tertinggal), lalu melatih model akhir dengan semua sesi.
- Mempercepat inferensi kamera (±5,6 detik), misalnya dengan model int8 yang dilatih ulang supaya akurasinya tidak turun, atau input yang lebih kecil.
- Menambahkan kekuatan sinyal WiFi (RSSI) ke telemetry untuk menyelidiki MQTT yang sering putus, dan mempertimbangkan QoS 1 atau broker sendiri.
- Asisten LLM (M9, opsional) di dashboard (`dashboard/app.py`): sudah diintegrasikan menggunakan REST API standar (`gemini` bawaan `gemini-3.5-flash-lite`, juga mendukung `groq` dan `openai`; uji 2026-12-11: `gemini-2.5-flash` ditolak untuk API key baru dengan HTTP 404, dan `gemini-3.5-flash` memotong jawaban karena token "berpikir" menghabiskan batas 700 token) dengan kredensial di `dashboard/.streamlit/secrets.toml` bagian `[llm]` (tidak di-commit). Alur data: saat pengguna menekan tombol analisis cepat atau mengirim pertanyaan, dashboard menyusun ringkasan telemetry nyata dari `st.session_state["log_df"]` (suhu, RH, label stabil + alasan smoothing, peluang kelas, okupansi, status kipas, tren jendela waktu, dan menit kipas dihemat) lalu mengirimkannya bersama instruksi sistem anti-halusinasi. Batasan: membutuhkan internet ke API penyedia LLM dan hanya berfungsi sebagai asisten analisis di dashboard — keputusan aktuator LED & kipas tetap 100 % dijalankan oleh Edge AI di ESP32 secara *offline-first*. Contoh tangkapan layar tanya-jawab: **[PERLU DATA]**.
