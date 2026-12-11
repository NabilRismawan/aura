/*
  AURA M5 - Firmware inferensi ESP32 (edge AI + aktuator + MQTT)

  Alur tiap 2 detik:
    DHT11 -> buffer fitur [temperature, humidity] -> run_classifier (Edge Impulse, di device)
    -> smoothing -> LED kelas + keputusan kipas -> telemetry JSON (Serial + MQTT)

  Keputusan kipas = hasil model kenyamanan (PANAS) DAN okupansi (ADA_ORANG).
  Tidak ada ambang suhu/kelembapan di firmware ini.

  Okupansi: prioritas ESP32-CAM (model M7) -> PIR HC-SR501 (sensor gerak, cadangan) -> default ADA_ORANG.
  Layar OLED 0.96" (SSD1306, I2C) menampilkan status lokal dan tetap jalan walau WiFi putus.

  Offline-first: inferensi, LED, dan relay jalan walau WiFi/MQTT putus. Klien MQTT
  (esp-mqtt bawaan ESP-IDF) berjalan di task sendiri dan reconnect otomatis tanpa
  memblokir loop. Pesan saat offline disimpan (maks ANTREAN_MAKS) lalu dikirim ulang.

  Sebelum compile:
    1. Salin secrets.h.example menjadi secrets.h, isi WiFi & MQTT (secrets.h tidak di-commit).
    2. Pasang library Edge Impulse (.zip hasil M4) lewat Sketch > Include Library > Add .ZIP Library.
    3. Sesuaikan baris #include <AURA_inferencing.h> dengan nama header library tersebut.
  Board: ESP32 Dev Module, core esp32 3.3.x.
  Library: DHT sensor library (Adafruit), Adafruit SSD1306 (ikut memasang Adafruit GFX + BusIO).
*/

#define PAKAI_OLED 1  // 0 jika OLED tidak dipasang / library SSD1306 belum ada

#include <Arduino.h>
#include <DHT.h>
#include <driver/gpio.h>  // gpio_set_level: tulis level relay sebelum pinMode
#include <WiFi.h>
#include <time.h>
#include "mqtt_client.h"  // klien MQTT bawaan ESP-IDF (non-blocking, task sendiri)
#if PAKAI_OLED
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#endif

#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "secrets.h belum ada: salin secrets.h.example menjadi secrets.h lalu isi WiFi dan MQTT."
#endif

// ==================== MODEL EDGE IMPULSE (hasil M4) ====================
// GANTI sesuai nama library dari Edge Impulse. Proyek bernama "AURA" -> AURA_inferencing.h
#include <AURA_inferencing.h>

static_assert(EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE == 2,
              "Model harus berinput tepat 2 fitur: temperature, humidity (sama dengan train.csv M3)");

// ==================== PIN (dikunci di M1) ====================
const uint8_t PIN_DHT        = 4;
const uint8_t PIN_LED_HIJAU  = 18;  // NYAMAN
const uint8_t PIN_LED_KUNING = 19;  // LEMBAP
const uint8_t PIN_LED_MERAH  = 21;  // PANAS
const uint8_t PIN_RELAY      = 26;  // relay CH1 -> kipas
const int PIN_UART_CAM_RX    = 16;  // dari TX ESP32-CAM (M7)
const int PIN_UART_CAM_TX    = 17;  // ke RX ESP32-CAM (cadangan)
const uint8_t PIN_PIR        = 27;  // OUT HC-SR501 (sinyal 3,3 V, aman untuk ESP32)
const int PIN_I2C_SDA        = 32;  // OLED SDA (GPIO21 sudah dipakai LED merah)
const int PIN_I2C_SCL        = 33;  // OLED SCL

const bool RELAY_ACTIVE_LOW    = true;  // terkonfirmasi saat uji M1
const uint8_t LEVEL_RELAY_ON   = RELAY_ACTIVE_LOW ? LOW : HIGH;
const uint8_t LEVEL_RELAY_OFF  = RELAY_ACTIVE_LOW ? HIGH : LOW;

// ==================== PARAMETER ====================
const uint32_t INTERVAL_BACA_MS   = 2000;   // DHT11 tidak boleh dibaca < 1 detik
const uint8_t  SMOOTH_N           = 3;      // kelas baru berlaku jika muncul 3x berturut-turut
const float    SMOOTH_MIN_CONF    = 0.40f;  // ... dengan confidence minimal 0.4 (model M4 jarang > 0.6, lihat docs/m4_edge_impulse.md)
const float    AMBANG_ANOMALI     = 0.30f;  // sesuaikan dengan skor anomali di Edge Impulse (M4)
const uint8_t  GAGAL_SENSOR_MAKS  = 3;      // 3 gagal baca beruntun (6 detik) -> TIDAK_DIKENAL
const uint32_t OKUPANSI_TIMEOUT_MS = 15000; // data ESP32-CAM basi -> pakai PIR, atau ADA_ORANG jika tanpa PIR
const bool     PAKAI_PIR          = true;   // true hanya jika PIR (OUT->GPIO27) lolos uji hw_test_pir_oled.
                                            // 2026-12-10: modul lama OUT selalu HIGH (gagal). 2026-12-11: modul pengganti lolos
                                            // (tanpa picu saat pemanasan, LOW 80 detik saat diam, 19 picu saat ada gerakan).
const uint32_t PIR_PEMANASAN_MS   = 60000;  // HC-SR501 butuh ±1 menit setelah dinyalakan; selama itu dianggap ADA_ORANG
const uint32_t PIR_TAHAN_MS       = 60000;  // ADA_ORANG bertahan 60 detik sejak gerakan terakhir (orang duduk diam
                                            // jarang terdeteksi). Semula 180000 (3 menit); dipersingkat 2026-12-11 atas
                                            // permintaan tim agar ruangan kosong lebih cepat terdeteksi. Naikkan lagi jika
                                            // status sering jadi KOSONG padahal orang masih duduk. Untuk video demo bisa 20000.
const bool     KIPAS_SAAT_TIDAK_DIKENAL = false;  // false = kipas mati saat status TIDAK_DIKENAL
const size_t   ANTREAN_MAKS       = 50;     // pesan terakhir yang disimpan saat offline
const uint32_t INTERVAL_STATISTIK = 30;     // cetak ringkasan inference_ms tiap 30 siklus

// ==================== TIPE & STATE ====================
enum Kelas : uint8_t { NYAMAN = 0, PANAS = 1, LEMBAP = 2, TIDAK_DIKENAL = 3 };
const char *NAMA_KELAS[] = {"NYAMAN", "PANAS", "LEMBAP", "TIDAK_DIKENAL"};

DHT dht(PIN_DHT, DHT11);
HardwareSerial &SerialCam = Serial2;

// Hasil siklus terakhir (dipakai LED, relay, dan telemetry)
struct Siklus {
  float suhu = NAN, rh = NAN;
  bool sensorOk = false;
  Kelas mentah = TIDAK_DIKENAL;   // argmax model sebelum smoothing
  float confMentah = 0;
  float prob[3] = {0, 0, 0};      // urutan NYAMAN, PANAS, LEMBAP
  float anomali = NAN;
  Kelas label = TIDAK_DIKENAL;    // label akhir setelah smoothing / anomali
  float conf = 0;
  bool okupansiAda = true;
  const char *sumberOkupansi = "default";
  bool kipas = false;
  float inferenceMs = NAN;
} s;

Kelas kelasStabil = TIDAK_DIKENAL, kandidat = TIDAK_DIKENAL;
uint8_t hitungKandidat = 0, gagalBeruntun = 0;
uint8_t hitungTidakDukung = 0;  // prediksi beruntun yang argmax-nya bukan kelasStabil
uint32_t seq = 0, waktuBacaTerakhir = 0;
bool kipasMenyala = false;

// Statistik waktu inferensi
float infMin = 1e9, infMaks = 0, infTotal = 0;
uint32_t infJumlah = 0;

// Okupansi dari ESP32-CAM: baris "OCC,ADA_ORANG,0.93" atau "OCC,KOSONG,0.88"
bool camPernahKirim = false, camAdaOrang = true;
float camConf = 0;
uint32_t camTerakhirMs = 0;
char bufCam[64];
size_t panjangBufCam = 0;

// PIR: waktu gerakan terakhir (0 = belum ada gerakan sejak pemanasan selesai)
bool pirGerak = false;
uint32_t pirGerakTerakhir = 0;

#if PAKAI_OLED
Adafruit_SSD1306 oled(128, 64, &Wire, -1);
#endif
bool oledAda = false;

// MQTT
esp_mqtt_client_handle_t mqtt = nullptr;
volatile bool mqttTersambung = false;
char topikTelemetry[96], topikStatus[96];

// Antrean pesan (ring buffer) untuk kirim ulang setelah tersambung
const size_t PANJANG_PESAN = 512;  // JSON terpanjang ±440 karakter; 50 x 512 B = 25 KB RAM
char antrean[ANTREAN_MAKS][PANJANG_PESAN];
size_t kepala = 0, jumlahAntrean = 0;
uint32_t pesanDibuang = 0;
uint32_t waktuCekWifi = 0;

// ==================== AKTUATOR ====================
void aturKipas(bool nyala) {
  kipasMenyala = nyala;
  digitalWrite(PIN_RELAY, nyala ? LEVEL_RELAY_ON : LEVEL_RELAY_OFF);
}

// LED kelas; TIDAK_DIKENAL = ketiga LED berkedip 2 Hz (non-blocking)
void perbaruiLed() {
  bool kedip = (millis() / 250) % 2;
  bool hijau = false, kuning = false, merah = false;
  switch (s.label) {
    case NYAMAN: hijau = true; break;
    case PANAS:  merah = true; break;
    case LEMBAP: kuning = true; break;
    default:     hijau = kuning = merah = kedip; break;
  }
  digitalWrite(PIN_LED_HIJAU, hijau);
  digitalWrite(PIN_LED_KUNING, kuning);
  digitalWrite(PIN_LED_MERAH, merah);
}

// ==================== OKUPANSI (UART ESP32-CAM) ====================
void prosesBarisCam(char *baris) {
  // Format dari M7: OCC,<label>,<confidence>
  char *tag = strtok(baris, ",");
  char *label = strtok(nullptr, ",");
  char *conf = strtok(nullptr, ",");
  if (!tag || !label || strcmp(tag, "OCC") != 0) return;  // abaikan baris lain/noise
  if (strcmp(label, "ADA_ORANG") == 0) camAdaOrang = true;
  else if (strcmp(label, "KOSONG") == 0) camAdaOrang = false;
  else return;
  camConf = conf ? atof(conf) : 0;
  camPernahKirim = true;
  camTerakhirMs = millis();
}

void bacaUartCam() {
  while (SerialCam.available()) {
    char c = SerialCam.read();
    if (c == '\n') {
      bufCam[panjangBufCam] = '\0';
      prosesBarisCam(bufCam);
      panjangBufCam = 0;
    } else if (c != '\r' && panjangBufCam < sizeof(bufCam) - 1) {
      bufCam[panjangBufCam++] = c;
    }
  }
}

// ==================== OKUPANSI (PIR HC-SR501) ====================
void bacaPir() {
  if (!PAKAI_PIR) return;
  pirGerak = digitalRead(PIN_PIR) == HIGH;
  if (pirGerak && millis() >= PIR_PEMANASAN_MS) pirGerakTerakhir = millis();  // abaikan picu palsu saat pemanasan
}

// Prioritas: ESP32-CAM (model) -> PIR (cadangan) -> default ADA_ORANG
void tentukanOkupansi() {
  bool camSegar = camPernahKirim && millis() - camTerakhirMs <= OKUPANSI_TIMEOUT_MS;
  if (camSegar) {
    s.okupansiAda = camAdaOrang;
    s.sumberOkupansi = "camera";
  } else if (PAKAI_PIR) {
    if (millis() < PIR_PEMANASAN_MS) {
      s.okupansiAda = true;                    // PIR belum stabil: anggap ada orang
      s.sumberOkupansi = "pir_warmup";
    } else {
      // Setelah pemanasan, hitung seolah baru ada gerakan, supaya tidak langsung KOSONG
      uint32_t acuan = pirGerakTerakhir ? pirGerakTerakhir : PIR_PEMANASAN_MS;
      s.okupansiAda = millis() - acuan < PIR_TAHAN_MS;
      s.sumberOkupansi = "pir";
    }
  } else if (camPernahKirim) {
    s.okupansiAda = true;                      // kamera berhenti kirim, tanpa PIR: fail-safe kenyamanan
    s.sumberOkupansi = "timeout";
  } else {
    s.okupansiAda = true;                      // tanpa kamera dan PIR: default ADA_ORANG
    s.sumberOkupansi = "default";
  }
}

// ==================== INFERENSI ====================
Kelas kelasDariLabel(const char *label) {
  if (strcmp(label, "NYAMAN") == 0) return NYAMAN;
  if (strcmp(label, "PANAS") == 0) return PANAS;
  if (strcmp(label, "LEMBAP") == 0) return LEMBAP;
  return TIDAK_DIKENAL;
}

bool jalankanModel(float suhu, float rh) {
  // URUTAN dan SKALA fitur wajib sama dengan train.csv M3: [temperature (°C), humidity (%RH)], nilai mentah
  float fitur[EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE] = {suhu, rh};
  signal_t sinyal;
  if (numpy::signal_from_buffer(fitur, EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE, &sinyal) != 0) return false;

  ei_impulse_result_t hasil = {0};
  uint32_t t0 = micros();
  EI_IMPULSE_ERROR err = run_classifier(&sinyal, &hasil, false);
  s.inferenceMs = (micros() - t0) / 1000.0f;
  if (err != EI_IMPULSE_OK) {
    Serial.printf("[MODEL] run_classifier gagal: %d\n", (int)err);
    return false;
  }

  s.prob[0] = s.prob[1] = s.prob[2] = 0;
  s.confMentah = -1;
  for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) {
    Kelas k = kelasDariLabel(hasil.classification[i].label);
    if (k == TIDAK_DIKENAL) continue;
    s.prob[k] = hasil.classification[i].value;
    if (hasil.classification[i].value > s.confMentah) {
      s.confMentah = hasil.classification[i].value;
      s.mentah = k;
    }
  }
#if EI_CLASSIFIER_HAS_ANOMALY
  s.anomali = hasil.anomaly;
#else
  s.anomali = NAN;
#endif

  infMin = min(infMin, s.inferenceMs);
  infMaks = max(infMaks, s.inferenceMs);
  infTotal += s.inferenceMs;
  infJumlah++;
  return true;
}

// Kelas stabil hanya berganti jika kelas baru muncul SMOOTH_N kali berturut-turut
// dengan confidence >= SMOOTH_MIN_CONF. Mencegah relay kipas nyala-mati cepat di batas kelas.
// Kelas stabil juga gugur menjadi TIDAK_DIKENAL jika SMOOTH_N prediksi berturut-turut
// tidak mendukungnya (argmax model berbeda) dan tidak ada kelas lain yang cukup yakin untuk
// menggantikannya. Tanpa aturan ini kelas lama tertahan selamanya saat model ragu: pada uji
// M5 2026-12-11 label PANAS bertahan sampai 26,5 °C dengan peluang PANAS hanya 0,27 dan
// kipas tetap menyala.
void perbaruiSmoothing(Kelas mentah, float conf) {
  if (conf < SMOOTH_MIN_CONF) {  // prediksi ragu tidak dihitung sebagai kandidat dan memutus rangkaian
    kandidat = TIDAK_DIKENAL;
    hitungKandidat = 0;
  } else if (mentah == kandidat) {
    if (hitungKandidat < 255) hitungKandidat++;
  } else {
    kandidat = mentah;
    hitungKandidat = 1;
  }
  if (hitungKandidat >= SMOOTH_N) kelasStabil = kandidat;

  if (mentah == kelasStabil) hitungTidakDukung = 0;
  else if (hitungTidakDukung < 255) hitungTidakDukung++;
  if (hitungTidakDukung >= SMOOTH_N) kelasStabil = TIDAK_DIKENAL;
}

// ==================== MQTT ====================
static void mqttEvent(void *, esp_event_base_t, int32_t id, void *) {
  if (id == MQTT_EVENT_CONNECTED) {
    mqttTersambung = true;
    esp_mqtt_client_enqueue(mqtt, topikStatus, "online", 0, 1, 1, true);  // retained
  } else if (id == MQTT_EVENT_DISCONNECTED) {
    mqttTersambung = false;
  }
}

void mulaiMqtt() {
  esp_mqtt_client_config_t cfg = {};
  cfg.broker.address.hostname = MQTT_BROKER;
  cfg.broker.address.port = MQTT_PORT;
  cfg.broker.address.transport = MQTT_TRANSPORT_OVER_TCP;
  if (strlen(MQTT_USERNAME) > 0) cfg.credentials.username = MQTT_USERNAME;
  if (strlen(MQTT_PASSWORD) > 0) cfg.credentials.authentication.password = MQTT_PASSWORD;
  cfg.session.last_will.topic = topikStatus;  // broker mengirim "offline" jika ESP32 hilang
  cfg.session.last_will.msg = "offline";
  cfg.session.last_will.qos = 1;
  cfg.session.last_will.retain = 1;
  cfg.session.keepalive = 15;
  cfg.network.reconnect_timeout_ms = 5000;
  cfg.network.timeout_ms = 5000;
  cfg.outbox.limit = 16 * 1024;
  mqtt = esp_mqtt_client_init(&cfg);
  esp_mqtt_client_register_event(mqtt, MQTT_EVENT_ANY, mqttEvent, nullptr);
  esp_mqtt_client_start(mqtt);
  Serial.printf("[MQTT] Mulai ke %s:%d, topic %s\n", MQTT_BROKER, MQTT_PORT, topikTelemetry);
}

void masukkanAntrean(const char *pesan) {
  if (jumlahAntrean == ANTREAN_MAKS) {  // penuh: buang pesan tertua
    kepala = (kepala + 1) % ANTREAN_MAKS;
    jumlahAntrean--;
    pesanDibuang++;
  }
  size_t idx = (kepala + jumlahAntrean) % ANTREAN_MAKS;
  strncpy(antrean[idx], pesan, PANJANG_PESAN - 1);
  antrean[idx][PANJANG_PESAN - 1] = '\0';
  jumlahAntrean++;
}

// Kirim antrean secara bertahap supaya loop tidak tertahan. Pesan hanya dipindah ke outbox
// esp-mqtt selama outbox masih kecil (±4 pesan). esp-mqtt mengirim isi outbox sekitar 1 pesan
// per detik dan MENGHAPUS diam-diam pesan yang menunggu lebih dari 30 detik
// (OUTBOX_EXPIRED_TIMEOUT_MS bawaan). Uji offline 2026-12-11: 46 pesan dipindah sekaligus dan
// 11 hilang. Antrean milik firmware tidak punya batas waktu, jadi pesan lebih aman menunggu di sini.
const int OUTBOX_MAKS_BYTE = 4 * PANJANG_PESAN;
void kirimAntrean() {
  if (!mqtt || !mqttTersambung) return;
  while (jumlahAntrean > 0 &&
         esp_mqtt_client_get_outbox_size(mqtt) + (int)strlen(antrean[kepala]) <= OUTBOX_MAKS_BYTE) {
    int id = esp_mqtt_client_enqueue(mqtt, topikTelemetry, antrean[kepala], 0, 0, 0, true);
    if (id < 0) return;  // outbox penuh, coba lagi di loop berikutnya
    kepala = (kepala + 1) % ANTREAN_MAKS;
    jumlahAntrean--;
  }
}

// ==================== TELEMETRY ====================
void tulisAngka(char *buf, size_t n, float v, int desimal) {
  if (isnan(v)) snprintf(buf, n, "null");
  else snprintf(buf, n, "%.*f", desimal, v);
}

void kirimTelemetry() {
  char tSuhu[12], tRh[12], tAnom[12], tInf[12], tPirDiam[12];
  tulisAngka(tSuhu, sizeof(tSuhu), s.sensorOk ? s.suhu : NAN, 1);
  tulisAngka(tRh, sizeof(tRh), s.sensorOk ? s.rh : NAN, 1);
  tulisAngka(tAnom, sizeof(tAnom), s.anomali, 3);
  tulisAngka(tInf, sizeof(tInf), s.inferenceMs, 3);
  // Detik sejak gerakan terakhir terdeteksi PIR (null jika PIR tidak dipakai / belum ada gerakan)
  tulisAngka(tPirDiam, sizeof(tPirDiam),
             (PAKAI_PIR && pirGerakTerakhir) ? (millis() - pirGerakTerakhir) / 1000.0f : NAN, 0);
  time_t sekarang = time(nullptr);
  unsigned long ts = sekarang > 1700000000 ? (unsigned long)sekarang : 0;  // 0 = jam belum sinkron NTP

  char pesan[PANJANG_PESAN];
  snprintf(pesan, sizeof(pesan),
           "{\"seq\":%lu,\"ts\":%lu,\"uptime_ms\":%lu,\"temperature\":%s,\"humidity\":%s,\"sensor_ok\":%s,"
           "\"label\":\"%s\",\"raw_label\":\"%s\",\"confidence\":%.3f,"
           "\"probs\":{\"NYAMAN\":%.3f,\"PANAS\":%.3f,\"LEMBAP\":%.3f},"
           "\"anomaly_score\":%s,\"occupancy\":\"%s\",\"occupancy_source\":\"%s\","
           "\"fan_on\":%s,\"inference_ms\":%s,\"pir_motion\":%s,\"pir_idle_s\":%s}",
           (unsigned long)seq, ts, (unsigned long)millis(), tSuhu, tRh, s.sensorOk ? "true" : "false",
           NAMA_KELAS[s.label], NAMA_KELAS[s.mentah], s.conf,
           s.prob[NYAMAN], s.prob[PANAS], s.prob[LEMBAP],
           tAnom, s.okupansiAda ? "ADA_ORANG" : "KOSONG", s.sumberOkupansi,
           s.kipas ? "true" : "false", tInf, pirGerak ? "true" : "false", tPirDiam);
  masukkanAntrean(pesan);  // selalu lewat antrean agar urutan pesan terjaga
  kirimAntrean();
}

// ==================== LAYAR OLED ====================
#if PAKAI_OLED
const char *sumberPendek(const char *sumber) {
  if (strcmp(sumber, "camera") == 0) return "CAM";
  if (strcmp(sumber, "pir") == 0) return "PIR";
  if (strcmp(sumber, "pir_warmup") == 0) return "PIR~";
  if (strcmp(sumber, "timeout") == 0) return "T/O";
  return "-";
}

void mulaiOled() {
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setClock(400000);
  const uint8_t alamat[] = {0x3C, 0x3D};  // alamat umum OLED 0.96"
  for (uint8_t a : alamat) {
    Wire.beginTransmission(a);
    // periphBegin=false: Wire sudah dimulai dengan pin 32/33, jangan diulang dengan pin default
    if (Wire.endTransmission() == 0 && oled.begin(SSD1306_SWITCHCAPVCC, a, true, false)) {
      oledAda = true;
      Serial.printf("[OLED] terdeteksi di 0x%02X\n", a);
      break;
    }
  }
  if (!oledAda) {
    Serial.println("[OLED] tidak terdeteksi di 0x3C/0x3D. Cek kabel SDA=32 SCL=33; firmware lanjut tanpa layar.");
    return;
  }
  oled.cp437(true);  // agar karakter 248 tampil sebagai simbol derajat
  oled.clearDisplay();
  oled.setTextColor(SSD1306_WHITE);
  oled.setTextSize(2);
  oled.setCursor(0, 0);
  oled.print("AURA");
  oled.setTextSize(1);
  oled.setCursor(0, 24);
  oled.print("Memulai...");
  oled.setCursor(0, 40);
  oled.print(PAKAI_PIR ? "PIR pemanasan 60 dtk" : "Tanpa PIR");
  oled.display();
}

// Dipanggil tiap siklus (2 detik); total ±25 ms di I2C 400 kHz
void perbaruiLayar() {
  if (!oledAda) return;
  oled.clearDisplay();
  oled.setTextSize(2);
  oled.setCursor(0, 0);
  oled.print(s.label == TIDAK_DIKENAL ? "TDK KENAL" : NAMA_KELAS[s.label]);
  oled.setTextSize(1);
  if (s.label != TIDAK_DIKENAL) {
    oled.setCursor(98, 4);
    oled.printf("%3d%%", (int)lroundf(s.conf * 100));
  }
  oled.setCursor(0, 20);
  if (s.sensorOk) {
    oled.printf("%.1f", s.suhu);
    oled.write(248);  // simbol derajat
    oled.printf("C   %.0f%%RH", s.rh);
  } else {
    oled.print("SENSOR GAGAL");
  }
  oled.setCursor(0, 32);
  oled.printf("Orang: %s (%s)", s.okupansiAda ? "ADA" : "KOSONG", sumberPendek(s.sumberOkupansi));
  oled.setCursor(0, 44);
  oled.printf("Kipas: %s", s.kipas ? "ON" : "OFF");
  oled.setCursor(0, 56);
  oled.printf("WiFi:%s MQTT:%s Q%u", WiFi.status() == WL_CONNECTED ? "ok" : "--",
              mqttTersambung ? "ok" : "--", (unsigned)jumlahAntrean);
  oled.display();
}
#endif

// ==================== SIKLUS UTAMA ====================
void siklus() {
  seq++;
  float suhu = dht.readTemperature();
  float rh = dht.readHumidity();
  bool bacaOk = !isnan(suhu) && !isnan(rh);

  if (bacaOk) {
    gagalBeruntun = 0;
    s.suhu = suhu;
    s.rh = rh;
    s.sensorOk = true;
    if (jalankanModel(suhu, rh)) perbaruiSmoothing(s.mentah, s.confMentah);
  } else {
    if (gagalBeruntun < 255) gagalBeruntun++;
    s.sensorOk = gagalBeruntun < GAGAL_SENSOR_MAKS;  // 1-2 gagal: pakai hasil terakhir
  }

  bool anomaliTinggi = !isnan(s.anomali) && s.anomali > AMBANG_ANOMALI;
  bool tidakDikenal = !s.sensorOk || anomaliTinggi || kelasStabil == TIDAK_DIKENAL;
  s.label = tidakDikenal ? TIDAK_DIKENAL : kelasStabil;
  s.conf = (s.label == TIDAK_DIKENAL) ? 0 : s.prob[s.label];

  tentukanOkupansi();

  // Keputusan kipas memakai DUA hasil prediksi model, bukan ambang nilai sensor:
  //   1) kelas kenyamanan dari model Edge Impulse di ESP32 ini (setelah smoothing), dan
  //   2) okupansi dari model ESP32-CAM (M7; sebelum itu default ADA_ORANG).
  if (s.label == TIDAK_DIKENAL) s.kipas = KIPAS_SAAT_TIDAK_DIKENAL ? kipasMenyala : false;
  else s.kipas = (s.label == PANAS) && s.okupansiAda;
  aturKipas(s.kipas);

  kirimTelemetry();
#if PAKAI_OLED
  perbaruiLayar();
#endif

  Serial.printf("[%lu] %s | model %s %.2f -> %s | anomali %s | %s (%s) | kipas %s | %.3f ms | WiFi %s MQTT %s antrean %u\n",
                (unsigned long)seq,
                s.sensorOk ? String(String(s.suhu, 1) + " C " + String(s.rh, 0) + " %").c_str() : "SENSOR GAGAL",
                NAMA_KELAS[s.mentah], s.confMentah, NAMA_KELAS[s.label],
                isnan(s.anomali) ? "-" : String(s.anomali, 2).c_str(),
                s.okupansiAda ? "ADA_ORANG" : "KOSONG", s.sumberOkupansi, s.kipas ? "ON" : "OFF",
                s.inferenceMs, WiFi.status() == WL_CONNECTED ? "ok" : "putus",
                mqttTersambung ? "ok" : "putus", (unsigned)jumlahAntrean);

  if (infJumlah > 0 && seq % INTERVAL_STATISTIK == 0) {
    Serial.printf("[INFERENSI] %lu kali | min %.3f ms | rata-rata %.3f ms | maks %.3f ms | pesan dibuang %lu\n",
                  (unsigned long)infJumlah, infMin, infTotal / infJumlah, infMaks, (unsigned long)pesanDibuang);
  }
}

void setup() {
  // Relay OFF sejak awal. Di core ESP32 3.x, digitalWrite sebelum pinMode diabaikan
  // (pin keluar LOW = relay ON), jadi level OFF ditulis langsung ke register output
  // lewat gpio_set_level, lalu pinMode, lalu digitalWrite lagi sebagai pengaman.
  gpio_set_level((gpio_num_t)PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_LED_HIJAU, OUTPUT);
  pinMode(PIN_LED_KUNING, OUTPUT);
  pinMode(PIN_LED_MERAH, OUTPUT);

  Serial.begin(115200);
  delay(200);
  Serial.println();
  Serial.println("# AURA M5 - inferensi Edge Impulse + aktuator + MQTT");
  Serial.printf("# Model: %d fitur, %d kelas, anomali %s | smoothing %dx conf>=%.2f\n",
                EI_CLASSIFIER_DSP_INPUT_FRAME_SIZE, EI_CLASSIFIER_LABEL_COUNT,
                EI_CLASSIFIER_HAS_ANOMALY ? "ada" : "tidak ada", SMOOTH_N, SMOOTH_MIN_CONF);

  SerialCam.begin(115200, SERIAL_8N1, PIN_UART_CAM_RX, PIN_UART_CAM_TX);
  dht.begin();
  // PULLDOWN: jika kabel OUT PIR lepas, pin terbaca LOW (tidak ada gerakan palsu yang acak)
  if (PAKAI_PIR) pinMode(PIN_PIR, INPUT_PULLDOWN);
#if PAKAI_OLED
  mulaiOled();
#endif

  snprintf(topikTelemetry, sizeof(topikTelemetry), "%s/telemetry", MQTT_TOPIC_PREFIX);
  snprintf(topikStatus, sizeof(topikStatus), "%s/status", MQTT_TOPIC_PREFIX);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);  // non-blocking: loop tidak menunggu WiFi
  waktuBacaTerakhir = millis() - INTERVAL_BACA_MS;
}

void loop() {
  bacaUartCam();
  bacaPir();
  perbaruiLed();

  // WiFi & MQTT dikelola tanpa memblokir inferensi
  if (WiFi.status() == WL_CONNECTED) {
    if (!mqtt) {
      configTime(7 * 3600, 0, "pool.ntp.org", "time.google.com");  // WIB, sinkron di latar belakang
      mulaiMqtt();  // setelah dimulai, esp-mqtt reconnect sendiri
    }
  } else if (millis() - waktuCekWifi > 20000) {
    waktuCekWifi = millis();
    WiFi.reconnect();
  }
  kirimAntrean();

  if (millis() - waktuBacaTerakhir >= INTERVAL_BACA_MS) {
    waktuBacaTerakhir = millis();
    siklus();
  }
}
