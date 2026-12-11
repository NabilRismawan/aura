# M3 – Dataset tambahan: ASHRAE Global Thermal Comfort Database II

Waktu pengambilan sesi AURA terbatas. Sampai 2026-12-10 baru ada sesi `S01_pagi`, yang menghasilkan 16 ronde dan semuanya `NYAMAN`. Karena itu, data latih ditambah dengan dataset publik yang **labelnya juga berasal dari vote orang sungguhan**, bukan dari ambang angka.

## Sumber, lisensi, dan sitasi

- **Dataset:** ASHRAE Global Thermal Comfort Database II, versi 2.1. Isinya 109.033 vote kenyamanan termal dari studi lapangan di seluruh dunia. Setiap vote dipasangkan dengan pengukuran suhu udara (`ta`, °C) dan kelembapan (`rh`, %).
- **Lisensi:** CC BY 4.0 (tercantum di Zenodo record 4993952). Dataset boleh dipakai, asal sumbernya disitasi.
- **Sitasi wajib di laporan:**
  - Földváry Ličina, V., Cheung, T., Zhang, H., de Dear, R., Parkinson, T., Arens, E., et al. (2018). *Development of the ASHRAE Global Thermal Comfort Database II.* Building and Environment, 142, 502–512.
  - Dataset v2.1: https://zenodo.org/records/4993952

## Cara menyiapkan (sekali per laptop)

File mentah **tidak** ikut di repo, karena `data/external/` masuk `.gitignore`.

1. Unduh dua file dari https://zenodo.org/records/4993952 ke `data/external/ashrae_db2/`. Dryad menolak unduhan otomatis (HTTP 403), jadi pakai Zenodo.

   | File | Ukuran | MD5 |
   |---|---|---|
   | `db_measurements_v2.1.0.csv.gz` | 3.300.776 byte | `75aad9e79374753358e22215c39dab3c` |
   | `db_metadata.csv` | 226.093 byte | `a60e58752f2fcc3d6ac0cfbb9bfe0c8c` |

2. Ubah ke format dataset AURA:

   ```powershell
   .\.venv\Scripts\python.exe tools\ashrae_ke_aura.py
   ```

   Hasilnya `data/labeled/dataset_ashrae.csv`, dengan kolom `dataset.csv` (`session_id, temperature, humidity, n_votes, label`) ditambah `timestamp` dan kolom penelusuran (`sumber, record_id, building_id, country, city, cooling_type, thermal_sensation`).

3. Jalankan notebook M3 seperti biasa. Dataset tambahan dipakai otomatis lewat `DATASET_TAMBAHAN` di sel konfigurasi. Isi `None` jika ingin kembali memakai data AURA saja.

## Filter dan pemetaan label

**Baris yang diambil:**
- Iklim tropis (Köppen A, tidak termasuk subtropis) atau negara Indonesia.
- Ruangan tanpa AC penuh (`naturally ventilated` atau `mixed mode`), seperti kelas berkipas.
- Punya suhu, RH, dan vote.

**Label diambil dari vote asli** `thermal_sensation` (skala ASHRAE −3 … +3), dibulatkan ke bilangan bulat terdekat:

| Vote ASHRAE | Arti | Label AURA |
|---|---|---|
| −1, 0 | agak sejuk / netral | `NYAMAN` |
| +1 | agak hangat | `LEMBAP` (padanan terdekat untuk "gerah") |
| +2, +3 | hangat / panas | `PANAS` |
| −3, −2 | dingin / sejuk | dibuang (AURA tidak punya kelas dingin) |

**Bentuk data:**
- Satu baris = satu vote dari satu orang (`n_votes = 1`).
- `session_id = ASHRAE_b<building_id>`, sehingga split per sesi di M3 menjadi split per bangunan. Bangunan yang sama tidak pernah muncul di train dan test sekaligus.
- Banyak studi mencatat satu nilai suhu/RH per ruangan, sehingga vote orang yang berbeda bisa punya angka yang sama persis. Karena itu, cek duplikat di M3 ikut memakai `record_id`.
- Sebagian studi tidak mencatat waktu (misalnya Maceió). Waktu hanya metadata, jadi baris tersebut tetap dipakai.

## Isi hasil konversi

Hasil per 2026-12-10, dari `tools/ashrae_ke_aura.py`:

- **12.331 vote** dari **176 bangunan**.
- Asal negara:

  | Negara | Vote |
  |---|---|
  | India | 4.720 |
  | Brasil | 2.048 |
  | AS (Hawaii) | 1.938 |
  | Meksiko | 1.038 |
  | Malaysia | 789 |
  | Singapura | 570 |
  | Indonesia | 426 |
  | Nigeria | 412 |
  | Thailand | 390 |

- Label dan median suhu/RH per label:

  | Label | Jumlah | Median suhu | Median RH |
  |---|---|---|---|
  | NYAMAN | 7.250 | 27,4 °C | 61,6 % |
  | LEMBAP | 2.559 | 29,0 °C | 62,5 % |
  | PANAS | 2.522 | 30,0 °C | 62,0 % |

## Rentang LEMBAP 27,7–29,1 °C menurut data

Tim memperkirakan LEMBAP terjadi di sekitar 27,7–29,1 °C. Data ASHRAE mendukung perkiraan ini sebagai **zona peralihan**:

- Di data Indonesia (kantor Jakarta dan Bandung), vote "agak hangat" berpusat di 27,7 °C, dengan kuartil atas 29,0 °C.
- Di ruangan tropis tanpa AC dengan RH 60–70 % (mirip kelas kita):

  | Suhu | Merasa ≥ agak hangat | Ingin lebih sejuk |
  |---|---|---|
  | 24–26 °C | 18 % | 29 % |
  | 26–27,7 °C | 30 % | 40 % |
  | 27,7–29,1 °C | 45 % | 56 % |
  | 29,1–31 °C | 56 % | 68 % |
  | 31–34 °C | 69 % | 70 % |

- Sesi `S01_pagi` (25,9–27,1 °C, RH 60–70 %) mendapat 64 vote, semuanya `NYAMAN`. Ini sejalan dengan tabel di atas.
- RH tinggi **tidak** membuat responden ASHRAE merasa lebih gerah pada suhu yang sama. Di 27,7–29,1 °C, yang merasa hangat 45 % saat RH 60–70 %, tapi 27 % saat RH 70–80 %. Karena itu, rentang ini dipakai sebagai alasan dan pembanding di laporan, bukan sebagai label. Label tetap dari vote.

## Batasan yang wajib ditulis di laporan

1. **ASHRAE tidak punya vote kelembapan.** `LEMBAP` pada data ASHRAE berarti "agak hangat/gerah", bukan vote "lembap" seperti di aplikasi vote AURA.
2. **Alat ukurnya berbeda.** Studi ASHRAE memakai alat ukur riset, sedangkan AURA memakai DHT11 (±2 °C, ±5 %RH). Karena itu, sesi AURA selalu masuk test (`AURA_SELALU_TEST = True`), supaya terlihat bagaimana model bekerja di sensor kita sendiri.
3. **Sebagian besar data bukan dari Indonesia, dan bukan hanya ruang kelas.** Ada juga kantor dan hunian.
4. **Vote individu tidak konsisten antarorang.** Pada suhu yang sama, orang bisa memilih netral, agak hangat, atau panas. Uji cepat Random Forest dengan split per bangunan memberi macro-F1 sekitar 0,44. Angka ini wajar untuk vote individu dan harus dilaporkan apa adanya.
5. Notebook M3 menulis otomatis paragraf **Sumber data** di `docs/m3_ringkasan_metrik.md`. Tempel paragraf itu ke laporan.
6. **Cek aturan lomba.** Jika aturan minimal 150 baris harus berasal dari alat sendiri, dataset publik hanya bisa menjadi tambahan. Checklist M3 menampilkan jumlah baris AURA secara terpisah.
