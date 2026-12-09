# M1 — Wiring & Uji Hardware

Dokumen ini adalah hasil M1: pin map tetap, tabel wiring, checklist keselamatan relay & kipas, tips foto wiring, dan langkah uji sketch [`firmware/hw_test/hw_test.ino`](../firmware/hw_test/hw_test.ino). Pin map ini dipakai tanpa perubahan di M2, M5, dan M7.

**Data hardware yang masih perlu dipastikan tim:**
- [x] Modul relay: *active-LOW* terkonfirmasi saat uji 2026-12-09 (klik ON saat GPIO26 LOW, lepas saat HIGH 3.3V). Jumlah channel dan tegangan modul: [ISI].
- [ ] Kipas: tegangan dan sumber dayanya (disarankan kipas DC 5V/12V, lihat bagian keselamatan).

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
| LED Merah (`PANAS`) | `GPIO21` | Output digital bebas. I2C tidak dipakai di proyek ini, jadi pin ini aman dipakai. |
| Relay CH1 (`IN1`) → kipas | `GPIO26` | Bukan pin strapping, sehingga level pin saat reset tidak mengubah mode boot. Firmware menulis level OFF sebelum `pinMode(OUTPUT)` agar kipas tidak berkedip saat boot. |
| UART2 RX ← TX ESP32-CAM | `GPIO16` | Pin bawaan UART2 di DevKit V1 (modul WROOM-32). Dipakai mulai M7. |
| UART2 TX → RX ESP32-CAM | `GPIO17` | Pasangan UART2, opsional (cadangan untuk perintah ke CAM). |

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

---

## 4. Checklist keselamatan relay & kipas

- [ ] Pakai **kipas DC tegangan rendah** (5V/12V). Hindari kipas AC 220V di breadboard. Jika terpaksa memakai AC, kabel 220V tidak boleh lewat breadboard, semua sambungan terisolasi, dan diawasi orang yang paham listrik.
- [ ] Kipas mendapat daya dari suplai terpisah, bukan dari pin ESP32.
- [ ] Beban kipas lewat `COM`–`NO`, sehingga kipas mati saat relay tidak aktif.
- [ ] Arus dan tegangan kipas di bawah rating kontak relay (lihat tulisan di badan relay, mis. `10A 30VDC`).
- [ ] Polaritas kipas DC dan suplai sudah benar sebelum dinyalakan.
- [ ] Kipas tidak menyala sesaat saat ESP32 di-reset (uji boot di atas lulus).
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
- [ ] Tahap E (kipas + suplai DC) menyusul setelah kipas tersedia, paling lambat sebelum M5.
- [ ] Foto wiring rapi sudah diambil (rubrik hardware 20%).
