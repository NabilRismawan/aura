# M1 — Wiring & Uji Hardware

Dokumen ini adalah hasil M1: pin map tetap, tabel wiring, checklist keselamatan relay & kipas, tips foto wiring, dan langkah uji sketch [`firmware/hw_test/hw_test.ino`](../firmware/hw_test/hw_test.ino). Pin map ini dipakai tanpa perubahan di M2, M5, dan M7.

**Data hardware yang masih perlu dipastikan tim:**
- [x] Modul relay: *active-LOW* terkonfirmasi saat uji 2026-12-09 (klik ON saat GPIO26 LOW, lepas saat HIGH 3.3V). Modul "2 Relay Module" 2-channel, relay JQC3F-05VDC-C 5V, kontak 10A 250VAC / 10A 30VDC.
- [x] Kipas: NMB 3108KL-04W-B40, **12V DC 0,23A** (merah +, hitam −), daya dari adaptor 12V lewat DC jack female terminal sekrup (dipasang 2026-12-10).

**Skematik:** [`docs/figures/m1_skematik.svg`](figures/m1_skematik.svg) (buka di browser, bisa di-zoom).

![Skematik rangkaian M1](figures/m1_skematik.svg)

---

## 0. Persiapan

### Barang yang dibutuhkan untuk M1

| Barang | Jumlah | Catatan |
| :--- | :--- | :--- |
| ESP32 DevKit V1 30-pin (WROOM-32) | 1 | Lihat chip USB di board (CP2102, CH340, atau FT232R) untuk driver. Board tim memakai **FT232R** (FTDI). |
| Kabel USB **data** | 1 | Konektor sesuai board (micro-USB/USB-C). Kabel "charge only" tidak bisa dipakai upload. |
| Modul DHT11 3-pin | 1 | |
| LED 5 mm merah, kuning, hijau | 1 per warna (+cadangan) | |
| Resistor 220 Ω (atau 330 Ω) | 3 (+cadangan) | |
| Modul relay 5V, 1 atau 2 channel, dengan optocoupler | 1 | |
| Kipas DC 5V atau 12V | 1 | Mis. kipas USB 5V atau kipas PC 12V 8 cm. Hindari kipas AC 220V. |
| Suplai kipas terpisah | 1 | Kipas 12V: adaptor 12V ≥1A + DC jack female ke terminal sekrup. Kipas 5V: adaptor USB/power bank + modul USB female *breakout* (atau kabel + kipas dipotong dan disambung lewat relay). |
| Breadboard 830 titik | 2 | ESP32 DevKit V1 lebar: pasang menjembatani dua breadboard agar pin di kedua sisi bisa dipakai. |
| Kabel jumper male-male dan female-male | ±20 per jenis | Female-male untuk header relay dan DHT11. |
| Obeng kecil | 1 | Untuk terminal sekrup relay. |
| Multimeter | 1 | Sangat disarankan untuk cek korsleting dan kontak relay. |
| Selotip kertas + spidol, isolasi listrik | secukupnya | Label untuk foto, isolasi sambungan kabel kipas. |

Belum perlu untuk M1 (baru di M7): ESP32-CAM AI-Thinker, programmer ESP32-CAM-MB, dan suplai 5V ≥2A.

### Software

1. Install **Arduino IDE 2.x**.
2. *File → Preferences → Additional boards manager URLs*, isi `https://espressif.github.io/arduino-esp32/package_esp32_index.json`. Lalu di *Boards Manager* install **esp32 by Espressif Systems**. Tim memakai versi **3.3.13** (rilis 4.0.0 sengaja belum dipakai karena masih baru). Kompatibilitas dengan library Edge Impulse dicek lagi di M4.
3. *Library Manager*: install **DHT sensor library** (Adafruit), dan setujui saat diminta memasang dependensinya (**Adafruit Unified Sensor**).
4. Driver USB sesuai chip di board: **FTDI VCP** untuk FT232R (board tim; biasanya terpasang otomatis lewat Windows Update), **CP210x** (Silicon Labs) untuk CP2102, atau **CH340** (WCH). Colok board, lalu pastikan muncul `COMx` di *Device Manager → Ports (COM & LPT)*.
5. Di Arduino IDE pilih *Tools → Board →* **ESP32 Dev Module** dan *Port →* `COMx` tadi.

---

## 1. Pin map ESP32 DevKit V1 dan alasannya

| Fungsi | Pin | Alasan pemilihan |
| :--- | :--- | :--- |
| DATA DHT11 | `GPIO4` | Pin I/O biasa, bukan pin flash atau strapping, tidak punya fungsi saat boot. |
| LED Hijau (`NYAMAN`) | `GPIO18` | Output digital bebas, tidak memengaruhi mode boot. |
| LED Kuning (`LEMBAP`) | `GPIO19` | Output digital bebas, berdampingan dengan GPIO18 sehingga kabel rapi. |
| LED Merah (`PANAS`) | `GPIO21` | Output digital bebas. GPIO21 adalah SDA bawaan I2C, jadi OLED (M5) dipindah ke GPIO32/33. |
| Relay CH1 (`IN1`) → kipas | `GPIO26` | Bukan pin strapping, sehingga level pin saat reset tidak mengubah mode boot. Firmware menulis level OFF sebelum `pinMode(OUTPUT)` agar kipas tidak berkedip saat boot. |
| UART2 RX ← TX ESP32-CAM | `GPIO16` | Pin bawaan UART2 di DevKit V1 (modul WROOM-32). Dipakai mulai M7. |
| UART2 TX → RX ESP32-CAM | `GPIO17` | Pasangan UART2, opsional (cadangan untuk perintah ke CAM). |
| OUT PIR HC-SR501 (M5, opsional) | `GPIO27` | Input digital biasa, bukan pin strapping. Firmware memakai pull-down internal agar kabel lepas tidak memicu gerakan palsu. |
| OLED SDA / SCL (M5, opsional) | `GPIO32` / `GPIO33` | I2C bisa dipetakan ke pin mana pun di ESP32; pin bawaan (21/22) tidak dipakai karena GPIO21 sudah untuk LED merah. |

**Pin yang sengaja dihindari:**
- `GPIO6–11`: terhubung ke flash internal. Memakainya membuat ESP32 crash.
- `GPIO34–39`: hanya input, tidak bisa menyalakan LED atau relay.
- `GPIO0, 2, 5, 12, 15`: pin *strapping*. Level pin saat boot menentukan mode boot atau tegangan flash, sehingga beban seperti relay atau LED bisa membuat board gagal boot.
- `GPIO1, 3`: UART0 yang dipakai Serial USB untuk upload dan Serial Monitor.

> **Peringatan:** GPIO16/17 aman di DevKit V1 (WROOM-32). Jika nanti board diganti ke modul **WROVER** (yang punya PSRAM), GPIO16/17 dipakai PSRAM dan UART harus dipindah ke pin lain.

---

## 2. Tabel wiring

| Komponen | Pin komponen | Pin ESP32 / tujuan | Catatan |
| :--- | :--- | :--- | :--- |
| DHT11 (modul 3-pin) | `VCC` / `+` | `3V3` | Modul 3-pin umumnya sudah punya resistor pull-up. |
| | `DATA` / `S` | `GPIO4` | Jika memakai sensor 4-pin tanpa modul, tambahkan pull-up **4.7–10 kΩ** dari `DATA` ke `3V3`. |
| | `GND` / `-` | `GND` | |
| LED Hijau | Anoda (kaki panjang) | `GPIO18` | Katoda → resistor **220 Ω** → `GND`. |
| LED Kuning | Anoda | `GPIO19` | Katoda → resistor **220 Ω** → `GND`. |
| LED Merah | Anoda | `GPIO21` | Katoda → resistor **220 Ω** → `GND`. |
| Modul relay | `VCC` | `VIN` (5V dari USB) | Untuk modul relay 5V. |
| | `GND` | `GND` | |
| | `IN1` | `GPIO26` | *Active-LOW*: `LOW` = kipas ON. |
| | `IN2` | tidak dipakai | Hanya jika modul 2-channel. Biarkan tidak tersambung (kanal tetap OFF). |
| Relay CH1 (sisi beban) | `COM` | `+` suplai kipas | |
| | `NO` | `+` kipas | Pakai **NO** (*normally open*) agar kipas mati saat relay tidak aktif atau ESP32 reset. |
| Kipas DC | `-` | `-` suplai kipas | |
| ESP32-CAM (mulai M7) | Pin TX UART (ditentukan di M7) | `GPIO16` | Logika 3.3V, aman langsung tanpa level shifter. Pin di sisi ESP32-CAM dipilih di M7 agar tidak bentrok dengan kamera dan pin strapping. |
| | `GND` | `GND` | Wajib disatukan agar UART terbaca. |
| PIR HC-SR501 (M5, opsional) | `VCC` | `VIN` (5V) | Modul butuh 4,5–20 V. |
| | `OUT` | `GPIO27` | Sinyal keluaran 3,3 V, aman langsung ke ESP32. |
| | `GND` | `GND` | |
| OLED 0.96" I2C (M5, opsional) | `VCC` | `3V3` | Modul SSD1306 128×64. |
| | `GND` | `GND` | |
| | `SDA` | `GPIO32` | |
| | `SCL` | `GPIO33` | |

**Pengaturan PIR HC-SR501:** jumper di posisi **H** (*repeat trigger*), potensiometer **Tx** (waktu tahan) diputar ke **minimum** (berlawanan arah jarum jam) karena firmware sendiri menahan status `ADA_ORANG` selama 60 detik sejak gerakan terakhir (`PIR_TAHAN_MS`, semula 3 menit), dan potensiometer **Sx** (sensitivitas) di tengah. Setelah dinyalakan, PIR butuh ±1 menit pemanasan; selama itu firmware menganggap ada orang. Letakkan PIR **minimal 10–20 cm dari antena ESP32** (ujung board berpola zig-zag) karena sinyal WiFi bisa memicu deteksi palsu. Arahkan ke area duduk mahasiswa, bukan ke pintu atau kipas.

**OLED:** firmware mencari alamat `0x3C` lalu `0x3D`. Jika tidak ketemu, Serial menampilkan `[OLED] tidak terdeteksi` dan sistem tetap jalan tanpa layar.

**Expansion board (HW-777):** jika ESP32 dipasang di expansion board, setiap GPIO punya baris 3 pin `S` / `V` / `G`. Hanya **S** (pin paling luar, terjauh dari ESP32) yang tersambung ke GPIO; `V` adalah daya (3,3 V atau 5 V, dipilih jumper kuning dekat tulisan "PWR LED") dan `G` adalah GND. Kabel sinyal di kolom `V`/`G` membuat pin terbaca mengambang di sketch uji. Di HC-SR501, **OUT selalu kaki tengah**; jangan mencolok tiga kabel PIR berurutan apa adanya ke satu baris S-V-G, karena VCC akan masuk ke S. Jangan menguji PIR tanpa GND: modul akan melayang dan pin sinyal ikut terbaca HIGH.

**Hasil uji hardware (2026-12-10, sketch `firmware/hw_test_pir_oled`):**

| Modul | Hasil | Status di firmware M5 |
|---|---|---|
| OLED SSD1306 (SDA `GPIO32`, SCL `GPIO33`) | Terdeteksi di `0x3C`, layar tampil | Dipakai (`PAKAI_OLED 1`) |
| PIR HC-SR501 (modul lama) | OUT selalu HIGH, juga saat kubah ditutup, di `GPIO27` maupun `GPIO13`. Kemungkinan modul rusak (wiring belum bisa dipastikan) | Diganti |
| PIR HC-SR501 (modul pengganti, uji 2026-12-11, `GPIO27`, VCC ke VIN 5V) | Tidak ada picu selama pemanasan 60 detik. Saat ada gerakan: 19 picu dalam ±3 menit, OUT HIGH 1,1 detik tiap picu (Tx minimum). Saat diam / kubah ditutup: OUT LOW tanpa picu selama 80 detik. Log Serial direkam lewat `arduino-cli monitor` | **Dipakai** (`PAKAI_PIR = true`) |

Prosedur uji PIR (dipakai juga untuk modul pengganti): jalankan sketch uji, dan pastikan (setelah pemanasan 1 menit) layar berubah ke "diam" dalam ±5 detik saat kubah ditutup mug dan ke "GERAK!" saat tangan dilambaikan. Baru setelah itu `PAKAI_PIR` diubah menjadi `true`. Baris `[DIAG] PIR OUT ... LOW` saat boot itu normal: OUT PIR yang menyala memang LOW selama tidak ada gerakan.

**Perhitungan resistor LED:** (3.3 V − ~2.0 V tegangan LED) / 220 Ω ≈ 6 mA per LED. Cukup terang dan jauh di bawah batas arus aman pin ESP32. Nilai 220–330 Ω sama-sama aman.

**Ground:** `GND` ESP32, DHT11, modul relay, dan (nanti) ESP32-CAM disatukan di rail `GND` breadboard. Untuk kipas DC tegangan rendah, `-` suplai kipas boleh ikut disatukan. **Jangan** menyatukan ground jika memakai kipas AC 220V.

**Daya kipas:** kipas tidak boleh mengambil daya dari pin `3V3` atau `VIN` ESP32. Arus motor kipas bisa membuat tegangan ESP32 turun dan board reset (*brownout*). Pakai adaptor atau power bank terpisah sesuai tegangan kipas.

**Catatan relay 5V + logika 3.3V:** pada sebagian modul relay 5V *active-LOW*, level `HIGH` 3.3V dari ESP32 tidak cukup untuk mematikan relay sepenuhnya. Saat uji, pastikan relay benar-benar berbunyi klik OFF. Jika relay tetap ON:
1. Jika modul punya jumper `JD-VCC`: lepas jumper, sambungkan `JD-VCC` ke 5V dan `VCC` ke 3V3.
2. Atau pakai transistor NPN sebagai driver, atau modul relay dengan pemicu 3.3V.

---

## 3. Merakit dan menguji bertahap

Pasang komponen **satu kelompok per tahap**, jangan sekaligus. Kalau ada yang salah, langsung ketahuan di tahap mana. Sketch yang dipakai di semua tahap sama: `firmware/hw_test/hw_test.ino`, dengan Serial Monitor di **115200 baud**.

**Aturan setiap tahap:** cabut USB sebelum memasang kabel. Sebelum menyambung USB lagi, cek dengan multimeter (mode *continuity*) bahwa rail `3V3` dan `5V` **tidak** tersambung ke `GND`.

| Tahap | Yang dipasang | Hasil yang seharusnya terlihat |
| :--- | :--- | :--- |
| A | ESP32 saja | Upload berhasil. Serial menampilkan header pin map, `[LED] Aktif: ...` tiap 1 detik, dan `[RELAY] Kipas: ON/OFF` tiap 5 detik. `[DHT11] ERROR ... NaN` **wajar** karena sensor belum dipasang. |
| B | 3 LED + resistor | LED hijau → kuning → merah menyala bergantian tiap 1 detik, sesuai log `[LED]`. |
| C | DHT11 | Error NaN hilang. `[DHT11] Suhu ... Kelembapan ...` tiap 2 detik dengan nilai wajar ruang kelas (sekitar 25–35 °C, 50–90 %). Hembuskan napas ke sensor: kelembapan naik. |
| D | Relay (VCC, GND, IN1), **tanpa kipas** | Relay berbunyi klik dan LED indikator di modul menyala/mati tiap 5 detik. Multimeter *continuity* di `COM`–`NO`: tersambung saat log `ON`, putus saat `OFF`. |
| E | Kipas + suplainya lewat `COM`–`NO` | Cabut **semua** daya dulu, cek polaritas kipas, lalu nyalakan. Kipas ON/OFF tiap 5 detik mengikuti log `[RELAY]`. |
| F | Uji boot | Tekan tombol `EN` beberapa kali. Kipas **tidak boleh** menyala sesaat saat ESP32 baru hidup. |

Rentang ukur DHT11 adalah 0–50 °C dan 20–90 % RH.

**Masalah yang sering muncul:**
- **Upload gagal** (`Failed to connect to ESP32` / `Wrong boot mode`): tekan dan tahan tombol `BOOT` saat muncul `Connecting....`, lepas setelah upload mulai. Pastikan kabel USB adalah kabel data dan port `COM` yang dipilih benar.
- **`COM` tidak muncul** di Device Manager: driver CP210x/CH340 belum terpasang, atau kabel USB hanya untuk charge.
- **NaN beruntun** setelah DHT11 dipasang: periksa kabel `DATA` di GPIO4, `VCC` ke 3V3, `GND`, dan pull-up (untuk sensor 4-pin). Satu NaN sesekali masih wajar untuk DHT11.
- **Relay tidak mau OFF**: lihat catatan relay 5V + logika 3.3V di bagian 2. Kalau relay kebalikannya (ON saat log `OFF`), ubah `RELAY_ACTIVE_LOW` menjadi `false` di sketch.
- **ESP32 reset sendiri saat kipas menyala**: kipas masih mengambil daya dari ESP32, atau suplainya terlalu lemah. Pisahkan suplai kipas.
- **Relay klik tapi kipas diam** (dialami 2026-12-10): uji dulu kipas langsung ke adaptor. Jika kipas berputar, masalahnya di sisi relay. Kabel beban mungkin terpasang di 3 sekrup milik relay yang tidak klik (di modul 2-channel, tiap relay punya grup 3 sekrup sendiri), atau ujung pin dupont tidak terjepit sekrup. Pakai kabel yang dikupas ±5 mm, bukan pin dupont, di terminal sekrup. `COM` hampir selalu terminal tengah. Bedakan `NO`/`NC` dengan tulisan PCB atau multimeter *continuity*.
- **Relay ON terus saat `data_logger` jalan** (dialami 2026-12-10): ini bug firmware, bukan wiring. Di core ESP32 3.x, `digitalWrite` sebelum `pinMode` diabaikan, sehingga GPIO26 keluar LOW dan relay active-LOW menyala. `hw_test` tidak memperlihatkan bug ini karena menulis ulang relay tiap 5 detik. Ciri-cirinya: relay langsung mati saat kabel `IN1` dicabut. Sudah diperbaiki di keempat sketch ESP32 dengan urutan `gpio_set_level` → `pinMode` → `digitalWrite`. Setelah `data_logger` versi perbaikan di-upload, LED relay mati dan kipas diam (dicek 2026-12-10).

---

## 4. Checklist keselamatan relay & kipas

- [ ] Pakai **kipas DC tegangan rendah** (5V/12V). Hindari kipas AC 220V di breadboard. Jika terpaksa memakai AC, kabel 220V tidak boleh lewat breadboard, semua sambungan terisolasi, dan diawasi orang yang paham listrik.
- [x] Kipas mendapat daya dari suplai terpisah, bukan dari pin ESP32 (adaptor 12V terpisah).
- [x] Beban kipas lewat `COM`–`NO`, sehingga kipas mati saat relay tidak aktif (uji 2026-12-10: kipas menyala bersamaan dengan LED relay).
- [x] Arus dan tegangan kipas di bawah rating kontak relay (kipas 12V 0,23A, kontak 10A 30VDC).
- [x] Polaritas kipas DC dan suplai sudah benar sebelum dinyalakan.
- [x] Kipas tidak menyala sesaat saat ESP32 di-reset (dicek ulang 2026-12-10 dengan `data_logger` versi perbaikan: tombol `EN` ditekan beberapa kali, kipas tetap diam). Sebelum perbaikan, relay ikut ON setelah boot karena bug urutan `pinMode` (lihat bagian 3).
- [ ] Cabut semua sumber daya sebelum mengubah wiring.
- [ ] Tidak ada ujung kabel terkelupas yang bisa menyentuh pin lain atau benda logam.
- [ ] Baling-baling punya pelindung dan jauh dari jari serta kabel.
- [ ] Kipas tidak meniup langsung ke DHT11, supaya pembacaan sensor tidak terganggu aliran udara kipas.

---

## 5. Tips merapikan wiring untuk foto laporan

- **Warna kabel konsisten:** merah = 3V3/5V, hitam = GND, kuning/oranye = sinyal data, biru = UART. Bedakan rail 3V3 dan 5V (mis. merah vs oranye).
- **Rail breadboard:** satu rail untuk 3V3, satu untuk 5V, keduanya berbagi GND. Beri label kecil (selotip kertas) di ujung rail.
- **Label komponen:** tempel label `DHT11`, `RELAY`, `KIPAS`, dan `ESP32-CAM` di dekat tiap komponen.
- **Kabel pendek dan lurus,** mengikuti baris breadboard, tidak menyilang di atas ESP32.
- **Urutan LED** hijau–kuning–merah berjajar, sama dengan legenda di dashboard.
- **Tata letak:** sisi sensor dan logika (DHT11, LED, ESP32) terpisah dari sisi daya (relay, suplai, kipas).
- **Foto:** ambil dari atas dengan cahaya terang dan latar polos, ditambah satu close-up per bagian. Simpan di `docs/figures/` dan sertakan tabel pin di atas di laporan.

---

## Selesai kalau (checklist M1)

- [x] Serial menampilkan suhu & kelembapan yang masuk akal tiap 2 detik tanpa NaN berulang (uji 2026-12-09: 24.4 °C, 56 %, 12 pembacaan tanpa NaN).
- [x] Tiga LED dan relay merespons sesuai sketch uji, dan relay tidak berbunyi klik saat boot (uji 2026-12-09, tahap A–D dan F).
- [x] Tahap E (kipas + suplai DC): uji 2026-12-10, kipas 12V nyala-mati tiap 5 detik mengikuti log `[RELAY]`, ESP32 tidak reset saat kipas ON. Uji boot (tahap F) dengan kipas terpasang juga lulus: kipas tetap diam saat tombol `EN` ditekan beberapa kali.
- [ ] Foto wiring rapi sudah diambil (rubrik hardware 20%).
