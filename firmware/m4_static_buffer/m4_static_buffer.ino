/*
  AURA M4 - Uji static buffer model kenyamanan di ESP32

  Tujuan: membuktikan prediksi library Edge Impulse di ESP32 sama dengan prediksi di Studio.
  Sketch ini menjalankan run_classifier pada ke-173 baris data tim (set test model akhir M4,
  file data_uji.h, urutan sama dengan sampel testing_00001..00173 di Studio), lalu mencetak
  skor tiap kelas dan skor anomali. Hasilnya dibandingkan dengan "Classify all" di Studio.

  Board: ESP32 Dev Module (esp32:esp32:esp32). Tidak memakai WiFi, sensor, atau secrets.h.
  Setelah uji, unggah lagi firmware esp32_comfort.

  Format keluaran Serial (115200):
    # ...                         -> info
    R,<no>,<skor kelas 0>,<skor kelas 1>,<skor kelas 2>,<anomali>,<us>
    SELESAI,<jumlah>
  Urutan kelas dicetak di baris "# kelas:".
*/

#include <AURA_inferencing.h>
#include "driver/gpio.h"
#include "data_uji.h"

#if EI_CLASSIFIER_SENSOR == EI_CLASSIFIER_SENSOR_CAMERA
#error "Library ini model kamera. Pasang library model kenyamanan M4 (AURA_inferencing)."
#endif

const int PIN_RELAY = 26;  // relay kipas active-LOW: dipastikan OFF selama uji

void setup() {
  // Urutan aman untuk core 3.x: level dulu, baru pinMode (lihat docs/m1_wiring.md)
  gpio_set_level((gpio_num_t)PIN_RELAY, 1);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, HIGH);

  Serial.begin(115200);
  delay(1500);
  Serial.println();
  Serial.println("# AURA M4 uji static buffer");
  Serial.printf("# input model %d nilai, %d kelas, %u baris uji\n", (int)EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE,
                (int)EI_CLASSIFIER_LABEL_COUNT, (unsigned)N_UJI);
  if (EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE != 2) {
    Serial.println("# ERROR input model bukan 2 nilai [temperature, humidity]. Uji dihentikan.");
    return;
  }
  Serial.print("# kelas:");
  for (size_t k = 0; k < EI_CLASSIFIER_LABEL_COUNT; k++) Serial.printf(" %s", ei_classifier_inferencing_categories[k]);
  Serial.println();

  for (size_t i = 0; i < N_UJI; i++) {
    float fitur[2] = {DATA_UJI[i][0], DATA_UJI[i][1]};  // urutan sama dengan training
    signal_t sinyal;
    numpy::signal_from_buffer(fitur, 2, &sinyal);
    ei_impulse_result_t hasil = {};
    uint32_t t0 = micros();
    EI_IMPULSE_ERROR err = run_classifier(&sinyal, &hasil, false);
    uint32_t us = micros() - t0;
    if (err != EI_IMPULSE_OK) {
      Serial.printf("# ERROR baris %u: run_classifier %d\n", (unsigned)(i + 1), (int)err);
      continue;
    }
    Serial.printf("R,%u", (unsigned)(i + 1));
    for (size_t k = 0; k < EI_CLASSIFIER_LABEL_COUNT; k++) Serial.printf(",%.5f", hasil.classification[k].value);
    Serial.printf(",%.5f,%lu\n", hasil.anomaly, (unsigned long)us);
  }
  Serial.printf("SELESAI,%u\n", (unsigned)N_UJI);
}

void loop() {
  delay(1000);
}
