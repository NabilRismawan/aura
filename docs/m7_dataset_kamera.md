# M7 Bagian 1 — Dataset Kamera Okupansi

Tujuan: mengumpulkan foto kelas **asli** berlabel `KOSONG` / `ADA_ORANG` untuk melatih model okupansi di Edge Impulse. Di bagian 2, model itu berjalan di ESP32-CAM dan mengirim baris `OCC,<label>,<confidence>` ke ESP32 utama (`GPIO16`). Firmware M5 sudah memakai baris ini sebagai sumber okupansi utama.

Alat: firmware [`firmware/cam_capture`](../firmware/cam_capture/cam_capture.ino), skrip [`tools/ambil_foto_cam.py`](../tools/ambil_foto_cam.py), dan live preview [`tools/preview_cam.py`](../tools/preview_cam.py).

## 1. Persiapan

1. Pasang ESP32-CAM (AI-Thinker) di programmer **ESP32-CAM-MB**, lalu colok USB ke laptop. Port barunya biasanya bernama `USB-SERIAL CH340`. Port ini berbeda dari ESP32 utama (`COM8`), jadi logger sensor tetap bisa jalan bersamaan.
2. Upload `firmware/cam_capture`: board **AI Thinker ESP32-CAM**, partisi bawaan (*Huge APP*), port CH340. Jika upload gagal *Failed to connect*, tahan tombol `IO0` di board MB, tekan `RST`, lalu lepas keduanya dan ulangi.
3. Pasang kamera di **posisi akhir untuk demo** (tinggi dan sudut tetap) dan jangan digeser selama semua sesi. Model belajar dari pemandangan ini, jadi posisi yang berubah bisa membuat prediksi salah. Untuk mencari posisi, jalankan live preview, lalu geser kamera sambil melihat video (±10 fps) dan angka kecerahan di browser:

   ```powershell
   .\.venv\Scripts\python.exe tools\preview_cam.py --port COM9
   ```

   Halaman terbuka di `http://127.0.0.1:8090` dan hanya bisa diakses dari laptop ini. Di ruangan gelap, LED flash ESP32-CAM bisa dinyalakan dari tombol **Flash** (Redup/Sedang/Terang, maksimal 50% karena LED cepat panas dan arusnya bisa memicu *brownout*). Flash hanya untuk melihat posisi: firmware mematikannya sendiri 30 detik setelah preview ditutup, dan `ambil_foto_cam.py` tidak pernah menyalakannya, jadi foto dataset selalu tanpa flash seperti saat inferensi nanti. Posisi yang efektif:
   - Seluruh area duduk yang dipakai saat demo masuk ke gambar. Orang yang duduk terlihat minimal kepala dan bahu, jangan hanya puncak kepala.
   - Kamera lebih tinggi dari kepala orang duduk dan menghadap agak ke bawah, sehingga orang di belakang tidak tertutup orang di depan.
   - Tidak menghadap jendela atau lampu (orang jadi siluet). Kecerahan di halaman preview sebaiknya 65–180.
   - **Kipas tidak masuk gambar.** Kipas menyala bersamaan dengan `ADA_ORANG`, jadi model bisa belajar "kipas berputar = ada orang". Layar dan tirai yang bergerak juga sebaiknya di luar gambar.
   - Setelah pas, kunci kamera (selotip/dudukan) dan **hentikan preview dengan Ctrl+C** sebelum merekam. Satu port COM hanya bisa dipakai satu program.

   Foto yang diambil sebelum kamera dipindah (sesi `cam01_*`) berasal dari sudut lama. Rekam ulang `KOSONG` dan `ADA_ORANG` dari posisi baru dengan nama sesi baru. Foto lama hanya dipakai sebagai variasi tambahan di data latih, jangan sebagai data uji.
4. Ambil satu foto uji (`--uji`) dan pastikan area duduk mahasiswa terlihat dan gambarnya **tegak**. Kalau miring 90°, putar kameranya, jangan fotonya di laptop, karena di bagian 2 kamera membaca gambar mentahnya. Kalau terbalik 180°, cukup ubah `PUTAR_180` di `cam_capture`; pembalikan ini dilakukan sensor kamera sendiri (vflip + hmirror), jadi firmware bagian 2 cukup memakai nilai yang sama. Foto uji tidak masuk dataset.
5. Pengaturan cahaya kamera (`AE_LEVEL = +1`, `GAIN_MAKS = 8x` di `cam_capture`) dipilih karena foto pertama terlalu gelap (kecerahan 37/255 naik menjadi 78/255). Firmware inferensi bagian 2 wajib memakai pengaturan yang sama, termasuk `PUTAR_180 = true` untuk posisi kamera saat ini.
6. Jika Serial menampilkan `Brownout detector was triggered`, ganti kabel USB atau pindah port USB laptop.

## 2. Definisi label

| Label | Kapan dipakai |
|---|---|
| `ADA_ORANG` | Minimal satu orang terlihat di gambar, walau hanya sebagian badan. |
| `KOSONG` | Tidak ada orang sama sekali di gambar. |

Label diberikan per rekaman oleh operator, bukan ditebak belakangan. Jika ada yang masuk saat merekam `KOSONG`, hentikan rekaman (Ctrl+C). Foto yang meragukan (orang terpotong di tepi, gambar gelap total, blur) dihapus, jangan diberi label tebakan.

## 3. Kapan mengambil foto

| Waktu | Label | Contoh perintah |
|---|---|---|
| Selama sesi data S02–S07 (ada mahasiswa) | `ADA_ORANG` | `--label ADA_ORANG --sesi S02_pagi` (tiap 10 detik, sampai Ctrl+C) |
| 5–10 menit sebelum atau sesudah sesi, kelas kosong | `KOSONG` | `--label KOSONG --sesi S02_pagi --jumlah 40 --tunda 60` (jeda 60 detik untuk keluar dari pandangan kamera) |

Variasi yang dibutuhkan: pagi, siang, dan sore; lampu menyala dan mati; tirai terbuka dan tertutup; sedikit dan banyak orang; orang duduk, berdiri, dan berjalan. **Target minimal: 150 foto per label**, jumlah kedua label seimbang, dari minimal 3 sesi berbeda.

## 4. Pemeriksaan setelah merekam

Buka `data/images/KOSONG` dan `data/images/ADA_ORANG` di File Explorer (*View → Large icons*). Hapus foto yang labelnya tidak cocok. Catatan di `data/images/foto_log.csv` boleh dibiarkan; foto yang dihapus tidak ikut diunggah.

## 5. Privasi dan izin

- Beri tahu orang di kelas bahwa kamera mengambil foto untuk melatih model okupansi, dan minta izin mereka. Foto tidak dipublikasikan.
- `data/images/` masuk `.gitignore`. Jangan mengunggah foto ke repo, grup chat, atau drive publik. Proyek Edge Impulse dibuat *private*.
- Untuk laporan dan presentasi, pakai foto tanpa wajah yang bisa dikenali, atau foto yang orangnya sudah setuju.
- Hapus foto setelah lomba jika sudah tidak diperlukan.

## 6. Unggah ke Edge Impulse (awal bagian 2)

1. Buat proyek Edge Impulse **terpisah** dari model kenyamanan (M4).
2. *Data acquisition → Upload data*: pilih semua foto satu label, aktifkan **Infer from filename** (nama file diawali label).
3. Foto berurutan dari satu rekaman hampir identik. Jadi **jangan** memakai *automatic split*. Unggah foto dari satu atau dua sesi (kedua label) sebagai kategori **Testing**, dan sisanya sebagai **Training**. Prinsipnya sama dengan split per sesi di M3.

## 7. Status pengumpulan

Jumlah foto setelah pemeriksaan. Foto yang dibuang dipindah ke `data/images/_dibuang/`, tidak dihapus.

| Sesi | Tanggal | Posisi kamera | ADA_ORANG | KOSONG | Catatan |
|---|---|---|---:|---:|---|
| `cam01_siang` | 2026-12-10 | lama | – | 40 | hanya untuk variasi data latih |
| `cam01_malam` | 2026-12-10 | lama | 36 | – | hanya untuk variasi data latih |
| `cam02_malam` | 2026-12-10 | akhir | 36 | 37 | |
| `cam03_malam` | 2026-12-11 04:10–04:29 | akhir (menurut tim tidak bergeser) | 40 | 40 | Lampu menyala. ADA_ORANG hanya berisi **satu orang** (anggota tim) yang berpindah kursi, berdiri, dan berjalan. 7 foto KOSONG pertama (04:19:09–04:20:10) dibuang karena orangnya belum keluar dari pandangan kamera, lalu KOSONG direkam ulang. |
| `cam04_siang` | 2026-12-11 12:39–12:55 | akhir (menurut tim tidak bergeser) | 40 | 40 | Lampu menyala ditambah cahaya siang dari jendela. ADA_ORANG (12:39:15–12:45:45) hanya berisi **satu orang** (anggota tim). KOSONG (12:48:27–12:54:57) direkam setelah jeda 2 menit. Tidak ada foto yang dibuang. |
| `cam05_siang` | 2026-12-11 13:20–13:36 | akhir (menurut tim tidak bergeser) | 40 | 40 | **Lampu mati**, hanya cahaya siang dari jendela. ADA_ORANG (13:20:42–13:27:13) hanya berisi **satu orang** (anggota tim). KOSONG (13:29:38–13:36:08) direkam setelah jeda 2 menit. Tidak ada foto yang dibuang. |
| **Total** | | | **192** | **197** | Dari posisi akhir saja: 156 ADA_ORANG, 157 KOSONG (4 sesi) |

Pemeriksaan `cam03_malam` dilakukan secara numerik (gambar 80×60 skala abu-abu, tanpa membuka foto):
- Selisih rata-rata tiap foto terhadap median foto KOSONG sesi itu: KOSONG 1,4–1,5 dan ADA_ORANG 14,0–18,6. Tidak ada foto yang labelnya meragukan.
- Kecerahan 103–111. Tidak ada foto yang buram.
- Latar kosong `cam03_malam` cukup berbeda dari `cam02_malam` (korelasi 0,77, selisih rata-rata 29 dari 255, kecerahan 106 vs 93), padahal menurut tim kamera tidak bergeser. Kemungkinan penyebabnya adalah lampu atau barang di ruangan yang berbeda. Karena itu, nanti saat model diuji per sesi, hasil yang jauh lebih buruk di salah satu sesi bisa disebabkan oleh perbedaan latar ini.

Pemeriksaan `cam04_siang` (cara yang sama):
- Selisih terhadap median foto KOSONG sesi itu: KOSONG 1,2–2,4 dan ADA_ORANG 15,8–22,7. Tidak ada foto yang labelnya meragukan.
- Kecerahan 104–115, ketajaman 84–100 (cam03: serupa). Tidak ada foto yang buram.
- Latar kosong `cam04_siang` sangat mirip dengan `cam03_malam` (korelasi 0,95, selisih rata-rata 12,7), jadi posisi kamera memang tidak berubah. Terhadap `cam02_malam` korelasinya 0,75 (selisih 32,4), sama seperti cam03, yang mendukung dugaan bahwa ruangan saat cam02 yang berbeda.

Pemeriksaan `cam05_siang` (cara yang sama):
- Selisih terhadap median foto KOSONG sesi itu: KOSONG 1,3–2,1 dan ADA_ORANG 5,4–19,6. Nilai ADA_ORANG lebih kecil daripada sesi lain, jadi diperiksa lagi: di setiap foto ADA_ORANG, 4–17 % piksel berubah nyata dan perubahannya terkumpul di satu area, sedangkan di foto KOSONG tidak ada piksel yang berubah nyata. Tidak ada foto yang labelnya meragukan.
- Kecerahan 90–107 (dengan lampu menyala di cam04: 104–115). Auto exposure menutupi sebagian besar perbedaan cahaya. Ketajaman 77–92, tidak ada yang buram.
- Latar kosong vs `cam04_siang`: korelasi 0,91 (kecerahan 94 vs 111).

**Temuan: area yang selalu berubah di foto ADA_ORANG (penyebab belum diketahui).** Untuk tiap sesi dihitung bagian gambar yang berubah nyata (lebih dari 25/255 setelah pergeseran kecerahan global dibuang) di **≥90 %** foto ADA_ORANG:

| Sesi | Bagian gambar | Letak |
|---|---:|---|
| `cam02_malam` | 10,2 % | menyebar di seluruh gambar |
| `cam03_malam` | 7,5 % | bawah-tengah |
| `cam04_siang` | 7,6 % | bawah-tengah |
| `cam05_siang` | 2,5 % | kecil, kanan-bawah |

Karena orangnya berpindah tempat, area seperti ini seharusnya kecil. Ada dua kemungkinan: orangnya sering berada di tempat yang sama, atau ada benda (kursi, tas, laptop) yang posisinya berbeda saat ADA_ORANG dan saat KOSONG. Tim belum bisa memastikan (2026-12-11), dan fotonya tidak dibuka dalam pemeriksaan ini. Kemungkinan kedua berisiko: model bisa belajar dari posisi benda, bukan dari orangnya. Untuk mengecek, bandingkan `KOSONG.cam04_siang_20261211_124827.jpg` dengan `ADA_ORANG.cam04_siang_20261211_124415.jpg`. Untuk sesi berikutnya:
- Rekam KOSONG dengan posisi kursi dan barang yang **bervariasi** (kursi ditarik atau didorong, tas di meja atau tidak).
- Saat ADA_ORANG, pakai seluruh area kelas, termasuk sisi kiri, kanan, dan bagian jauh.
- Saat model dievaluasi per sesi (M7 bagian 2), periksa juga foto yang salah tebak untuk melihat apakah kesalahannya berhubungan dengan posisi benda.

**Status target:** dari posisi akhir sudah ada 156 ADA_ORANG dan 157 KOSONG dari 4 sesi, jadi target ≥150 per label tercapai. Yang masih kurang adalah variasi: **lebih dari satu orang** (dengan izin) dan pagi/sore. Semua foto ADA_ORANG dari posisi akhir hanya berisi satu orang yang sama, jadi model mungkin belum bisa mengenali orang lain atau kelas yang ramai.
