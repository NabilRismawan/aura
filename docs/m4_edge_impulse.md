# M4: Model kenyamanan di Edge Impulse

Tujuan: melatih model `NYAMAN / LEMBAP / PANAS` dari `temperature` dan `humidity` di Edge Impulse Studio, lalu mengekspornya sebagai **Arduino library** untuk firmware M5 ([`firmware/esp32_comfort`](../firmware/esp32_comfort/esp32_comfort.ino)).

Masukan: `data/edge_impulse/train.csv` (8.180 baris) dan `test.csv` (4.317 baris) dari notebook M3. Split-nya per sesi/bangunan dan dipakai apa adanya. Studio **tidak boleh** membagi ulang data secara acak, karena baris dari bangunan yang sama bisa jatuh ke train dan test sekaligus, sehingga skor test terlihat lebih bagus dari kenyataan.

Ada dua model (lihat bagian 5):

| Model | Data latih | Data test | Status |
|---|---|---|---|
| v1 | 70 % bangunan ASHRAE (`train.csv`) | 30 % ASHRAE + 173 baris AURA (`test.csv`) | disimpan sebagai versi **v1** di *Versioning* |
| **Akhir** | 100 % ASHRAE (`akhir/train.csv`, 12.324 baris) | hanya 173 baris AURA (`akhir/test.csv`) | yang ada di proyek sekarang, dipakai untuk deployment |

## 1. Buat proyek (satu anggota tim, sekali saja)

1. Daftar atau masuk di [studio.edgeimpulse.com](https://studio.edgeimpulse.com). Password diisi sendiri, jangan dibagikan.
2. **Create new project** → beri nama persis **`AURA`**. Nama ini menentukan nama header library (`AURA_inferencing.h`) yang sudah dipakai firmware M5. Jika nama lain dipakai, baris `#include` di firmware juga harus diganti.
3. Jadikan proyek **private**. Anggota tim lain diundang lewat *Dashboard → Collaborators*.

## 2. Simpan API key di `.env` (tidak ikut di-commit)

1. Studio → **Dashboard → Keys** → salin API key proyek (diawali `ei_`).
2. Di folder repo, salin `.env.example` menjadi `.env`, lalu ganti nilai `EI_API_KEY`.
3. Isi `.env` harus satu baris berbentuk `EI_API_KEY=ei_...`. Bagian `EI_API_KEY=` jangan ikut terhapus saat key ditempel.
4. `.env` sudah masuk `.gitignore`. Jangan tempel key ke chat, grup, atau AI.

API key bawaan cukup untuk mengunggah dan membaca data. Impulse dirancang langsung di Studio.

```powershell
Copy-Item .env.example .env
```

```powershell
notepad .env
```

## 3. Unggah data

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

```powershell
.\.venv\Scripts\python.exe tools\upload_edge_impulse.py --cek
```

```powershell
.\.venv\Scripts\python.exe tools\upload_edge_impulse.py
```

- `--cek` hanya memeriksa data dan menampilkan contoh sampel, tanpa mengunggah.
- Satu baris CSV menjadi satu sampel. `train.csv` masuk kategori **Training**, `test.csv` masuk **Test**.
- Nama sampel: `training_00001_NYAMAN`, `testing_00001_PANAS`, dan seterusnya. Nomornya sama dengan urutan baris di CSV.
- Jika unggahan terputus, jalankan ulang perintah yang sama. Sampel yang sudah ada dilewati.
- Jika dataset M3 berubah (notebook dijalankan ulang), cek dulu apakah `train.csv` berubah. Jika berubah, hapus semua sampel lama di Studio lalu unggah ulang. Jika hanya baris di akhir `test.csv` yang bertambah, cukup jalankan skrip unggah lagi.

Cek di Studio → **Data acquisition** (model v1):

| Kategori | NYAMAN | LEMBAP | PANAS | Total |
|---|---|---|---|---|
| Training | 4.792 | 1.694 | 1.694 | 8.180 |
| Test | 2.503 | 931 | 883 | 4.317 |

### Data model akhir

```powershell
.\.venv\Scripts\python.exe tools\ei_data_akhir.py
```

```powershell
.\.venv\Scripts\python.exe tools\upload_edge_impulse.py --folder data\edge_impulse\akhir
```

`ei_data_akhir.py` memindahkan bagian ASHRAE dari `test.csv` ke train dan menyisakan 173 baris AURA di test. Skrip ini memeriksa dulu bahwa baris AURA di `test.csv` sama persis dengan `data/labeled/dataset.csv`. Baris ke-1 sampai 8.180 di `akhir/train.csv` sama dengan `train.csv`, jadi sampel Training lama tetap dipakai dan hanya `training_08181` sampai `training_12324` yang diunggah. Sebelum mengunggah, semua sampel **Test** lama dihapus di Studio (*Data acquisition → Test → pilih semua → Delete*), karena API key bawaan tidak boleh menghapus sampel. Isi proyek sesudahnya (dicek lewat API 2026-12-11, nama dan label semua sampel cocok dengan CSV):

| Kategori | NYAMAN | LEMBAP | PANAS | Total |
|---|---|---|---|---|
| Training | 7.244 | 2.559 | 2.521 | 12.324 |
| Test | 51 | 66 | 56 | 173 |

Catatan model v1: test berisi 4.144 baris ASHRAE dan 173 baris AURA (S01_pagi 16, S02 121, S03 36). Pembaruan 2026-12-11: setelah S02 dan S03 digabung, notebook M3 dijalankan ulang. `train.csv` tidak berubah sama sekali, jadi model tidak perlu dilatih ulang; hanya 157 baris AURA baru (`testing_04161` sampai `testing_04317`) yang ditambahkan ke Test. Sampel `testing_04145` sampai `testing_04160` (S01_pagi) masih berisi nilai lama dari jendela ±60 detik; untuk menyamakannya dengan `test.csv` (jendela ±15 detik), hapus ke-16 sampel itu di Studio lalu jalankan ulang skrip unggah (API key bawaan tidak boleh menghapus sampel).

Rasio train/test sekitar 66/34 (model akhir: 99/1). Studio mungkin menyarankan *Perform train/test split*: **abaikan**, supaya split per sesi dari M3 tetap terjaga.

## 4. Desain impulse

Syarat dari firmware M5: input model tepat **2 nilai mentah** dengan urutan `[temperature, humidity]` (`EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE == 2`). Jadi tidak boleh ada blok yang mengubah jumlah atau urutan fitur.

Saat *Create impulse* pertama kali dibuka, Studio meminta **target device**. Pilih ESP32 (**Espressif ESP-EYE (ESP32 240MHz)**). RAM, ROM, dan latency biarkan bawaan. Target ini hanya dipakai untuk memperkirakan latensi dan memori, dan bisa diganti kapan saja.

Studio mengenali data ini sebagai data tabular (dicek 2026-12-10). Blok input yang muncul otomatis adalah **Features**, berisi *Input features (2): temperature, humidity*. Tidak ada window size yang perlu diatur.

| Blok | Pilihan |
|---|---|
| Input | **Features**: `temperature`, `humidity`, *Train on data subset* 100 % |
| Processing | **Raw data**, kedua sumbu dicentang. Hasilnya tetap **2 fitur**. |
| Learning | **Classification** (3 kelas) |
| Learning | **Anomaly Detection (K-means)**, cluster count 32, kedua sumbu. Skornya dipakai firmware untuk status `TIDAK_DIKENAL` (`AMBANG_ANOMALI`). |

## 5. Latih dan uji

Pengaturan yang dipakai (dicek 2026-12-10, pengaturan Classifier juga dibaca lewat API):

1. **Raw data → Generate features**: *Normalize features* = **Normalize using scikit-learn's StandardScaler**, *Calculate feature importance* dinyalakan. Rata-rata dan simpangan baku dihitung dari data train, lalu ikut dipakai saat inferensi, jadi firmware tetap mengirim suhu dan RH mentah.
2. **Classifier**: 100 training cycles, learning rate 0.005, validation 20 %, **Auto-weight classes** aktif. Arsitektur bawaan: Input 2 → Dense 20 → Dense 10 → Output 3.
3. **Anomaly detection**: cluster count 32, *Start training*.
4. **Model testing**: ikon ⚙ di panel *Test data* → *Minimum confidence rating* = **0** (anomali tetap 0.3) → **Classify all**. Dengan ambang bawaan 0,6, sebagian besar prediksi ditandai *uncertain* dan dihitung salah (akurasi hanya 28 %), padahal M3 dihitung tanpa ambang.

Mengapa normalisasi perlu: tanpa normalisasi, skala suhu (≈28) dan RH (≈60) berbeda sehingga jaringan hampir tidak belajar. Loss-nya 1,04, hampir sama dengan menebak acak (1,10), dan F1 PANAS hanya 0,25. Uji tiruan jaringan yang sama di laptop memberi macro-F1 test 0,45 tanpa normalisasi dan 0,50 dengan normalisasi. Model klasik (Random Forest, XGBoost, SVM) di Studio hanya tersedia untuk paket Enterprise.

### Hasil model v1 (float32)

| Kelas | Recall test | F1 test* | Decision Tree M3 (recall / F1) |
|---|---|---|---|
| LEMBAP | 31,4 % | 0,28 | 0,33 / 0,31 |
| NYAMAN | 69,0 % | 0,72 | 0,68 / 0,73 |
| PANAS | 48,9 % | 0,50 | 0,53 / 0,48 |
| **Macro-F1** | | **0,50** | **0,506** |
| **Akurasi** | **56,80 %** | | 57,5 % |

\*Test set 4.317 sampel (4.144 ASHRAE + 173 AURA), *Classify all* 2026-12-11. F1 per kelas diambil dari baris *F1 SCORE* di Studio, dan macro-F1 adalah rata-ratanya. Metrik lain dari Studio: weighted F1 0,58, AUC 0,71. Akurasi validation 55,3 %. Kesimpulan: model Edge Impulse setara Decision Tree M3, dan keduanya di atas aturan if-else (macro-F1 0,428).

#### Khusus 173 baris AURA (sensor dan vote tim sendiri, tidak pernah dipakai melatih)

Prediksi per sampel diambil dari hasil *Classify all* lewat API (`classify/all/result`, varian float32, kelas dengan skor tertinggi).

| Model | Akurasi | Macro-F1 | F1 NYAMAN / PANAS / LEMBAP |
|---|---|---|---|
| Decision Tree M3 | 78,6 % | 0,784 | 0,98 / 0,62 / 0,75 |
| **Model Edge Impulse** | **65,9 %** | **0,644** | 0,70 / 0,84 / 0,40 |
| Aturan if-else terbaik | 57,8 % | 0,484 | 0,64 / 0,81 / 0,00 |

Kesalahan terbesar model Edge Impulse di data AURA: 41 dari 66 vote LEMBAP ditebak NYAMAN. Akurasi per sesi: S01_pagi 87,5 %, S02 68,6 %, S03 47,2 %. Di 29,1–32,0 °C vote antarsesi bertentangan (S02 memilih LEMBAP, S03 memilih PANAS), jadi tambahan sesi di rentang itu adalah cara paling langsung untuk memperbaiki hasil.

### Hasil model akhir (float32, dilatih 2026-12-11)

Model v1 disimpan dulu sebagai versi **v1** di *Versioning*. Model akhir dilatih **satu kali** dengan pengaturan yang sama persis (StandardScaler, 100 cycles, learning rate 0.005, validation 20 %, auto-weight, Dense 20 → Dense 10, K-means 32 cluster). Satu-satunya perubahan: seluruh bangunan ASHRAE dipakai melatih, dan test hanya berisi 173 baris AURA. Data AURA tidak pernah dipakai melatih. Akurasi validation 55,0 % (loss 0,98).

*Model testing* (ambang 0, *Classify all* 2026-12-11), dihitung ulang dari `classify/all/result` dan hasilnya sama dengan Studio:

| Kelas | Precision | Recall | F1 |
|---|---|---|---|
| NYAMAN | 0,86 | 1,00 | 0,93 |
| PANAS | 0,79 | 0,82 | 0,81 |
| LEMBAP | 0,82 | 0,70 | 0,75 |
| **Macro** | 0,83 | 0,84 | **0,83** |
| **Akurasi** | | | **82,66 %** (143/173) |

Confusion matrix (baris = vote, kolom = prediksi):

| | NYAMAN | PANAS | LEMBAP |
|---|---|---|---|
| NYAMAN | 51 | 0 | 0 |
| PANAS | 0 | 46 | 10 |
| LEMBAP | 8 | 12 | 46 |

Akurasi per sesi: S01_pagi 100 %, S02 90,1 %, S03 50,0 %. Kesalahan yang tersisa hampir semuanya PANAS↔LEMBAP di 29–32 °C, tempat vote S02 dan S03 bertentangan.

**Kondisi data uji (uji prototipe, bukan di ruang kelas).** Rinciannya ada di [`data/sesi_log.csv`](../data/sesi_log.csv). S01_pagi diambil di dalam ruangan. Di S02, menurut tim, NYAMAN diambil di kamar anggota tim dengan AC menyala dan jendela dibuka, LEMBAP dengan jendela ditutup, dan PANAS di luar ruangan. S03 seluruhnya di luar ruangan. Vote diberikan sesuai yang dirasakan, misalnya S03 di luar ruangan tetap mendapat vote PANAS 19 dan LEMBAP 17. Namun voter tahu kondisi yang sedang dibuat dan bisa melihat angka suhu di laptop. Akibatnya:

- Angka 82,66 % adalah hasil uji prototipe dalam kondisi yang diatur, dan bisa lebih tinggi daripada di ruang kelas sungguhan (jumlah orang, aliran udara, dan aktivitas berbeda). Pengujian di ruang kelas belum dilakukan.
- Kamar tertutup (LEMBAP) dan luar ruangan (PANAS) bisa punya suhu dan RH yang sama, dan perbedaannya (angin, panas dari sekitar) tidak diukur DHT11. Inilah sumber sisa kesalahan PANAS↔LEMBAP.

Perbandingan di 173 baris AURA yang sama:

| Model | Akurasi | Macro-F1 |
|---|---|---|
| Model Edge Impulse v1 (70 % ASHRAE) | 65,9 % | 0,644 |
| **Model Edge Impulse akhir (100 % ASHRAE)** | **82,7 %** | **0,829** |
| Decision Tree M3 (70 % ASHRAE) | 78,6 % | 0,784 |

Cara membaca kenaikan ini dengan jujur:

- Tiruan jaringan yang sama di laptop memberi macro-F1 AURA 0,781 jika dilatih 70 % ASHRAE dan 0,782 jika 100 %. Jadi tambahan data hampir tidak mengubah skor. Sebagian besar selisih v1 → akhir berasal dari variasi antar-pelatihan (bobot awal acak, pembagian validation acak); model v1 kebetulan mendapat hasil yang jelek.
- Keputusan melatih ulang diambil setelah hasil v1 di data AURA terlihat. Untuk membatasi bias itu, pelatihan ulang dilakukan hanya sekali, tanpa mengubah pengaturan, dan kedua hasil dilaporkan. Angka 82,7 % adalah hasil satu kali pelatihan, bukan rata-rata.
- 173 baris berasal dari 3 sesi di satu ruangan, dan S03 hanya 36 baris. Selang kepercayaan 95 % untuk akurasi 82,7 % pada n = 173 kira-kira ±6 poin.
- Akurasi test campuran ASHRAE + AURA (56,8 %, model v1) tidak bisa dibandingkan langsung dengan angka ini, karena test-nya berbeda.

Model akhir di data AURA:

- **Anomali**: skor −0,91 sampai −0,05; tidak ada yang melewati 0,3. `AMBANG_ANOMALI = 0.30` tetap aman.
- **Confidence**: 75 % prediksi ≥ 0,4 dan 42 % ≥ 0,6. Ini mendukung `SMOOTH_MIN_CONF = 0.4` di firmware.

- **Feature importance**: humidity ≈ 0,51, temperature ≈ 0,48. Angka ini dibaca dari panjang batang di Studio, jadi cek lagi di Studio sebelum dikutip. Kedua sensor sama-sama berpengaruh.
- **Anomali**: skor sampel test sekitar −0,2 sampai −0,5. Hanya 0,4 % sampel PANAS yang melewati ambang 0,3, jadi `AMBANG_ANOMALI = 0.30` di firmware aman.
- **On-device performance** (perkiraan Studio untuk ESP-EYE, EON Compiler): inferensi 2 ms, RAM 1,3 KB, flash 11,8 KB.

### Batas akurasi dari data ini

Akurasi dibatasi oleh data, bukan oleh model. Dari 1.586 titik suhu-RH yang punya lebih dari satu vote, **58 % votenya tidak sepakat**: orang di suhu dan RH yang sama bisa merasa nyaman, gerah, atau panas. Pakaian, aktivitas, dan aliran udara memengaruhi rasa nyaman, tetapi tidak diukur DHT11.

| Pembanding di test set | Akurasi | Macro-F1 |
|---|---|---|
| Batas atas teoretis: label terbanyak per titik suhu-RH, dihitung dengan "mengintip" jawaban test | ≈70 % | ≈0,57 |
| **Model Edge Impulse** | **56,8 %** | **0,50** |
| Jaringan sama tanpa *Auto-weight classes* (uji tiruan) | 63 % | 0,43 (F1 LEMBAP 0,04) |
| Selalu menebak NYAMAN | 59 % | – |

**Apakah menambah data publik membantu?** Diuji 2026-12-10 dengan 5-fold GroupKFold per bangunan pada 176 bangunan tropis tanpa AC. Jaringan yang sama dipakai (StandardScaler, auto-weight), dan test selalu berisi bangunan tropis yang tidak dilihat saat latih. Skrip ujinya ada di scratchpad sesi, tidak di repo.

| Data latih | Macro-F1 (rata-rata 5 fold) |
|---|---|
| 25 % bangunan tropis | 0,42 |
| 50 % bangunan tropis | 0,45 |
| 100 % bangunan tropis (dipakai sekarang) | 0,45 |
| + 7.068 vote tropis ber-AC | 0,39 |
| + 49.925 vote non-tropis tanpa AC | 0,34 |
| + seluruh ASHRAE lain (78.851 vote) | 0,31 |

Data sejenis sudah jenuh: skor berhenti naik setelah separuh bangunan. Data dari iklim atau bangunan lain justru menurunkan skor, karena orang yang terbiasa iklim sejuk atau ruangan ber-AC merasakan 28 °C sebagai panas, sedangkan orang tropis di ruangan tanpa AC merasakannya biasa saja (kenyamanan adaptif). Dataset publik lain yang mayoritas non-tropis atau ber-AC diperkirakan berdampak sama.

Akurasi bisa dinaikkan ke ±63 % dengan mematikan *Auto-weight classes*, tetapi LEMBAP lalu hampir tidak pernah ditebak, dan menebak NYAMAN terus pun sudah 59 %. Karena itu ukuran utama tetap **macro-F1**. Peningkatan yang berarti hanya mungkin dengan data AURA sendiri dari kelas yang dipakai, atau dengan sensor tambahan, misalnya kecepatan angin.

### Dampak ke firmware M5

Model ini jarang yakin di atas 0,6, karena vote suhu/RH yang sama sering berbeda kelas. LEMBAP bahkan hampir tidak pernah mencapai 0,6. Karena itu `SMOOTH_MIN_CONF` di firmware diturunkan dari 0,6 menjadi **0,4**. Dengan 3 kelas, menebak acak hanya menghasilkan 0,33, jadi 0,4 masih bermakna. Di uji tiruan, 89 % prediksi lolos ambang 0,4, sedangkan pada ambang 0,6 hanya 41 %. Syarat 3× berturut-turut tetap menjaga relay dari nyala-mati cepat.

## 6. Deployment ke ESP32

1. **Deployment → Arduino library**.
2. Pilih model **float32 (unoptimized)**. Modelnya sangat kecil (2 input), jadi tidak perlu kuantisasi int8. Input suhu dan RH mentah juga lebih aman tanpa kuantisasi.
3. **Build** → unduh `.zip` → Arduino IDE: *Sketch → Include Library → Add .ZIP Library*.
4. Lanjutkan ke langkah M5 di README (`secrets.h`, board ESP32 Dev Module, Upload).

Hasil 2026-12-11 (model akhir):

- Library dibuat lewat API (*deployment* versi 1, float32, EON Compiler), lalu diunduh sebagai `ei-aura-arduino-1.0.1-impulse-#1.zip` (5,2 MB). Isinya sudah dicek: header `AURA_inferencing.h`, input 2 fitur, label LEMBAP/NYAMAN/PANAS, K-means anomali, ID proyek 1189173. Firmware mencocokkan label berdasarkan nama, jadi urutan label di library tidak berpengaruh.
- Library dipasang di `Documents\Arduino\libraries\AURA_inferencing` (sama seperti *Add .ZIP Library*). Anggota tim lain mengunduh `.zip` yang sama dari *Deployment* di Studio.
- Compile `esp32_comfort` dengan library asli **berhasil** (ESP32 Dev Module, core esp32 3.3.13, partisi bawaan *Default 4MB with spiffs*). `secrets.h` yang dipakai hanya berisi placeholder. Flash **1.106.358 dari 1.310.720 byte (84 %)**, RAM global 78.076 byte (23 %). Partisi tidak perlu diganti. Compile pertama memakan waktu lama karena library berisi ±875 file sumber.

### Uji static buffer (2026-12-11 16:04)

Tujuannya membuktikan bahwa library di ESP32 menghasilkan prediksi yang sama dengan Studio.

- Sketch [`firmware/m4_static_buffer`](../firmware/m4_static_buffer/m4_static_buffer.ino) menjalankan `run_classifier` pada ke-173 baris data tim. Baris-baris ini adalah set Test model akhir, urutannya sama dengan sampel `testing_00001`–`testing_00173` di Studio, dan nilainya diambil dari `data/labeled/dataset.csv` dengan presisi yang sama (2 desimal). Sketch tidak memakai WiFi, sensor, atau `secrets.h`, dan relay dipastikan OFF.
- Pembanding: hasil *Classify all* (float32) dari Studio, diambil lewat API.
- Hasil di ESP32 Dev Module (core 3.3.13):

| Ukuran | Hasil |
| :--- | :--- |
| Kelas teratas sama dengan Studio | **173 / 173** |
| Selisih skor kelas terbesar | 0,00001 (pembulatan 5 desimal) |
| Selisih skor anomali terbesar | 0,00001 |
| Waktu `run_classifier` | min 398 µs, rata-rata 410 µs, maks 732 µs |

Log Serial: [`log_uji/m4_static_buffer_2026-12-11/serial_esp32_1604.txt`](log_uji/m4_static_buffer_2026-12-11/serial_esp32_1604.txt). Setelah uji, firmware `esp32_comfort` diunggah kembali.

## Batasan perangkat keras

- Dengan library asli, firmware M5 memakai 84 % flash (sebelumnya ±82 % dengan library tiruan). Jika nanti fitur tambahan membuat flash penuh: *Tools → Partition Scheme → Huge APP (3MB No OTA)*.
- Library Edge Impulse lolos compile dengan core ESP32 3.3.13 (2026-12-11). Jika gagal compile, catat pesan error-nya sebelum mengganti versi core.
- DHT11 punya akurasi ±2 °C dan ±5 %RH. Selisih ini sebanding dengan jarak antarkelas (LEMBAP rata-rata hanya +1,4 °C dari NYAMAN), jadi prediksi di dekat batas kelas wajar berubah-ubah. Smoothing di firmware M5 (3× berturut-turut, confidence ≥ 0,4) ada untuk itu.

## Checklist M4

- [x] Proyek `AURA` private dibuat, API key hanya ada di `.env`
- [x] Data acquisition v1: Training 8.180, Test 4.317 (dicek lewat API 2026-12-10/11)
- [x] Impulse: Raw data (StandardScaler) + Classification + K-means anomaly, input 2 fitur
- [x] Model v1 diuji (ambang 0): akurasi 56,80 %, macro-F1 ≈ 0,50, setara M3; di data AURA saja akurasi 65,9 %, macro-F1 0,644. Disimpan sebagai versi v1.
- [x] Model akhir: Training 12.324 (100 % ASHRAE), Test 173 (AURA), dilatih sekali dengan pengaturan sama; di data AURA akurasi 82,66 %, macro-F1 0,829
- [x] Library Arduino `.zip` diunduh, header-nya `AURA_inferencing.h`, dan firmware M5 lolos compile (flash 84 %)
- [x] Uji static buffer di ESP32: 173/173 kelas sama dengan Studio, selisih skor ≤ 0,00001 (2026-12-11)
