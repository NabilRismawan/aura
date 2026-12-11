# M7 Bagian 2 — Model Okupansi di ESP32-CAM

Tujuan: model `KOSONG` / `ADA_ORANG` dilatih di Edge Impulse dari foto bagian 1 ([`m7_dataset_kamera.md`](m7_dataset_kamera.md)), lalu dijalankan **di ESP32-CAM**. ESP32-CAM hanya mengirim labelnya ke ESP32 utama lewat UART, dengan baris `OCC,<label>,<confidence>`. Firmware M5 memakai baris ini sebagai sumber okupansi utama. Jika baris berhenti datang lebih dari 15 detik, M5 kembali memakai PIR.

Firmware: [`firmware/cam_occupancy/cam_occupancy.ino`](../firmware/cam_occupancy/cam_occupancy.ino).

## 1. Syarat sebelum melatih

- Minimal **150 foto per label** dari posisi kamera akhir, dari minimal 3 sesi. Status terbaru ada di bagian 7 [`m7_dataset_kamera.md`](m7_dataset_kamera.md#7-status-pengumpulan).
- Foto sudah diperiksa (label cocok, tidak gelap, tidak buram).

## 2. Proyek Edge Impulse

1. Buat proyek baru bernama **`AURA_OKUPANSI`**, terpisah dari proyek kenyamanan `AURA` (M4), dan set ke *private*. Nama ini menentukan nama header library: `AURA_OKUPANSI_inferencing.h`. Jika namanya lain, ubah baris `#include` di firmware.
2. Unggah foto per label dengan **Infer from filename** (nama file diawali label).
   - **Testing:** satu sesi utuh dari posisi akhir (kedua label), sebaiknya sesi dengan kondisi yang belum ada di data latih. Jangan pakai *automatic split*, karena foto berurutan dari satu sesi hampir identik.
   - **Training:** sesi lainnya. Sesi `cam01_*` (sudut lama) hanya boleh di Training.
3. *Create impulse*:
   - **Image data:** 96×96. Mode resize **Fit shortest axis**. Firmware mengikuti mode apa pun yang dipilih (`EI_CLASSIFIER_RESIZE_MODE`), tapi mode ini memotong bagian tepi kiri-kanan, jadi pastikan area duduk ada di tengah gambar.
   - **Image (DSP):** *color depth* **Grayscale**. Lebih cepat dan hemat RAM di ESP32, dan tidak terpengaruh urutan kanal warna (lihat `TUKAR_BGR` di bawah).
   - **Learning block:** *Transfer Learning (Images)*, MobileNetV1 96×96 0.1 atau 0.25. Aktifkan *data augmentation*.
4. Latih sekali dengan pengaturan yang dicatat. Jangan memilih pengaturan berdasarkan nilai data Testing, karena data itu khusus untuk penilaian akhir (prinsip yang sama dengan M3/M4).
5. Catat hasilnya di dokumen ini: akurasi, precision/recall per kelas, confusion matrix data Testing, dan akurasi per sesi.

### Keputusan model v1 (ditetapkan 2026-12-11, sebelum pelatihan)

Ditetapkan sebelum ada hasil apa pun, dan tidak diubah berdasarkan nilai data Testing.

- **Testing:** sesi `cam05_siang` utuh (40 ADA_ORANG, 40 KOSONG; lampu mati, cahaya siang). Alasan pemilihannya:
  - Kondisi lampu mati tidak ada di data latih, jadi nilainya menggambarkan kemampuan model di kondisi baru (cenderung lebih rendah, tapi lebih jujur).
  - Sesi ini punya area "selalu berubah" paling kecil (2,5 %; lihat temuan di [`m7_dataset_kamera.md`](m7_dataset_kamera.md#7-status-pengumpulan)), jadi lebih bisa menunjukkan kalau model belajar dari posisi benda, bukan dari orangnya.
  - Akibatnya, model v1 tidak pernah melihat kondisi lampu mati.
- **Training:** `cam01_siang`, `cam01_malam`, `cam02_malam`, `cam03_malam`, `cam04_siang`, total 152 ADA_ORANG dan 157 KOSONG. Studio mengambil sebagian data Training secara acak sebagai validasi (bawaan 20 %). Karena foto dari satu sesi hampir identik, akurasi validasi akan terlalu bagus. Yang dipakai untuk menilai model adalah hasil data Testing.
- **Izin:** semua orang di foto sudah setuju fotonya diunggah ke proyek Edge Impulse private (dikonfirmasi tim 2026-12-11).
- **Unggah:** `tools/upload_foto_ei.py --testing cam05_siang`. Skrip ini menolak mengunggah jika API key bukan milik proyek yang namanya mengandung `OKUPANSI`, dan menambahkan metadata `session` ke tiap sampel.
- **Impulse:** Image data 96×96, *Fit shortest axis* → Image (DSP) **Grayscale** → *Transfer Learning (Images)* **MobileNetV1 96×96 0.25**, 20 *training cycles*, *learning rate* 0,0005, *data augmentation* aktif. Pengaturan lain memakai bawaan Studio.
- **Yang dicatat:**
  - Data Testing: akurasi, precision/recall per kelas, dan confusion matrix untuk versi float32 dan int8.
  - Perkiraan latency, RAM, dan flash di ESP32 dari Studio.
  - Daftar foto Testing yang salah tebak.

### Pelatihan pertama (v1, 2026-12-11 13:51): underfit, tidak diuji

Proyek `AURA_OKUPANSI` (id 1189876, target ESP-EYE). Impulse, DSP Grayscale, dan pelatihan dijalankan lewat API Studio dengan pengaturan di atas. Pelatihan selesai dalam 2 menit: 20 epoch, lalu 10 epoch *fine-tuning* otomatis dari Studio.

| Data validasi (62 foto, acak dari sesi Training) | Akurasi | Confusion matrix [ADA→ADA, ADA→KOS; KOS→ADA, KOS→KOS] |
|---|---:|---|
| float32 | 79,0 % | [26, 3; 10, 23] |
| int8 | 75,8 % | [23, 6; 9, 24] |

Model ini **underfit**: akurasi pada data latihnya sendiri juga hanya ±77–80 % di akhir pelatihan, dan loss validasi masih turun terus sampai epoch ke-20 (1,30 → 0,39). Karena itu tim memutuskan (2026-12-11) untuk melatih ulang **sebelum** data Testing dipakai. Satu-satunya perubahan adalah *training cycles* 20 → **60**. Keputusan ini hanya berdasarkan kurva latih/validasi. Data Testing `cam05_siang` belum pernah dipakai untuk menilai model apa pun, dan akan dipakai sekali untuk model hasil pelatihan ulang.

### Model v2 (2026-12-11 13:55, 60 training cycles): model yang dipakai

Pengaturannya sama dengan v1, kecuali 60 *training cycles* (dicek lewat API: `transfer_mobilenetv1_a25_d100`, *learning rate* 0,0005, augmentasi `all`, validasi 0,2, tanpa dense tambahan, dropout 0,1). Pelatihan memakan waktu 3 menit. Akurasi data latih 89–94 % (dengan augmentasi), dan loss latih/validasi di akhir 0,24/0,20.

**Validasi** (62 foto acak dari sesi Training; terlalu optimistis karena fotonya mirip foto latih):

| Varian | Akurasi | Confusion matrix [ADA→ADA, ADA→KOS; KOS→ADA, KOS→KOS] |
|---|---:|---|
| float32 | 96,8 % | [28, 1; 1, 32] |
| int8 | 91,9 % | [24, 5; 0, 33] |

**Testing `cam05_siang`** (80 foto, lampu mati; *Classify all* 2026-12-11 13:59, dipakai sekali). Prediksi = kelas dengan skor tertinggi:

| Varian | Akurasi | ADA_ORANG: precision / recall | KOSONG: precision / recall | Confusion matrix | AUC |
|---|---:|---|---|---|---:|
| **float32** | **97,5 %** (78/80) | 1,000 / 0,950 | 0,952 / 1,000 | [38, 2; 0, 40] | 1,000 |
| int8 | 70,0 % (56/80) | 1,000 / 0,400 | 0,625 / 1,000 | [16, 24; 0, 40] | 1,000 |

- **float32**, 2 salah tebak. Keduanya ADA_ORANG yang ditebak KOSONG dengan skor hampir seimbang: `ADA_ORANG.cam05_siang_20261211_132312` (P(ADA) 0,48) dan `..._132543` (0,49). Pada foto ADA_ORANG, P(ADA) median 0,65 dan hanya 28/40 yang ≥ 0,6. Pada foto KOSONG, P(ADA) paling tinggi 0,25, jadi semua P(KOSONG) ≥ 0,75. Dengan ambang ketidakpastian bawaan Studio 0,6, hasilnya 68 benar dan 12 ADA_ORANG "uncertain".
- **int8**, 24 salah tebak, semuanya ADA_ORANG yang ditebak KOSONG (P(ADA) 0,26–0,49), tersebar di sepanjang rekaman 13:20:42–13:26:22. AUC-nya tetap 1,000, jadi urutan skornya benar, tapi skor ADA bergeser turun di kondisi gelap setelah kuantisasi. Ambang khusus int8 **tidak** disetel dari data Testing ini. Kalau nanti ingin memakai int8, ambangnya harus dipilih dari data lain.
- **Varian yang dipakai: float32**, sesuai aturan di atas (int8 hanya jika akurasinya hampir sama).
- **Perkiraan Studio di ESP-EYE (ESP32 240 MHz), EON Compiler:**
  - float32: inferensi ±2.664 ms, RAM 227 KB, flash 873 KB.
  - int8: 963 ms, 85 KB, 287 KB.

  Dari perkiraan ini, ESP32-CAM diharapkan mengirim satu baris `OCC` kira-kira tiap 3 detik. Di perangkat ternyata tiap ±6 detik (hasil uji meja di bagian 4). Tetap aman, karena jeda antarbaris masih di bawah batas timeout M5 (15 detik).
- **Arti hasil ini.** Model mengenali orang di kondisi lampu mati yang tidak pernah dilihatnya, dan tidak pernah salah menebak ruangan kosong sebagai ADA_ORANG, jadi kipas tidak akan menyala tanpa orang. Ada tiga batasan:
  - Semua foto ADA_ORANG berisi satu orang yang sama.
  - Data Testing hanya satu sesi (80 foto berurutan).
  - Kemungkinan model belajar dari posisi benda (temuan cam03/cam04) belum bisa dikesampingkan sepenuhnya. Akurasi 97,5 % di cam05, yang area "selalu berubah"-nya kecil, adalah tanda yang baik, tapi belum membuktikannya.
- Di perangkat, ADA_ORANG mungkin terdeteksi lebih lambat dalam gelap, karena firmware butuh 2 frame berturut-turut dengan P(ADA) ≥ 0,6 (`AMBANG_ADA`), sementara di data Testing hanya 70 % frame yang memenuhi. Ambang firmware **tidak** diubah berdasarkan data Testing. Kecepatan deteksinya akan dicek saat uji meja.

## 3. Deployment

1. *Deployment* → **Arduino library**, aktifkan EON Compiler. Bandingkan akurasi **Quantized (int8)** dan float32 di halaman itu. int8 biasanya jauh lebih cepat di ESP32; pakai int8 jika akurasinya hampir sama, dan catat keduanya.
2. Arduino IDE: *Sketch → Include Library → Add .ZIP Library*.
3. Buka `firmware/cam_occupancy`, board **AI Thinker ESP32-CAM**, partisi bawaan (*Huge APP*), port CH340 (ESP32-CAM-MB, biasanya `COM9`). Upload. Jika gagal *Failed to connect*: tahan `IO0`, tekan `RST`, lalu lepas keduanya.
4. Firmware menolak di-compile (`#error`) jika library yang terpasang bukan model kamera, misalnya library M4.

Pengaturan kamera di firmware (`UKURAN_FOTO`, `KUALITAS_JPEG`, `AE_LEVEL`, `GAIN_MAKS`, `PUTAR_180`) **sama persis** dengan `cam_capture`. Jika salah satu diubah di `cam_capture`, ubah juga di sini, lalu ambil ulang foto dan latih ulang model.

## 4. Uji di meja (ESP32-CAM masih di board MB)

Buka Serial Monitor **115200**. Setiap inferensi selesai (dengan model v2 float32 kira-kira tiap 6 detik), muncul baris seperti:

```
# [12] ADA_ORANG 0.91 KOSONG 0.09 -> ADA_ORANG | dsp 16 ms, nn 5640 ms
OCC,ADA_ORANG,0.91
```

1. **Urutan warna:** ketik `W` lalu Enter saat ruangan **kosong dan rapi**, lalu bandingkan dengan warna tengah foto `KOSONG` dataset. Di kelima sesi dataset, kanal **B selalu paling rendah** (B − R = −4 s.d. −10). Jika di perangkat B lebih tinggi dari R, balik nilai `TUKAR_BGR` lalu upload ulang. Cara lama dengan benda merah tidak berhasil di uji 2026-12-11 (lihat hasil di bawah). Karena impulse memakai Grayscale, urutan yang salah hanya menggeser kecerahan ±1–2 dari 255, tapi tetap sebaiknya dibetulkan.
2. **Kosong → ada:** dari ruangan kosong, masuk ke pandangan kamera. `ADA_ORANG` seharusnya berlaku setelah 2 frame yakin (±6–12 detik). LED merah kecil di belakang board menyala.
3. **Ada → kosong:** keluar dari pandangan kamera. `KOSONG` baru berlaku setelah 3 frame yakin **dan** 15 detik sejak frame `ADA_ORANG` terakhir (`TAHAN_ADA_MS`), supaya kipas tidak mati hanya karena satu frame salah.
4. Saat ragu (kedua peluang di bawah 0,6), status lama dipertahankan. Sebelum ada keputusan pertama, firmware tidak mengirim `OCC` sama sekali, jadi ESP32 utama tetap memakai PIR.

### Hasil uji meja (2026-12-11, ESP32-CAM di board MB, COM9)

Log Serial lengkap ada di [`log_uji/m7_kamera_2026-12-11/`](log_uji/m7_kamera_2026-12-11/). Kamera tidak menyimpan gambar, jadi bukti uji ini hanya berupa log teks.

**Dua bug yang ditemukan dan diperbaiki:**

1. **Crash di inferensi pertama** (log 1). ESP32-CAM reboot terus dengan pesan `assert failed: block_trim_free`. Dari backtrace (didekode dengan `addr2line`), crash terjadi di dalam `run_classifier`. Penyebabnya, mode resize *fit shortest* milik Edge Impulse lebih dulu memotong frame 320×240 menjadi 240×240×3 (±173 KB) **ke buffer tujuan**, baru memperkecilnya ke 96×96. Buffer itu hanya disiapkan seukuran 96×96×3, jadi meluap ±145 KB dan merusak heap. Perbaikan: buffer dibuat seukuran frame penuh (`UKURAN_MODEL = UKURAN_RGB`, di PSRAM).
2. **±33 baris `ERR: Failed to allocate persistent buffer` per inferensi** (log 2). Model ini butuh sekitar 50 buffer tambahan, sedangkan batas bawaan library hanya 10 (`EI_MAX_OVERFLOW_BUFFER_COUNT`). Inferensi tetap menghasilkan angka, tapi tidak bisa dipastikan benar. Perbaikan: file [`build_opt.h`](../firmware/cam_occupancy/build_opt.h) di folder sketch berisi `-DEI_MAX_OVERFLOW_BUFFER_COUNT=64`. Core ESP32 meneruskan isi file ini ke semua file yang di-compile, termasuk library. Setelah file ini diubah, seluruh library di-compile ulang (±30–40 menit).

**Ukuran firmware akhir:** 1.277.834 B (40 % dari 3 MB), RAM global 42.644 B (13 %).

**Waktu inferensi** (88 inferensi setelah kedua perbaikan): `nn` 5.635–5.642 ms (rata-rata 5.640 ms), `dsp` 16 ms, satu frame tiap ±6 detik. Sebelum perbaikan kedua, `nn` 5.983–6.022 ms. Perkiraan Studio untuk ESP-EYE (float32) 2.664 ms, jadi di perangkat ±2,1× lebih lambat. Penyebab selisihnya belum diselidiki. Akibatnya inferensi tidak bisa tiap 3 detik seperti saran milestone, karena satu inferensi saja sudah ±5,6 detik. Versi int8 lebih cepat, tapi akurasinya hanya 70 % (lihat bagian 2).

**Urutan warna** (perintah `W`, rata-rata RGB sepertiga tengah gambar):

| Uji | Hasil | Arti |
| :--- | :--- | :--- |
| Benda merah, 3 kali (12 pembacaan, `TUKAR_BGR=true`) | R 124–145, G 129–153, B 143–167 | Tidak ada kanal merah yang menonjol. Bendanya kemungkinan tidak menutupi sepertiga tengah gambar. Tidak bisa dipakai. |
| Ruangan kosong, `TUKAR_BGR=true` (log 4) | R 134–135, G 143–144, B 141 | B > R, berlawanan dengan dataset |
| Ruangan kosong, `TUKAR_BGR=false` (log 5) | R 139–140, G 139–140, B 134–136 | B paling rendah, cocok dengan dataset |
| Foto `KOSONG` dataset (5 sesi, didekode di laptop) | R 122–147, G 123–151, B 118–141 | B selalu paling rendah |

Kesimpulan: di core esp32 3.3.13, `fmt2rgb888_bounded` sudah mengeluarkan urutan R,G,B, jadi `TUKAR_BGR` diubah menjadi **`false`**. Contoh resmi Edge Impulse masih menukar urutan ini, mungkin karena ditulis untuk versi library kamera yang lebih lama.

**Keluar dan masuk** (penguji duduk di depan kamera, waktu menurut stopwatch penguji):

| Uji | Kejadian | Hasil |
| :--- | :--- | :--- |
| 1 (15:50, log 6) | Keluar ±1:00, masuk lagi ±2:10 | **Gagal.** Setelah keluar, satu frame memberi KOSONG 0,77, tapi 10 frame berikutnya memberi ADA_ORANG 0,54–0,71. Enam di antaranya ≥ 0,6, sehingga hitungan 15 detik terus diulang dan status tidak pernah menjadi KOSONG. Menurut penguji, ada yang berubah di pandangan kamera setelah ia keluar (rinciannya tidak dicatat). Sebelum uji (15:43–15:49), ruangan yang sama dalam keadaan rapi dibaca KOSONG 0,62–0,98. |
| 2 (15:56, log 7), ruangan dikembalikan seperti semula | Keluar ±0:10 | KOSONG berlaku di frame ketiga setelah keluar, **±17–23 detik** setelah keluar (17 detik setelah frame ADA terakhir). |
| | ±0:56–1:02 | Dua frame ADA_ORANG (0,60 dibulatkan, di bawah ambang, lalu 0,77). Status tetap KOSONG, karena syaratnya 2 frame ADA berturut-turut di atas ambang. Penyebab lonjakan tidak diketahui. |
| | Masuk lagi ±1:50 | ADA_ORANG berlaku di frame kedua, **±6–12 detik** setelah masuk. |
| | Keluar lagi ±2:05 (dikonfirmasi penguji), sampai akhir 3:00 | KOSONG 0,83–0,89. Status `KOSONG` sejak ±2:24, ±18 detik setelah frame ADA terakhir. |

Selama kedua uji tidak ada error. Semua 72 baris `OCC` terkirim dengan format benar.

**Keterbatasan:** foto `KOSONG` di dataset hanya berisi ruangan dalam keadaan rapi. Jika setelah orang keluar ada yang berubah (misalnya kursi bergeser atau barang tertinggal), model bisa terus memberi ADA_ORANG lemah (0,5–0,7), dan kipas tidak mati. Perbaikan yang disarankan: tambah foto `KOSONG` dengan kursi di berbagai posisi dan barang tertinggal, lalu latih ulang dengan aturan pembagian data yang sama. Jangan menaikkan ambang berdasarkan satu uji ini saja.

## 5. Wiring ke ESP32 utama

Pin `GPIO13` tidak tersedia saat ESP32-CAM terpasang di board MB. Untuk pemakaian akhir, lepas ESP32-CAM dari MB dan pasang di breadboard:

| ESP32-CAM | Ke | Catatan |
|---|---|---|
| `IO13` (TX UART1) | ESP32 utama `GPIO16` (RX Serial2) | Logika 3.3V, aman langsung |
| `GND` | `GND` ESP32 utama | **Wajib**, ground bersama |
| `5V` + `GND` | Suplai 5V terpisah (adaptor USB / power bank) | Disarankan. ESP32-CAM bisa menarik ±200–300 mA, dan jika diambil dari `VIN` ESP32 utama, total arus satu port USB laptop (ESP32 + WiFi + relay + PIR + CAM) mendekati batas 500 mA dan bisa memicu *brownout*. |

Untuk upload ulang, pasang kembali ESP32-CAM ke board MB.

**Cek terpadu:** Serial ESP32 utama atau dashboard harus menampilkan sumber okupansi **`camera`**. Jika kabel `IO13` dicabut, dalam 15 detik sumbernya kembali ke `pir`.

## 6. Status

- [x] Firmware `cam_occupancy` ditulis (2026-12-11). Cek compile untuk board `esp32:esp32:esp32cam` (core 3.3.13) berhasil tanpa warning dari sketch: 417.354 B program (13 % dari 3 MB) dan 40.292 B RAM global (12 %). Cek ini memakai library M4 sebagai pengganti, dengan dua `#error` pengecekan model kamera dihapus di salinan uji. Jadi yang terbukti hanya pemakaian API kamera dan SDK Edge Impulse; ukuran program, waktu inferensi, dan pemakaian memori model asli belum diketahui. Belum diunggah ke ESP32-CAM.
- [ ] Dataset mencapai target (bagian 1).
- [x] Model dilatih dan dievaluasi (2026-12-11): v1 underfit dan tidak diuji. v2 float32 akurasinya 97,5 % pada sesi Testing `cam05_siang`, int8 70 %. Dipakai float32.
- [x] Library diunduh, firmware di-compile dengan model asli, diunggah, dan uji meja (2026-12-11): dua bug memori diperbaiki, `TUKAR_BGR` diubah menjadi `false`, inferensi ±5,6 detik. Uji keluar/masuk lolos dengan ruangan rapi, gagal saat ruangan berubah (lihat bagian 4).
- [ ] Wiring ke ESP32 utama dan uji terpadu (sumber `camera`, kipas mengikuti okupansi kamera).
