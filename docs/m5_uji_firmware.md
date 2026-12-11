# M5: Uji Firmware Inferensi di Perangkat

Dokumen ini mencatat uji firmware [`firmware/esp32_comfort/esp32_comfort.ino`](../firmware/esp32_comfort/esp32_comfort.ino) di perangkat (ESP32 Dev Module, DHT11, 3 LED, relay + kipas 12V, PIR HC-SR501, OLED). Semua uji ini adalah uji prototipe di meja, bukan di ruang kelas. Data dari uji ini **tidak dimasukkan ke dataset** M2/M4.

## Uji kipas (2026-12-11)

**Yang diuji:** kipas hanya menyala jika label kenyamanan `PANAS` **dan** okupansi `ADA_ORANG`. Saat `PANAS` tetapi `KOSONG`, kipas harus tetap mati.

**Cara:**
- DHT11 dipanaskan dengan udara hangat (sumber panas tidak dicatat) sampai model memprediksi `PANAS`, lalu dibiarkan dingin kembali.
- Okupansi berasal dari PIR (`PIR_TAHAN_MS` = 60 detik): bergerak di depan PIR = `ADA_ORANG`, diam = `KOSONG` setelah 60 detik.
- Telemetry direkam dari MQTT (`sic8/aura/kelas01/telemetry`) pukul 03:18:30–03:32:46 dengan skrip perekam yang hanya membaca. Hasilnya 390 pesan unik (seq 147–578; sebagian pesan tidak sampai ke perekam). Firmware yang dipakai adalah versi sebelum perbaikan smoothing di bawah.

**Hasil keputusan kipas (perintah ke GPIO26, dari telemetry):**

| Label | Okupansi | Pesan | Kipas ON | Kipas OFF |
| :--- | :--- | ---: | ---: | ---: |
| `PANAS` | `ADA_ORANG` | 70 | **70** | 0 |
| `PANAS` | `KOSONG` | 94 | 0 | **94** |
| `NYAMAN` | `ADA_ORANG` | 75 | 0 | 75 |
| `NYAMAN` | `KOSONG` | 151 | 0 | 151 |

- `PANAS` + `KOSONG` (uji "kipas sengaja tidak dinyalakan"): 03:19:45–03:24:13, suhu 27,3–36,8 °C. Kipas tetap OFF. ✔
- `PANAS` + `ADA_ORANG`, dua kali: 03:20:27–03:21:19 (32,8–36,4 °C) dan 03:27:42–03:28:30 (26,8–39,7 °C). Kipas diperintah ON. ✔
- Skor anomali maksimum 0,003 (di bawah ambang 0,30), jadi tidak ada `TIDAK_DIKENAL` karena anomali.

**Relay fisik:** pada jendela ON pertama relay **tidak berbunyi klik**, padahal telemetry menunjukkan GPIO26 diperintah ON. Jadi logika firmware benar dan masalahnya ada di sambungan relay. Tim memperbaiki sambungan tersebut (perbaikan persisnya tidak dicatat). Setelah itu, menurut laporan tim, relay dan kipas bekerja.

### Temuan: label `PANAS` tertahan saat model ragu

Setelah sensor mendingin, label tetap `PANAS` padahal model sudah tidak memilih `PANAS`:
- 03:22:11–03:24:13 dan 03:28:15–03:28:30: argmax model `NYAMAN`/`LEMBAP` dengan confidence < 0,4, sedangkan peluang `PANAS` turun sampai 0,27.
- Karena saat itu ada orang, kipas tetap **ON sampai 26,8 °C** (03:28:30).

Penyebabnya ada di smoothing. Kelas stabil hanya diganti oleh kelas baru yang muncul 3× berturut-turut dengan confidence ≥ 0,4. Prediksi ragu (< 0,4) tidak pernah bisa menggantikan kelas lama, sehingga kelas lama bertahan selama model ragu.

**Perbaikan (firmware `perbaruiSmoothing`, 2026-12-11):** kelas stabil **gugur menjadi `TIDAK_DIKENAL`** jika 3 prediksi beruntun memberi argmax selain kelas stabil dan tidak ada kelas lain yang cukup yakin untuk menggantikannya. Jika argmax masih sama dengan kelas stabil, kelas itu tetap berlaku walaupun confidence-nya di bawah 0,4. Simulator dashboard (`--mode simulasi`) diubah dengan aturan yang sama, dan ambangnya disamakan dengan firmware (0,4; sebelumnya 0,6).

**Cek perbaikan dengan memutar ulang log** (373 pesan unik pertama, 03:18:30–03:31:59):
- Simulasi aturan **lama** menghasilkan label yang 100 % sama dengan label yang terekam dari perangkat, jadi simulasi ini mewakili firmware.
- Aturan **baru**: kipas ON hanya pada 29,8–39,7 °C (sebelumnya 26,8–39,7 °C). Peluang `PANAS` terendah saat kipas ON adalah 0,35, dan saat itu `PANAS` masih argmax model.
- Pada bagian ragu tadi (63 pesan, ±2 menit), label menjadi `TIDAK_DIKENAL`: ketiga LED berkedip dan kipas OFF. Ini sengaja, karena model memang belum yakin.

**Firmware setelah perbaikan:** compile 1.106.578 B (84 % flash), RAM global 78.084 B (23 %), upload ke ESP32 pukul 03:34. Saat boot, label `TIDAK_DIKENAL` pada 2 pesan pertama, lalu `NYAMAN` mulai pesan ke-3 (25,0–25,3 °C, 51–53 %RH, confidence 0,52–0,61). Kipas OFF. Ini sama dengan perilaku sebelumnya.

**Belum diuji di perangkat:** siklus panas-dingin ulang dengan firmware baru. Perbaikan di atas baru dicek dengan memutar ulang log.

## Uji DHT11 dicabut, warna LED, dan offline (2026-12-11)

Dipakai firmware setelah perbaikan smoothing. Log Serial direkam lewat USB (COM8, 115200) dengan skrip pyserial yang hanya membaca, dengan DTR/RTS tidak aktif sehingga board tidak reset. Telemetry direkam dari MQTT, dan perekam ikut mencatat kapan laptop sendiri terputus dari broker.

### DHT11 dicabut: lolos

- Kabel DATA (GPIO4) dicabut sekitar 03:37:47, sedangkan VCC dan GND tetap tersambung.
- Pesan [96] dan [97] masih menampilkan nilai terakhir yang sama persis (24,5 °C, 54 %, inferensi 0,822 ms). Ini sesuai aturan "1–2 gagal: pakai hasil terakhir", jadi kemungkinan besar dua pesan ini adalah gagal baca ke-1 dan ke-2.
- 03:37:51 [98]–03:38:07 [106]: `SENSOR GAGAL` → label `TIDAK_DIKENAL`. Ketiga LED berkedip (dilihat tim), kipas OFF.
- Setelah kabel dipasang lagi, 03:38:09 [107] langsung `NYAMAN` (24,9 °C / 55 %). Kelas stabil tidak hilang saat sensor gagal.

### Warna LED: sebagian

- Hijau saja saat `NYAMAN` (dilihat tim sebelum DHT11 dicabut) ✔
- Merah saat `PANAS` (dilihat tim saat uji kipas) ✔
- Ketiganya berkedip saat `TIDAK_DIKENAL` (dilihat tim saat DHT11 dicabut) ✔
- Kuning saat `LEMBAP`: **menyala**, menurut laporan tim (2026-12-11). Waktu, suhu/RH, dan label di telemetry saat itu tidak dicatat, dan log Serial/MQTT-nya tidak direkam.

### Offline (WiFi dimatikan): loop lolos, kirim ulang belum sempurna

- Sumber WiFi dimatikan ±03:44:55. Mulai 03:44:57 [311] Serial menampilkan `WiFi putus MQTT putus`. Pembacaan, model, LED, dan relay tetap berjalan tiap 2 detik (label tetap `NYAMAN`). Loop tidak tertahan oleh percobaan sambung ulang. ✔
- Antrean naik sampai 46 pesan (maks 50). `pesan dibuang` tetap 0. ✔
- WiFi tersambung lagi sekitar 03:46:07 dan MQTT sekitar 03:46:29. Antrean di firmware turun ke 0 pada 03:46:37. ✔
- **Yang sampai ke broker hanya 35 dari 46 pesan antrean**: seq 311–341 dan 353–356. Seq 342–352 (11 pesan) hilang. Perekam sudah tersambung lagi ke broker sejak 03:46:08, jadi pesan ini memang tidak terkirim, bukan terlewat oleh perekam.
  - Penyebab yang paling cocok dengan waktunya: `kirimAntrean()` (versi sebelum perbaikan) memindahkan isi antrean ke outbox esp-mqtt sekaligus (10 per panggilan, sampai outbox 16 KB penuh), sedangkan esp-mqtt mengirim isi outbox sekitar 1 pesan per detik (311–341 tiba 03:46:29–03:47:00).
  - Pesan yang menunggu di outbox lebih dari batas kedaluwarsa bawaan esp-mqtt (`OUTBOX_EXPIRED_TIMEOUT_MS`, 30 detik) dihapus tanpa pemberitahuan. Opsi `CONFIG_MQTT_REPORT_DELETED_MESSAGES` tidak aktif di core Arduino, jadi penghapusan ini tidak terlihat di log.
  - Antrean milik firmware sendiri tidak punya batas waktu. Jadi perbaikannya adalah memindahkan pesan ke outbox sedikit demi sedikit, hanya saat outbox hampir kosong (`esp_mqtt_client_get_outbox_size`).
- Selain itu, pesan yang terkirim beberapa detik **sebelum** putusnya koneksi terdeteksi ikut hilang: seq 307–310 sebelum WiFi mati, dan seq 156–158, 222–226, 277–281 saat broker publik tiga kali memutus koneksi ("No PING_RESP"). Ini sifat QoS 0: pesan dianggap terkirim begitu masuk socket. Mengatasinya butuh QoS 1 atau broker yang lebih stabil, dan ini dicatat sebagai batasan.

### Perbaikan pengiriman antrean dan uji offline ulang (2026-12-11)

**Perbaikan:** `kirimAntrean()` sekarang hanya memindahkan pesan ke outbox esp-mqtt selama isi outbox ditambah pesan berikutnya ≤ `OUTBOX_MAKS_BYTE` (4 × 512 B, ±4 pesan). Ukuran outbox dicek dengan `esp_mqtt_client_get_outbox_size`. Pesan lainnya menunggu di antrean firmware, yang tidak punya batas waktu. Hasil compile 1.106.646 B (84 % flash), upload pukul 03:53.

**Uji ulang:**
- WiFi dimatikan 03:55:04 sampai ±03:57:16 (±2 menit 12 detik). Ini lebih lama dari batas antrean ±100 detik, jadi antrean penuh (50) dan 18 pesan terlama (seq 47–64) dibuang sesuai rancangan (`pesan dibuang 18`).
- Pembacaan dan LED tetap berjalan tiap 2 detik selama offline. ✔
- MQTT tersambung lagi 03:57:20. Antrean turun bertahap, 50 → 0 dalam 82 detik (03:57:20–03:58:42), sekitar 1 pesan per detik. Jadi pesan menunggu di antrean firmware, bukan di outbox. ✔
- Laptop perekam memakai WiFi yang sama dan baru tersambung lagi ke broker 03:57:55. Setelah itu perekam menerima **59 pesan berurutan tanpa celah** (seq 102–160). Termasuk di dalamnya seq 102–114, yang dibuat 03:56:54–03:57:18 dan tiba setelah menunggu sampai **61 detik**. Sebelum perbaikan, pesan yang menunggu lebih dari 30 detik di outbox hilang. ✔
- **Belum terverifikasi:** seq 65–101 terkirim 03:57:20–03:57:54, saat perekam belum tersambung, jadi tidak bisa dipastikan sampai ke broker. Perekam dengan persistent session juga tidak membantu: broker publik HiveMQ tidak menyimpan pesan QoS 0 untuk subscriber yang sedang terputus (dicek 03:59, hanya 1 dari ±8 pesan yang tersimpan).
- MQTT juga sempat putus sendiri 03:54:00–03:54:08 (WiFi tetap tersambung). 5 pesan antrean terkirim semua. Seq 9–14 dan 42–46 hilang karena terkirim sebelum putusnya terdeteksi (batasan QoS 0 di atas).

## Cek dashboard M6 dengan data uji ini (2026-12-11)

- Dashboard live (`--mode mqtt`, broker `broker.hivemq.com`, prefix `sic8/aura/kelas01`) berjalan sejak 03:04 dan ikut menerima semua uji di atas.
- **Kipas menyala 2,3 menit.** Ini sama dengan 70 pesan kipas ON × 2 detik di rekaman telemetry. ✔
- **Kipas sengaja tidak dinyalakan 3,4 menit** (`PANAS` + `KOSONG`). Perekam mencatat 94 pesan (±3,1 menit), tapi perekam itu kehilangan sebagian pesan, jadi angkanya sejalan. ✔
- Grafik suhu dan RH menandai titik `PANAS` dengan warna merah. Timeline kelas menampilkan blok `PANAS` dan `TIDAK_DIKENAL` (abu-abu). Status `DEVICE OFFLINE` muncul saat telemetry berhenti lebih dari 30 detik. ✔
- **Perbaikan tampilan:** di layar 1366 px, nilai "🚪 KOSONG" terpotong menjadi "KOSO…". Lebar kolom kartu diubah, dan label panjang (`TIDAK_DIKENAL`) memakai huruf lebih kecil supaya muat satu baris. Dicek di viewport 1366×900: semua nilai muat tanpa terpotong.
- Mode simulasi dicek setelah aturan smoothing diubah. Berjalan tanpa error: `TIDAK_DIKENAL` di 2 langkah awal, lalu `NYAMAN`.

**Temuan jaringan:** MQTT di ESP32 putus sendiri 10 kali dalam ±26 menit (03:38–04:04), dengan pesan "No PING_RESP" dan kadang gagal DNS, padahal status WiFi tetap tersambung. Laptop di jaringan yang sama tetap tersambung ke broker. Penyebabnya belum diketahui; kemungkinannya sinyal WiFi di ESP32 lemah atau broker publik. Antrean dari putus singkat ini terkirim utuh (5, 6, dan 13 pesan), tetapi setiap kali putus, 3–9 pesan sebelum putus terdeteksi hilang (QoS 0). Menambahkan RSSI WiFi ke telemetry akan membantu mencari penyebabnya.

## Uji M5 yang belum dilakukan

- [x] LED kuning saat `LEMBAP`: dilaporkan menyala oleh tim (2026-12-11), tanpa log.
- [ ] Siklus panas-dingin ulang dengan firmware setelah perbaikan smoothing, **dengan log direkam**. Sudah ada satu pengamatan dari tangkapan layar dashboard ±08:59–09:01 (log tidak direkam): sensor dipanaskan sampai ±34 °C, label merah `PANAS` berhenti di sekitar 30 °C, lalu menjadi `TIDAK_DIKENAL` di ±28 °C / 44 %RH (model condong `NYAMAN` dengan peluang di bawah 0,4), dan kipas menyala total 0,5 menit. Kembali `NYAMAN` di 27 °C / 46 % (peluang 0,41–0,46). Ini sesuai hasil replay. Pemanasnya membuat udara kering (RH turun sampai ±37 %), jadi kondisi `LEMBAP` tidak muncul.
- [ ] Uji offline ulang dengan laptop perekam di jaringan lain (mis. hotspot HP), supaya seluruh antrean bisa diamati sampai ke broker.
