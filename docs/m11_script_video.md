# M11: Naskah & Storyboard Video Demo AURA

Dokumen ini berisi naskah lengkap (*script*), pembagian adegan (*storyboard*), dan checklist teknis perekaman video presentasi & demonstrasi **AURA (*Adaptive User-Voted Room Atmosphere*)** untuk **Samsung Innovation Campus (SIC) Batch 8 — Stage 3**.

> **Aturan Konsistensi Laporan & Video (Wajib):**
> - Seluruh angka metrik di naskah ini diambil langsung dari dokumen sumber repositori ([`m3_ringkasan_metrik.md`](m3_ringkasan_metrik.md), [`m4_edge_impulse.md`](m4_edge_impulse.md), [`m5_uji_firmware.md`](m5_uji_firmware.md), [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md), dan [`m8_rencana_uji.md`](m8_rencana_uji.md)) agar **100 % sama dengan laporan akhir (M10)**.
> - **Adegan 5C (`PANAS` + orang keluar → kipas otomatis `OFF`)** wajib direkam dalam **satu adegan utuh tanpa potong (*one-take / no cut*)**.
> - Jangan pernah memperlihatkan isi file `.env`, `secrets.h`, atau `secrets.toml` di layar saat merekam.

---

## Ringkasan Struktur Video (Target Durasi: ±5 Menit 30 Detik)

| Segmen | Waktu | Topik Utama | Pembicara (Saran) |
| :--- | :--- | :--- | :--- |
| **1. Hook & Masalah** | `0:00 – 0:45` | Masalah kenyamanan kelas tanpa AC & pemborosan kipas + mengapa bukan `if-else` | **Faiz** |
| **2. Solusi & Arsitektur** | `0:45 – 1:30` | Konsep AURA: 2 model Edge AI (ESP32 + ESP32-CAM), *offline-first*, privasi kamera | **Nabil** |
| **3. Dataset & Pelatihan AI** | `1:30 – 2:25` | Aplikasi vote HP (`vote_app`), ASHRAE DB II, hasil ML vs `if-else`, model kamera | **Alfin** |
| **4. Hardware & Wiring** | `2:25 – 2:55` | Tampilan rakitan fisik ESP32, DHT11, 3 LED, OLED, PIR, Relay + Kipas 12V, ESP32-CAM | **Rafi** |
| **5. Live Demo Integrasi** | `2:55 – 4:30` | Demo `NYAMAN` → Hair dryer `PANAS` (Kipas ON) → **One-take orang keluar (Kipas OFF)** → Masuk lagi → Uji Offline WiFi & Cabut Sensor | **Rafi & Nabil** |
| **6. Dashboard & Asisten LLM** | `4:30 – 5:05` | Grafik *real-time*, metrik hemat energi, Mode Simulasi, dan tanya-jawab Asisten AI (M9) | **Faiz** |
| **7. Evaluasi Jujur & Penutup** | `5:05 – 5:30` | Ringkasan capaian, keterbatasan prototipe, pengembangan lanjutan, dan salam penutup | **Semua / Alfin** |

*(Pembagian nama pembicara dapat disesuaikan dengan kesepakatan Tim PAA).*

---

## Checklist Persiapan Sebelum Syuting (Anti-Gagal)

1. **Sinkronisasi Jam:** Sinkronkan jam laptop (*Settings → Time & language → Sync now*) dan aktifkan *timestamp* di Arduino Serial Monitor (`115200 baud`).
2. **Posisi Kamera Rekaman (1 Frame Lebar):** Gunakan HP di tripod yang menangkap **breadboard (LED, OLED, relay, kipas 12V)** sekaligus **layar laptop (Dashboard Streamlit + Serial Monitor)** dalam satu bidang gambar untuk membuktikan latensi secara nyata.
3. **Kunci Sukses Adegan Orang Keluar (`C3`):** Model kamera dilatih pada ruangan kosong yang rapi. Saat peraga berdiri dan keluar dari pandangan ESP32-CAM, **kembalikan posisi kursi/meja seperti keadaan kosong semula** agar kamera tidak tertahan di `ADA_ORANG` lemah (lihat temuan Bug 17 di [`m7_inferensi_kamera.md`](m7_inferensi_kamera.md)).
4. **Uji Dahulu Adegan `LEMBAP` (`A3`):** Coba kain basah diperas (±5–10 cm dari DHT11) sebelum rekaman utama. Jangan meneteskan air ke rangkaian.
5. **Keselamatan Pemanas:** Gunakan *hair dryer* setelan rendah/hangat dari jarak **minimal ±30 cm** paling lama ±30–60 detik agar DHT11 dan kabel aman.

---

## Naskah Lengkap per Segmen

### SEGMEN 1 — Hook & Latar Belakang Masalah (`0:00 – 0:45`)

- **Visual di Layar:**
  - `0:00–0:15`: Cuplikan suasana ruang kelas / ruang belajar tanpa AC yang terasa gerah, diikuti cuplikan kipas angin yang tetap berputar di ruangan kosong. Teks judul muncul:  
    **AURA — Adaptive User-Voted Room Atmosphere | Tim PAA — Institut Teknologi Bandung | SIC Batch 8 Stage 3**.
  - `0:15–0:45`: Tampilkan grafik scatter EDA [`docs/figures/m3_scatter_suhu_rh.png`](figures/m3_scatter_suhu_rh.png) dan perbandingan [`docs/figures/m3_ml_vs_aturan.png`](figures/m3_ml_vs_aturan.png).
- **Teks Overlay Kunci:**
  - *Tumpang tindih suhu NYAMAN vs PANAS: 16,2 °C (19,0–37,0 °C vs 20,8–39,4 °C)*
  - *58 % vote pada titik suhu-RH yang sama tidak sepakat → if-else statis tidak cukup*
- **Narasi (Faiz):**
  > "Di Indonesia, sebagian besar ruang kelas tidak memiliki AC. Udara panas dan lembap menurunkan konsentrasi belajar, sementara kipas angin sering dibiarkan terus menyala saat kelas sudah kosong sehingga memboroskan listrik.  
  > Kebanyakan proyek IoT mencoba menyelesaikan ini hanya dengan aturan `if-else`, misalnya kipas menyala jika suhu di atas 30 derajat. Padahal, dari analisis kami pada lebih dari 12 ribu data kenyamanan termal bangunan tropis, rentang suhu kelas **NYAMAN** dan **PANAS** saling tumpang tindih selebar **16,2 derajat Celcius**! Kenyamanan manusia bersifat adaptif dan bergantung pada kombinasi suhu serta kelembapan.  
  > Karena itu, kami membangun **AURA — Adaptive User-Voted Room Atmosphere**: sistem kendali kenyamanan ruang kelas berbasis **dua model Edge AI** yang belajar langsung dari **suara penghuni**."

---

### SEGMEN 2 — Arsitektur Sistem & Keunggulan Edge AI (`0:45 – 1:30`)

- **Visual di Layar:**
  - Tampilkan diagram alir sistem (atau skematik [`docs/figures/m1_skematik.svg`](figures/m1_skematik.svg)) yang memperlihatkan jalur:
    1. `DHT11` → `ESP32 Utama` (Model Kenyamanan Edge Impulse) → `3 LED + OLED + Relay Kipas 12V`
    2. `ESP32-CAM` (Model Okupansi Edge Impulse) → `UART (OCC,label,conf)` → `ESP32 Utama`
    3. `ESP32 Utama` → `MQTT` → `Dashboard Streamlit + Asisten AI (LLM)`
- **Teks Overlay Kunci:**
  - *Dual Edge AI: Inferensi 100 % di Mikrokontroler (Offline-First)*
  - *Kipas ON hanya jika: Prediksi = PANAS DAN Okupansi = ADA_ORANG*
  - *Privasi Terjaga: ESP32-CAM tidak menyimpan/mengirim foto ke internet*
- **Narasi (Nabil):**
  > "AURA menjalankan **dua model TinyML** langsung di perangkat keras tanpa bergantung pada cloud.  
  > Pertama, **ESP32 utama** membaca sensor suhu dan kelembapan DHT11 tiap 2 detik, lalu menjalankan model Edge Impulse untuk mengklasifikasikan kondisi menjadi **NYAMAN**, **LEMBAP**, atau **PANAS**.  
  > Kedua, **ESP32-CAM** menjalankan model visi komputer MobileNetV1 langsung di board untuk mendeteksi apakah ruangan **ADA_ORANG** atau **KOSONG**. Demi menjaga privasi kelas, tidak ada satu pun foto yang disimpan atau dikirim ke internet—ESP32-CAM hanya mengirimkan satu baris teks status okupansi ke ESP32 utama melalui kabel UART.  
  > Relay kipas **hanya akan menyala** jika kedua model sepakat: ruangan diprediksi **PANAS** dan **ADA_ORANG**. Seluruh sistem bersifat **offline-first**: meskipun WiFi mati, inferensi dan kendali kipas tetap berjalan normal."

---

### SEGMEN 3 — Pengumpulan Data Vote & Hasil Pelatihan Model (`1:30 – 2:25`)

- **Visual di Layar:**
  - `1:30–1:50`: Tampilkan tampilan aplikasi voting HP (`dashboard/vote_app.py`) dengan 3 tombol (`NYAMAN`, `PANAS`, `LEMBAP`) berdampingan dengan `serial_logger.py` dan tabel [`data/labeled/dataset.csv`](../data/labeled/dataset.csv).
  - `1:50–2:10`: Tampilkan halaman **Edge Impulse Studio** proyek `AURA` + gambar confusion matrix [`docs/figures/m3_cm_decision_tree.png`](figures/m3_cm_decision_tree.png) vs [`docs/figures/m3_cm_aturan_ifelse.png`](figures/m3_cm_aturan_ifelse.png) serta hasil uji model akhir di 173 baris data tim.
  - `2:10–2:25`: Tampilkan proyek Edge Impulse kedua `AURA_OKUPANSI` (MobileNetV1 96×96 0.25 Grayscale `float32`).
- **Teks Overlay Kunci:**
  - *Data Latih Kenyamanan: 12.324 vote tropis ASHRAE DB II | Data Uji Murni: 173 baris sensor + vote tim (4 voter)*
  - *Hasil Uji Data Tim (173 baris): Edge Impulse **82,66 %** (Macro-F1 **0,829**) vs Aturan If-Else **57,8 %** (Macro-F1 **0,484**)*
  - *Uji Static Buffer di ESP32: **173/173** identik dengan Studio | Waktu inferensi: **0,843 ms***
  - *Model Kamera `AURA_OKUPANSI` (Testing `cam05_siang` lampu mati): Akurasi **97,5 %** (78/80 foto, AUC 1,000)*
- **Narasi (Alfin):**
  > "Untuk pengumpulan data, kami membangun aplikasi voting Streamlit yang dibuka anggota tim dari HP pada jaringan lokal, disinkronkan dengan pembacaan DHT11. Setiap ronde diambil dari suara terbanyak, menghasilkan **173 baris data berlabel** dari tiga sesi uji prototipe.  
  > Agar model mampu menggeneralisasi pola kenyamanan tropis tanpa membocorkan data uji, kami melatih model kenyamanan Edge Impulse menggunakan **12.324 baris** vote sensasi termal asli bangunan tropis tanpa AC dari **ASHRAE Global Thermal Comfort Database II**, lalu mengujinya secara murni pada **173 baris data tim** yang belum pernah dilihat model.  
  > Hasilnya, model Edge Impulse mencapai akurasi **82,66 persen** dengan Macro-F1 **0,829**—jauh mengungguli aturan `if-else` terbaik yang hanya mencapai **57,8 persen**. Uji *static buffer* membuktikan **173 dari 173** prediksi di chip ESP32 identik dengan Studio, dengan waktu inferensi rata-rata hanya **0,843 milidetik**!  
  > Sementara itu, model okupansi MobileNetV1 Grayscale pada ESP32-CAM yang kami latih dari 5 sesi pemotretan mencapai akurasi **97,5 persen** pada sesi uji lampu mati yang belum pernah dilatih, tanpa satu pun kesalahan deteksi pada ruangan kosong."

---

### SEGMEN 4 — Perkenalan Rangkaian Hardware (`2:25 – 2:55`)

- **Visual di Layar:**
  - Kamera menyorot dekat (*close-up*) rangkaian fisik yang rapi dengan label panah di video:
    - ESP32 DevKit V1 di expansion board
    - DHT11 (`GPIO4`)
    - LED Hijau (`GPIO18`), Kuning (`GPIO19`), Merah (`GPIO21`) + resistor
    - Layar OLED 0,96" (`GPIO32/33`) menampilkan kelas, suhu/RH, okupansi, kipas, dan status MQTT
    - Sensor PIR HC-SR501 (`GPIO27`) sebagai cadangan okupansi otomatis
    - Modul Relay *Active-LOW* (`GPIO26`) + Kipas DC 12V dengan adaptor 12V terpisah
    - ESP32-CAM dengan suplai 5V terpisah dan jalur UART `IO13` → `GPIO16`
- **Narasi (Rafi):**
  > "Dari sisi perangkat keras, ESP32 utama terhubung ke sensor DHT11 di GPIO4, tiga LED indikator kenyamanan, layar OLED untuk pemantauan lokal, serta sensor gerak PIR sebagai cadangan otomatis apabila kamera terputus.  
  > Untuk keamanan elektrikal, kipas DC 12 Volt ditenagai adaptor terpisah melalui kontak relay Active-LOW di GPIO26. Kami juga menerapkan pengamanan register level pin saat *boot* agar kipas tidak pernah berkedip menyala ketika mikrokontroler baru dinyalakan atau di-reset."

---

### SEGMEN 5 — Live Demo Integrasi & Ketahanan (*Inti Penilaian*) (`2:55 – 4:30`)

#### 5A. Kondisi Normal (`NYAMAN`) (`2:55 – 3:10`)
- **Visual:** Satu frame memperlihatkan breadboard + layar laptop (Dashboard `DEVICE ONLINE` + Serial Monitor). Suhu ruang normal, LED **Hijau** menyala, OLED & Dashboard menampilkan **`NYAMAN`**, okupansi **`ADA_ORANG` (`camera`)**, kipas **`OFF`**.
- **Narasi (Rafi):**
  > "Mari kita lihat demonstrasi langsungnya. Pada kondisi ruang normal dengan penghuni di depan kamera, model memprediksi kelas **NYAMAN**. LED hijau menyala, status di OLED dan dashboard sinkron tiap 2 detik, dan kipas tetap mati."

#### 5B. Suhu Naik → `PANAS` + `ADA_ORANG` → Kipas Menyala (`3:10 – 3:35`)
- **Visual:** Peraga tetap duduk di depan ESP32-CAM. *Hair dryer* diarahkan ke DHT11 dari jarak aman ±30 cm. Tunjukkan Serial Monitor saat argmax berubah ke `PANAS`, ditahan *smoothing* selama 3 siklus berturut-turut (±4 detik, confidence ≥ 0,40), lalu LED berpindah ke **Merah**, relay berbunyi klik, **kipas 12V berputar (`ON`)**, dan titik grafik di dashboard berubah merah!
- **Narasi (Rafi):**
  > "Sekarang sensor kami hangatkan sedangkan penghuni tetap berada di ruangan. Perhatikan bahwa firmware menerapkan *smoothing* 3 siklus berturut-turut agar relay tidak cetak-cetek di batas kelas. Setelah 3 prediksi yakin **PANAS** dalam waktu sekitar 4 detik, LED merah menyala dan kipas otomatis berputar!"

#### 5C. ADEGAN WAJIB TANPA POTONG (*ONE-TAKE*): Penghuni Keluar Saat Masih `PANAS` → Kipas `OFF` (`3:35 – 4:05`)
- **Visual (DILARANG ADA CUT / JEDA EDIT! Boleh tampilkan *timer* hitung maju di pojok layar):**
  - Dalam kondisi masih **`PANAS`** (pertahankan udara hangat di sekitar DHT11 bila perlu) dan kipas sedang berputar, peraga berdiri, merapikan kursi ke posisi semula, lalu keluar dari bidang pandang ESP32-CAM.
  - Biarkan kamera terus merekam tanpa putus (±18–25 detik): setelah kamera mencatat 3 frame `KOSONG` yakin dan melewati waktu tahan 15 detik, layar OLED & Dashboard berubah menjadi **`KOSONG`**, **relay klik mematikan kipas (`OFF`) meskipun label masih `PANAS`**, dan angka kartu **"⚡ Kipas sengaja tidak dinyalakan"** di dashboard bertambah!
  - *(Opsional singkat 10 detik)*: Peraga masuk kembali ke depan kamera → dalam ±6–12 detik okupansi kembali `ADA_ORANG` dan kipas menyala lagi.
- **Narasi (Nabil):**
  > "Inilah fitur penghematan energi utama AURA yang kami rekam dalam satu adegan tanpa potong. Kondisi ruangan masih **PANAS**, lalu penghuni meninggalkan ruangan. ESP32-CAM menahan status sebentar agar kipas tidak mati hanya karena orang bergerak sesaat. Begitu kamera memastikan ruangan **KOSONG** selama 3 frame dan 15 detik, kipas **otomatis dimatikan** walaupun ruangan masih panas, dan dashboard langsung mencatat durasi energi yang berhasil dihemat!"

#### 5D. Kondisi `LEMBAP` & Ketahanan *Offline-First* + Proteksi Sensor (`4:05 – 4:30`)
- **Visual:**
  1. *(Jika A3 lolos saat pra-uji)*: Cuplikan singkat kondisi `LEMBAP` → LED **Kuning** menyala, kipas tetap `OFF`.
  2. **Uji Offline (`E1`)**: Matikan hotspot/WiFi → Serial & OLED menampilkan `WiFi putus`, tetapi LED, pembacaan sensor, dan inferensi tiap 2 detik tetap jalan; antrean pesan lokal bertambah. Saat WiFi dinyalakan kembali, antrean terkirim bertahap ±1 pesan/detik ke dashboard tanpa hilang di outbox.
  3. **Uji Sensor Lepas (`E4`)**: Cabut kabel DATA DHT11 → setelah 2 siklus toleransi, status berubah ke **`TIDAK_DIKENAL` (`sensor gagal`)**, ketiga LED berkedip bersamaan dan kipas dipaksa `OFF`. Pasang kembali kabel → langsung pulih ke kelas semula.
- **Narasi (Nabil):**
  > "Saat udara terdeteksi **LEMBAP**, LED kuning menyala sebagai pengingat membuka ventilasi tanpa menyalakan kipas secara keliru.  
  > Kami juga menguji ketahanan sistem: ketika WiFi dimatikan, inferensi di ESP32 tetap berjalan normal setiap 2 detik sementara data disimpan di antrean lokal hingga 50 pesan, lalu dikirim bertahap begitu jaringan pulih. Dan apabila kabel sensor DHT11 terlepas atau terjadi anomali, AURA otomatis masuk ke mode aman **TIDAK_DIKENAL**: ketiga LED berkedip dan kipas dimatikan."

---

### SEGMEN 6 — Dashboard Streamlit & Asisten AI (LLM) (`4:30 – 5:05`)

- **Visual di Layar:**
  - Rekam layar penuh (*screen recording*) `dashboard/app.py`:
    - Tunjukkan kartu *real-time* (Suhu, Kelembapan, Kelas + alasan *smoothing*, Okupansi + sumbernya, Kipas, Waktu Inferensi), grafik historis berwarna per kelas, *timeline* kelas, metrik menit penghematan energi, dan tombol unduh log CSV.
    - Tunjukkan sekilas **Mode Simulasi** di sidebar (memutar ulang `dataset.csv` dengan `comfort_rf.joblib` saat perangkat tidak dibawa).
    - Gulir ke bawah ke panel **🤖 Asisten AI Kenyamanan Kelas (M9)**: buka *expander* konteks telemetry, lalu klik tombol **`🌀 Mengapa kipas ON/OFF?`** atau **`⚡ Analisis hemat energi`** dan tunjukkan jawaban ringkas berbahasa Indonesia dari Gemini yang mengutip angka nyata dari dashboard.
- **Narasi (Faiz):**
  > "Seluruh data telemetri divisualisasikan secara *real-time* pada dashboard Streamlit, lengkap dengan grafik tren, *timeline* kelas, perhitungan menit penghematan kipas, serta Mode Simulasi untuk pengujian tanpa perangkat.  
  > Di bagian bawah, kami juga mengintegrasikan **Asisten AI berbasis LLM** yang di-*grounding* langsung pada data telemetri nyata dashboard. Guru atau pengelola sekolah cukup menekan satu tombol untuk mendapatkan penjelasan mengapa kipas menyala atau mati serta analisis penghematan energi—sementara eksekusi aktuator tetap seratus persen dikendalikan secara aman oleh Edge AI di ESP32."

---

### SEGMEN 7 — Evaluasi Jujur, Pengembangan Lanjutan & Penutup (`5:05 – 5:30`)

- **Visual di Layar:**
  - Slide/layar ringkasan akhir berisi 3 kolom bersih:
    - **Capaian Terukur:** Akurasi Kenyamanan **82,66 %** (vs `if-else` 57,8 %), Akurasi Kamera **97,5 %**, Inferensi ESP32 **0,843 ms**, *Offline-First* + Hemat Energi Teruji.
    - **Evaluasi & Batasan Prototipe:** Data uji 3 sesi masih pada skala prototipe; kamera perlu tambahan variasi foto ruangan kosong yang tidak rapi; inferensi kamera `float32` ±5,6 detik/frame.
    - **Pengembangan Lanjutan:** Pengambilan data vote langsung di ruang kelas sekolah multi-sesi, penambahan variasi dataset kamera & optimasi kuantisasi `int8`, serta pemantauan RSSI WiFi/QoS 1.
  - Diakhiri dengan keempat anggota Tim PAA di layar.
- **Narasi (Alfin / Bersama):**
  > "Secara terbuka kami mencatat bahwa pengujian saat ini masih berskala prototipe, sehingga ke depannya AURA akan dikembangkan melalui pengambilan data voting langsung di berbagai ruang kelas sekolah, penambahan variasi tata letak pada dataset kamera, serta optimasi kecepatan inferensi kamera.  
  > Dengan memadukan suara penghuni, dua model Edge AI yang hemat daya dan menjaga privasi, serta arsitektur *offline-first*, **AURA** membuktikan bahwa ruang kelas cerdas dapat menjadi lebih nyaman sekaligus hemat energi.  
  > Terima kasih, kami **Tim PAA dari Institut Teknologi Bandung** — sampai jumpa!"
