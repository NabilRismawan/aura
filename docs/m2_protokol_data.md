# M2 — Pengambilan Data dengan Label Vote Penghuni

Tujuan M2: dataset CSV dari **sensor asli** dengan label dari **vote kenyamanan anggota tim**, bukan dari ambang angka. Dataset diambil dalam beberapa sesi dengan kondisi ruangan yang berbeda.

## Komponen M2

| File | Fungsi |
| :--- | :--- |
| [`firmware/data_logger/data_logger.ino`](../firmware/data_logger/data_logger.ino) | ESP32 membaca DHT11 tiap 2 detik dan mengirim satu baris JSON tiap 10 detik lewat Serial. Relay kipas dipaksa OFF. LED hijau berkedip = data terkirim, merah berkedip = sensor gagal. |
| [`tools/serial_logger.py`](../tools/serial_logger.py) | Menyimpan data Serial ke `data/raw/sensor_<sesi>.csv`, dengan timestamp dari jam laptop. |
| [`dashboard/vote_app.py`](../dashboard/vote_app.py) | Aplikasi vote Streamlit untuk HP anggota. Vote disimpan ke `data/raw/votes_<sesi>.csv`. |
| [`dashboard/voters.txt`](../dashboard/voters.txt) | Daftar nama voter, satu per baris. |
| [`tools/merge_votes.py`](../tools/merge_votes.py) | Menggabungkan vote dan sensor menjadi `data/labeled/dataset.csv`, lalu mencetak distribusi kelas dan checklist M2. |
| [`data/sesi_log.csv`](../data/sesi_log.csv) | Catatan kondisi tiap sesi untuk bagian Dataset di laporan. |

**Catatan MQTT:** PDF menyebut "Serial (dan MQTT jika tersambung)". Di M2 data dikirim lewat Serial saja karena laptop sudah tersambung lewat USB. MQTT ditambahkan di firmware utama M5.

---

## Definisi label untuk voter

| Label | Artinya |
| :--- | :--- |
| 🟢 **NYAMAN** | Tidak terganggu, bisa fokus belajar. |
| 🔴 **PANAS** | Terasa panas, mulai berkeringat. |
| 🟡 **LEMBAP** | Gerah, pengap, atau lengket walau suhu tidak terlalu tinggi. |

**Aturan penting:**
- Voter menilai **ruangan yang dirasakan**, bukan angka di sensor. Sebaiknya angka sensor tidak ditunjukkan ke voter selama sesi.
- Vote **sendiri-sendiri**: jangan berdiskusi atau melihat pilihan teman sebelum vote.
- **Jangan** memanaskan sensor dengan hair dryer atau meniupnya saat mengambil data training. Yang harus berubah adalah kondisi ruangannya.

---

## Persiapan (sekali saja)

1. Upload `firmware/data_logger/data_logger.ino` ke ESP32. Di laptop tim, ini sudah dilakukan dan sudah diuji.
2. Pasang Python dan paket. Di laptop tim, ini sudah ada di `.venv`. Untuk laptop lain:
   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Isi nama anggota di `dashboard/voters.txt`, ganti contoh `Anggota 1`–`Anggota 4`. Boleh pakai nama panggilan atau inisial jika tidak ingin nama lengkap ikut masuk repo publik.
4. Pastikan laptop dan semua HP voter tersambung ke **WiFi yang sama**. Jika WiFi kampus memblokir koneksi antarperangkat, pakai hotspot dari salah satu HP: laptop dan HP lain tersambung ke hotspot itu.

---

## Alur satu sesi

Semua perintah dijalankan di PowerShell dari folder repo (`cd C:\Users\USER\Documents\AURA\aura`). Ganti `S01_pagi` dengan ID sesi yang sedang berjalan, dan pakai **ID yang sama** di logger dan aplikasi vote.

1. **Letakkan sensor** di tengah ruangan setinggi meja (±1 m). Jauhkan dari sinar matahari langsung, kipas laptop, dan napas orang.
2. **Terminal 1: jalankan logger** (ESP32 tercolok ke laptop):
   ```powershell
   .\.venv\Scripts\python.exe tools\serial_logger.py --port COM8 --session S01_pagi
   ```
   Baris data muncul tiap 10 detik. Jika port berbeda, cek dengan `--list`.
3. **Terminal 2: jalankan aplikasi vote:**
   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run dashboard\vote_app.py --server.address 0.0.0.0 -- --session S01_pagi
   ```
   Saat pertama kali, Windows menanyakan izin jaringan untuk Python: pilih **Private networks** saja.
4. **Anggota membuka alamat di HP.** Alamatnya tampil di sidebar aplikasi dan di terminal sebagai `Network URL`, misalnya `http://192.168.x.x:8501`. Setiap anggota memilih namanya.
5. **Tunggu ±10 menit** setelah sensor diletakkan agar pembacaan stabil, baru mulai vote.
6. **Vote tiap ronde.** Ronde berganti tiap 3 menit. Aplikasi menampilkan hitung mundur dan pengingat jika kamu belum vote. Satu orang dihitung sekali per ronde; jika vote diganti, vote terakhir yang berlaku.
7. **Isi `data/sesi_log.csv`**: tanggal, jam, lokasi, cuaca, pintu/jendela, kipas ruangan, jumlah orang, voter yang hadir, dan catatan. Kolom yang tidak diketahui diisi `tidak dicatat`, jangan ditebak.
8. **Akhiri sesi** dengan `Ctrl+C` di kedua terminal.
9. **Gabungkan dan cek distribusi:**
   ```powershell
   .\.venv\Scripts\python.exe tools\merge_votes.py
   ```
   Script mencetak jumlah ronde yang dipakai atau dibuang, baris per kelas, baris per sesi × kelas, dan checklist M2.

**Aturan penggabungan:** label ronde = suara terbanyak. Ronde dibuang jika suaranya seri, vote kurang dari 2, atau data sensor di sekitar ronde kurang dari 3 pembacaan. Fitur = rata-rata suhu dan kelembapan dalam ±1 menit di sekitar median waktu vote. Detail tiap ronde disimpan di `data/labeled/rounds_detail.csv`.

---

## Rencana sesi

Kolom kelas adalah perkiraan. Label sebenarnya tetap dari vote. Setiap kelas harus muncul di **minimal 2 sesi berbeda**.

| Sesi | Waktu | Kondisi ruangan | Kelas yang diharapkan | Durasi | Ronde (3 menit) |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `S01_pagi` | Pagi 07.00–08.00 | Pintu & jendela terbuka, kipas ruangan mati | NYAMAN | 60 menit | 20 |
| `S02_siang_tutup` | Siang 12.00–13.00 | Pintu & jendela tertutup, kipas mati | PANAS | 60 menit | 20 |
| `S03_sore` | Sore 15.00–16.00 | Jendela terbuka | NYAMAN / PANAS | 60 menit | 20 |
| `S04_habis_hujan` | Setelah hujan | Jendela tertutup | LEMBAP | 60 menit | 20 |
| `S05_siang_kipas` | Siang 11.00–12.00 | Kipas ruangan menyala | NYAMAN / PANAS | 60 menit | 20 |
| `S06_pagi_ramai` | Pagi, ruangan penuh orang | Pintu tertutup | LEMBAP / PANAS | 60 menit | 20 |
| `S07_siang_tutup2` | Siang, hari lain | Pintu & jendela tertutup, kipas mati | PANAS | 60 menit | 20 |
| `S08_mendung` | Setelah hujan / pagi mendung | Pintu tertutup | LEMBAP | 60 menit | 20 |
| `S09`, `S10` | Cadangan | Ulangi kondisi untuk kelas yang masih kurang | — | 60 menit | 20 |

### Berapa baris yang dihasilkan?

Dengan ronde 3 menit, satu sesi 60 menit menghasilkan 20 ronde. Misalkan sekitar 85% ronde valid (sisanya seri atau vote kurang):

| Mode penggabungan | Baris per sesi 60 menit | Untuk 150 baris | Untuk 250 baris |
| :--- | :--- | :--- | :--- |
| **Rata-rata per ronde** (default) | ±17 | ±9 sesi | ±15 sesi |
| **Per-bacaan** (`--per-bacaan`) | ±200 | 1 sesi (tapi tetap butuh ≥8 sesi untuk split per sesi) | 2 sesi (sama) |

**Rekomendasi:** ambil **8–10 sesi × 60 menit**. Jalankan `merge_votes.py` dalam kedua mode, lalu pilih:
- Jika mode rata-rata sudah ≥150 baris, pakai mode itu. Setiap baris berasal dari satu ronde vote, jadi datanya paling bersih.
- Jika belum, pakai `--per-bacaan` sesuai opsi di PDF. Baris dalam satu ronde akan mirip satu sama lain, jadi **split train/test di M3 wajib per sesi**, dan hal ini perlu ditulis di laporan.

Untuk menambah ronde, interval bisa dipercepat menjadi 2 menit (`-- --session ... --interval-menit 2`). Jika memakai mode per-bacaan dengan interval 2 menit, gabungkan dengan `--window-s 45` agar jendela antarronde tidak tumpang tindih.

**Mode khusus waktu mepet (dipakai mulai sesi `S02`, 2026-12-10):** `-- --session S02 --interval-menit 0.5 --maju-jika-lengkap`. Ronde paling lama 30 detik, tetapi langsung berganti begitu semua nama di `voters.txt` sudah vote (paling cepat 10 detik, sama dengan jeda baca sensor). Gabungkan dengan `merge_votes.py --window-s 15 --maks-lonjakan 0.5`. Opsi `--maks-lonjakan` membuang ronde yang jendela sensornya memuat bacaan berubah lebih dari 0,5 °C per 10 detik (udara ruangan tidak berubah secepat itu). Nilai sensor tidak diubah, rondenya saja yang tidak dipakai, dan statusnya `sensor_lonjak` di `rounds_detail.csv`. `tools/pantau_data.py` memakai filter yang sama secara bawaan. `dataset.csv` ditulis **tanpa timestamp** (kolom `session_id, temperature, humidity, n_votes, label`), karena waktu bukan fitur model. Waktu tiap ronde tetap ada di `rounds_detail.csv` dan `data/raw/` untuk audit. Karena ronde bisa lebih pendek dari jendela ±15 detik, ronde yang berdekatan bisa memakai sebagian bacaan sensor yang sama. Baris-barisnya jadi sangat mirip, jadi split per sesi wajib dan mode ini **harus disebut di laporan**. Sistem akhir dan sesi normal tetap memakai ronde berbasis jam (tanpa opsi ini).

### Jika waktu habis dan data masih kurang

Urutan yang jujur, dari yang paling baik:
1. **Tambah sesi asli** untuk kelas yang paling sedikit, walau hanya 30–45 menit.
2. **Gabungkan dengan `--per-bacaan`** (dan `--window-s 45` untuk ronde 2 menit), supaya tiap bacaan sensor dalam jendela vote menjadi satu baris.
3. **Augmentasi data train** di notebook M3 (`AUGMENTASI = True`, bagian 4b). Baris train asli disalin dengan geseran kecil (±0,5 °C, ±2 %RH), dan labelnya tetap dari vote asli. Test set tidak disentuh. Notebook hanya memakai augmentasi jika skor cross-validation naik, lalu otomatis menuliskannya di `docs/m3_ringkasan_metrik.md`.

Yang **tidak boleh**: membuat baris atau label karangan lalu menyebutnya data hasil vote, atau menghitung baris augmentasi untuk syarat minimal 150 baris. Augmentasi juga ikut memperbanyak vote yang tidak konsisten, jadi tidak bisa menggantikan sesi baru.

---

## Memantau distribusi kelas selama pengambilan data

- **Di aplikasi vote:** buka panel **📊 Pantau distribusi kelas** di bagian bawah halaman. Panel ini menampilkan jumlah ronde valid per kelas untuk semua sesi, serta tabel sesi × kelas.
- **Selama sesi, di laptop:** `.\.venv\Scripts\python.exe tools\pantau_data.py --sesi <ID_sesi>`. Tracker ini menghitung baris yang lolos aturan `merge_votes.py` (min 2 vote, tidak seri, min 3 bacaan sensor) per kelas dibanding target 50 per kelas dan 150 total, diperbarui tiap 15 detik. Tracker hanya membaca data dan tidak menulis `dataset.csv`. Untuk ronde 30 detik, gabungkan dengan `merge_votes.py --window-s 15` (jendela bawaan tracker).
- **Setelah tiap sesi:** jalankan `merge_votes.py`. Lihat bagian *Baris per sesi x kelas* dan *Checklist M2*.
- Jika satu kelas tertinggal (biasanya LEMBAP), jadwalkan sesi berikutnya pada kondisi yang mendukung kelas itu, misalnya setelah hujan atau ruangan ramai dengan pintu tertutup.

---

## Selesai kalau (checklist M2)

- [ ] `data/labeled/dataset.csv` berisi minimal 150 baris, 3 kelas, dan kolom `session_id` terisi.
- [ ] Tiap kelas punya data dari minimal 2 sesi berbeda.
- [ ] Ada catatan kondisi tiap sesi (jam, cuaca, pintu, kipas) di `data/sesi_log.csv` untuk bagian Dataset di laporan.
