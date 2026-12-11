# Ringkasan metrik M3

Dataset: `dataset.csv` | baris bersih: 12497 | sesi: 179 | train: 8180 baris / 123 sesi | test: 4317 baris / 56 sesi

Sesi test: ASHRAE_b138, ASHRAE_b157, ASHRAE_b162, ASHRAE_b167, ASHRAE_b296, ASHRAE_b298, ASHRAE_b299, ASHRAE_b304, ASHRAE_b306, ASHRAE_b311, ASHRAE_b313, ASHRAE_b314, ASHRAE_b322, ASHRAE_b327, ASHRAE_b328, ASHRAE_b331, ASHRAE_b337, ASHRAE_b341, ASHRAE_b342, ASHRAE_b346 ... (+36 sesi)

## Sumber data

Data gabungan: 173 baris dari sensor dan vote AURA (3 sesi) dan 12324 baris dari ASHRAE Global Thermal Comfort Database II v2.1 (176 bangunan beriklim tropis tanpa AC penuh; Földváry Ličina et al., 2018, Building and Environment 142; Zenodo record 4993952, lisensi CC BY 4.0). Label baris ASHRAE berasal dari vote sensasi termal asli responden: -1/0 -> NYAMAN, +1 (agak hangat) -> LEMBAP, +2/+3 -> PANAS; vote dingin dibuang. ASHRAE tidak punya vote kelembapan, sehingga LEMBAP pada data ASHRAE berarti 'agak hangat/gerah'.

Khusus sesi AURA di test (173 baris, vote: LEMBAP, NYAMAN, PANAS): akurasi 0.786, sebaran prediksi {'LEMBAP': 85, 'NYAMAN': 53, 'PANAS': 35}.

## Metrik di test set (macro)

| model | CV macro-F1 (train) | accuracy | precision (macro) | recall (macro) | F1 (macro) |
|---|---|---|---|---|---|
| Decision Tree | 0.432 | 0.575 | 0.503 | 0.515 | 0.506 |
| Random Forest | 0.422 | 0.560 | 0.499 | 0.509 | 0.500 |
| KNN | 0.380 | 0.571 | 0.480 | 0.456 | 0.463 |
| Aturan if-else | – | 0.499 | 0.418 | 0.453 | 0.428 |

Model terpilih lewat CV: **Decision Tree** (max_depth=4, min_samples_leaf=1)

Aturan if-else terbaik dari train: `jika suhu >= 30.20 °C -> PANAS; selain itu jika RH >= 70.00 % -> LEMBAP; selain itu -> NYAMAN`

## Augmentasi data

Tidak memakai augmentasi. Semua data train dan test adalah data asli.

## Kesimpulan

Decision Tree (dipilih lewat cross-validation, bukan dari test) mencapai macro-F1 0.506 di test, lebih tinggi +0.078 dari aturan if-else terbaik (0.428). Model bisa membentuk batas kelas miring/melengkung di ruang suhu-kelembapan, sedangkan if-else hanya bisa memotong lurus di satu ambang per sensor.

## Insight EDA

1. Kelas terbanyak NYAMAN (58% data), tersedikit PANAS (21%). Sebaran kelas cukup seimbang.
2. Suhu rata-rata PANAS 30.4 °C, NYAMAN 27.5 °C (selisih +2.9 °C).
3. Dibanding NYAMAN, rata-rata LEMBAP berbeda +0.3 poin %RH dan +1.4 °C.
4. Rentang suhu NYAMAN (19.0–37.0 °C) dan PANAS (20.8–39.4 °C) tumpang tindih 16.2 °C; 100% baris NYAMAN ada di zona itu. Satu ambang suhu saja tidak cukup memisahkan kedua kelas.
5. Setiap kelas muncul di minimal 2 sesi (NYAMAN: 170 sesi, PANAS: 64 sesi, LEMBAP: 114 sesi), syarat split per sesi terpenuhi.
