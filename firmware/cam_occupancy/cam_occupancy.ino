/*
  AURA M7 (bagian 2) - Inferensi okupansi di ESP32-CAM

  Alur: kamera (JPEG 320x240, pengaturan SAMA dengan cam_capture) -> decode RGB888
        -> resize sesuai mode impulse Edge Impulse -> run_classifier (di device)
        -> keputusan stabil ADA_ORANG / KOSONG -> baris "OCC,<label>,<confidence>"
        lewat UART ke ESP32 utama (GPIO16, Serial2 di firmware esp32_comfort).

  Board: "AI Thinker ESP32-CAM" (esp32:esp32:esp32cam), PSRAM wajib ada.
  Library: Arduino library dari proyek Edge Impulse okupansi (BUKAN proyek kenyamanan M4).
  Tidak memakai WiFi, jadi tidak perlu secrets.h.

  Wiring ke ESP32 utama (lihat docs/m7_inferensi_kamera.md):
    ESP32-CAM GPIO13 (TX UART1) -> ESP32 utama GPIO16 (RX Serial2)
    ESP32-CAM GND               -> GND ESP32 utama (wajib, ground bersama)
  GPIO13 dipilih karena bukan pin kamera, bukan pin strapping, dan slot kartu SD tidak dipakai.

  Serial USB (115200) hanya untuk memantau. Perintah dari Serial Monitor:
    W -> rata-rata warna R/G/B di tengah gambar, untuk mengecek urutan kanal (TUKAR_BGR)

  build_opt.h (di folder ini, dibaca otomatis oleh core ESP32 saat compile, juga dari Arduino IDE):
    -DEI_MAX_OVERFLOW_BUFFER_COUNT=64. Model float32 ini butuh ±50 buffer tambahan per inferensi,
    sedangkan bawaan library hanya 10, sehingga muncul "ERR: Failed to allocate persistent buffer"
    berulang (uji 2026-12-11). Mengubah build_opt.h membuat seluruh library di-compile ulang (±30 menit).
*/

// Nama header = nama proyek Edge Impulse + "_inferencing.h". Ganti jika nama proyeknya lain.
#include <AURA_OKUPANSI_inferencing.h>
#include "edge-impulse-sdk/dsp/image/image.hpp"
#include "esp_camera.h"
#include "img_converters.h"

#if EI_CLASSIFIER_SENSOR != EI_CLASSIFIER_SENSOR_CAMERA
#error "Library Edge Impulse ini bukan model kamera. Pasang library dari proyek okupansi M7, bukan model kenyamanan M4."
#endif
#if EI_CLASSIFIER_RESIZE_MODE == EI_CLASSIFIER_RESIZE_NONE
#error "Impulse tidak punya mode resize gambar. Cek blok Image data di Edge Impulse."
#endif

// ==================== PIN KAMERA (modul AI-Thinker, sama dengan cam_capture) ====================
#define PWDN_GPIO_NUM  32
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM   0
#define SIOD_GPIO_NUM  26
#define SIOC_GPIO_NUM  27
#define Y9_GPIO_NUM    35
#define Y8_GPIO_NUM    34
#define Y7_GPIO_NUM    39
#define Y6_GPIO_NUM    36
#define Y5_GPIO_NUM    21
#define Y4_GPIO_NUM    19
#define Y3_GPIO_NUM    18
#define Y2_GPIO_NUM     5
#define VSYNC_GPIO_NUM 25
#define HREF_GPIO_NUM  23
#define PCLK_GPIO_NUM  22

const int PIN_LED_FLASH = 4;   // LED flash selalu mati: foto dataset juga diambil tanpa flash
const int PIN_LED_MERAH = 33;  // LED merah kecil (aktif LOW): menyala saat status stabil ADA_ORANG

// ==================== PARAMETER ====================
// Pengaturan kamera WAJIB sama persis dengan firmware/cam_capture, karena model belajar dari foto itu.
const framesize_t   UKURAN_FOTO   = FRAMESIZE_QVGA;  // 320x240
const int           LEBAR_FOTO    = 320;
const int           TINGGI_FOTO   = 240;
const int           KUALITAS_JPEG = 12;
const int           AE_LEVEL      = 1;
const gainceiling_t GAIN_MAKS     = GAINCEILING_8X;
const bool          PUTAR_180     = true;

// Urutan kanal hasil fmt2rgb888_bounded. Contoh resmi Edge Impulse menukar B,G,R -> R,G,B (esp32-camera
// issue #379), tapi di core esp32 3.3.13 keluarannya sudah R,G,B. Bukti (uji 2026-12-11, perintah W di
// ruangan kosong): dengan tukar, tengah gambar R 135 G 144 B 141 (biru > merah); di 5 sesi foto dataset
// yang didekode di laptop, biru selalu paling rendah (B - R = -4 s.d. -10). Tanpa tukar: R 141, B 135, cocok.
const bool TUKAR_BGR = false;

// UART ke ESP32 utama (format dan baud sama dengan penerima di esp32_comfort)
const int      PIN_UART_TX = 13;
const int      PIN_UART_RX = 14;      // cadangan dari GPIO17 ESP32 utama, belum dipakai
const uint32_t BAUD_UART   = 115200;
const uint32_t BAUD_USB    = 115200;

// Keputusan okupansi. ESP32 utama memakai label ini apa adanya untuk relay kipas, jadi
// kestabilan diurus di sini agar kipas tidak nyala-mati karena satu frame yang salah.
const float    AMBANG_ADA        = 0.60f;  // frame dihitung ADA jika P(ADA_ORANG) >= ini
const float    AMBANG_KOSONG     = 0.60f;  // frame dihitung KOSONG jika P(KOSONG) >= ini; di antaranya = ragu
const uint8_t  N_ADA             = 2;      // ADA_ORANG berlaku setelah 2 frame ADA berturut-turut
const uint8_t  N_KOSONG          = 3;      // KOSONG berlaku setelah 3 frame KOSONG berturut-turut ...
const uint32_t TAHAN_ADA_MS      = 15000;  // ... dan minimal 15 detik sejak frame ADA terakhir
const uint32_t JEDA_INFERENSI_MS = 1000;   // paling cepat 1 inferensi/detik; model v2 float32 butuh ±2,7 s, jadi praktis ±3 s
const uint32_t JEDA_COBA_ULANG_MS = 5000;  // jika kamera gagal init, coba lagi tiap 5 detik

// ==================== STATUS ====================
HardwareSerial UartUtama(1);

const size_t UKURAN_RGB   = (size_t)LEBAR_FOTO * TINGGI_FOTO * 3;
// Mode "fit shortest" milik Edge Impulse memotong frame dulu (320x240 -> 240x240) KE bufModel, baru
// memperkecilnya ke 96x96 di tempat. Jadi bufModel harus muat hasil potongan, bukan hanya 96x96x3.
// Dibuat seukuran frame penuh supaya aman untuk semua mode resize. (Bug 2026-12-11: buffer 96x96x3
// meluap ±145 KB dan merusak heap, ESP32-CAM crash "block_trim_free" di run_classifier pertama.)
const size_t UKURAN_MODEL = UKURAN_RGB;
uint8_t *bufRgb = nullptr;    // frame penuh hasil decode JPEG (PSRAM)
uint8_t *bufModel = nullptr;  // hasil potong + resize; 96x96x3 pertama berisi input model

bool kameraOk = false, labelOk = false;
uint32_t waktuCobaKamera = 0, waktuInferensi = 0, nomor = 0;

enum Status : uint8_t { BELUM_TAHU, ST_ADA, ST_KOSONG };
Status stabil = BELUM_TAHU;
uint8_t hitungAda = 0, hitungKosong = 0;
bool pernahAda = false;
uint32_t adaTerakhirMs = 0;
int idxAda = -1, idxKosong = -1;
String perintah;

// ==================== KAMERA ====================
bool mulaiKamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0;
  c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = Y2_GPIO_NUM;
  c.pin_d1 = Y3_GPIO_NUM;
  c.pin_d2 = Y4_GPIO_NUM;
  c.pin_d3 = Y5_GPIO_NUM;
  c.pin_d4 = Y6_GPIO_NUM;
  c.pin_d5 = Y7_GPIO_NUM;
  c.pin_d6 = Y8_GPIO_NUM;
  c.pin_d7 = Y9_GPIO_NUM;
  c.pin_xclk = XCLK_GPIO_NUM;
  c.pin_pclk = PCLK_GPIO_NUM;
  c.pin_vsync = VSYNC_GPIO_NUM;
  c.pin_href = HREF_GPIO_NUM;
  c.pin_sccb_sda = SIOD_GPIO_NUM;
  c.pin_sccb_scl = SIOC_GPIO_NUM;
  c.pin_pwdn = PWDN_GPIO_NUM;
  c.pin_reset = RESET_GPIO_NUM;
  c.xclk_freq_hz = 20000000;
  c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = UKURAN_FOTO;
  c.jpeg_quality = KUALITAS_JPEG;
  c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;

  esp_err_t err = esp_camera_init(&c);
  if (err != ESP_OK) {
    Serial.printf("# ERROR kamera gagal init (0x%x). Cek kabel pita kamera, lalu tekan RST.\n", err);
    return false;
  }
  sensor_t *s = esp_camera_sensor_get();
  if (s) {  // sama persis dengan cam_capture
    s->set_exposure_ctrl(s, 1);
    s->set_aec2(s, 1);
    s->set_ae_level(s, AE_LEVEL);
    s->set_gain_ctrl(s, 1);
    s->set_gainceiling(s, GAIN_MAKS);
    s->set_whitebal(s, 1);
    s->set_vflip(s, PUTAR_180 ? 1 : 0);
    s->set_hmirror(s, PUTAR_180 ? 1 : 0);
  }
  Serial.printf("# Kamera OK: %dx%d JPEG q%d, AE %+d, gain maks %dx, putar 180: %s\n", LEBAR_FOTO, TINGGI_FOTO,
                KUALITAS_JPEG, AE_LEVEL, 2 << (int)GAIN_MAKS, PUTAR_180 ? "ya" : "tidak");
  for (int i = 0; i < 15; i++) {  // beri waktu exposure dan white balance menyesuaikan
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
    delay(100);
  }
  return true;
}

// Ambil frame baru, decode ke bufRgb, lalu resize ke bufModel dengan mode yang sama dengan impulse
bool ambilGambar() {
  camera_fb_t *fb = esp_camera_fb_get();  // buang satu frame agar gambar benar-benar baru (sama dengan cam_capture)
  if (fb) esp_camera_fb_return(fb);
  fb = esp_camera_fb_get();
  if (!fb) return false;
  bool ok = fb->format == PIXFORMAT_JPEG && fb->width == LEBAR_FOTO && fb->height == TINGGI_FOTO &&
            fmt2rgb888_bounded(fb->buf, fb->len, PIXFORMAT_JPEG, bufRgb, UKURAN_RGB);
  esp_camera_fb_return(fb);
  if (!ok) return false;
  return ei::image::processing::resize_image_using_mode(bufRgb, LEBAR_FOTO, TINGGI_FOTO, bufModel,
                                                         EI_CLASSIFIER_INPUT_WIDTH, EI_CLASSIFIER_INPUT_HEIGHT,
                                                         3, EI_CLASSIFIER_RESIZE_MODE) == 0;
}

// Edge Impulse meminta piksel sebagai float 0xRRGGBB; blok DSP mengubahnya ke grayscale jika impulse memakai grayscale
static int ambilDataModel(size_t offset, size_t length, float *out) {
  size_t ix = offset * 3;
  for (size_t i = 0; i < length; i++, ix += 3) {
    uint8_t r = bufModel[ix], g = bufModel[ix + 1], b = bufModel[ix + 2];
    if (TUKAR_BGR) { uint8_t t = r; r = b; b = t; }
    out[i] = (float)(((uint32_t)r << 16) | ((uint32_t)g << 8) | b);
  }
  return 0;
}

// ==================== KEPUTUSAN OKUPANSI ====================
void perbaruiStatus(float pAda, float pKosong) {
  uint32_t kini = millis();
  if (pAda >= AMBANG_ADA) {
    if (hitungAda < 255) hitungAda++;
    hitungKosong = 0;
    adaTerakhirMs = kini;
    pernahAda = true;
  } else if (pKosong >= AMBANG_KOSONG) {
    if (hitungKosong < 255) hitungKosong++;
    hitungAda = 0;
  } else {  // ragu: memutus kedua rangkaian, status lama tetap
    hitungAda = 0;
    hitungKosong = 0;
  }
  if (hitungAda >= N_ADA) stabil = ST_ADA;
  else if (hitungKosong >= N_KOSONG && (!pernahAda || kini - adaTerakhirMs >= TAHAN_ADA_MS)) stabil = ST_KOSONG;
}

void inferensi() {
  if (!ambilGambar()) {
    Serial.println("# ERROR gagal mengambil atau mengolah gambar");
    return;
  }
  signal_t sinyal;
  sinyal.total_length = EI_CLASSIFIER_INPUT_WIDTH * EI_CLASSIFIER_INPUT_HEIGHT;
  sinyal.get_data = &ambilDataModel;
  ei_impulse_result_t hasil = {};
  EI_IMPULSE_ERROR err = run_classifier(&sinyal, &hasil, false);
  if (err != EI_IMPULSE_OK) {
    Serial.printf("# ERROR run_classifier: %d\n", (int)err);
    return;
  }
  float pAda = hasil.classification[idxAda].value;
  float pKosong = hasil.classification[idxKosong].value;
  perbaruiStatus(pAda, pKosong);
  nomor++;

  const char *teksStabil = stabil == ST_ADA ? "ADA_ORANG" : stabil == ST_KOSONG ? "KOSONG" : "-";
  Serial.printf("# [%lu] ADA_ORANG %.2f KOSONG %.2f -> %s | dsp %d ms, nn %d ms\n", (unsigned long)nomor, pAda,
                pKosong, teksStabil, hasil.timing.dsp, hasil.timing.classification);
  digitalWrite(PIN_LED_MERAH, stabil == ST_ADA ? LOW : HIGH);

  // Belum ada keputusan stabil: jangan kirim, ESP32 utama tetap memakai PIR/default
  if (stabil == BELUM_TAHU) return;
  char baris[40];
  snprintf(baris, sizeof(baris), "OCC,%s,%.2f", teksStabil, stabil == ST_ADA ? pAda : pKosong);
  UartUtama.println(baris);
  Serial.println(baris);
}

// Rata-rata warna di tengah gambar setelah urutan kanal disesuaikan. Benda merah di tengah -> R terbesar.
void cekWarna() {
  if (!ambilGambar()) {
    Serial.println("# ERROR gagal mengambil gambar");
    return;
  }
  uint64_t jumlah[3] = {0, 0, 0};
  uint32_t n = 0;
  for (int y = TINGGI_FOTO / 3; y < 2 * TINGGI_FOTO / 3; y++) {
    for (int x = LEBAR_FOTO / 3; x < 2 * LEBAR_FOTO / 3; x++) {
      const uint8_t *p = bufRgb + ((size_t)y * LEBAR_FOTO + x) * 3;
      jumlah[0] += p[0];
      jumlah[1] += p[1];
      jumlah[2] += p[2];
      n++;
    }
  }
  float k0 = jumlah[0] / (float)n, k1 = jumlah[1] / (float)n, k2 = jumlah[2] / (float)n;
  Serial.printf("# WARNA tengah: R %.0f G %.0f B %.0f (TUKAR_BGR=%s)\n", TUKAR_BGR ? k2 : k0, k1, TUKAR_BGR ? k0 : k2,
                TUKAR_BGR ? "true" : "false");
}

// ==================== SETUP & LOOP ====================
void setup() {
  pinMode(PIN_LED_FLASH, OUTPUT);
  digitalWrite(PIN_LED_FLASH, LOW);
  pinMode(PIN_LED_MERAH, OUTPUT);
  digitalWrite(PIN_LED_MERAH, HIGH);

  Serial.begin(BAUD_USB);
  UartUtama.begin(BAUD_UART, SERIAL_8N1, PIN_UART_RX, PIN_UART_TX);
  delay(300);
  Serial.println();
  Serial.println("# AURA M7 cam_occupancy: inferensi okupansi -> OCC ke ESP32 utama (GPIO13)");
  Serial.printf("# Model: input %dx%d, %d label, mode resize %d\n", EI_CLASSIFIER_INPUT_WIDTH,
                EI_CLASSIFIER_INPUT_HEIGHT, EI_CLASSIFIER_LABEL_COUNT, EI_CLASSIFIER_RESIZE_MODE);

  for (size_t i = 0; i < EI_CLASSIFIER_LABEL_COUNT; i++) {
    if (strcmp(ei_classifier_inferencing_categories[i], "ADA_ORANG") == 0) idxAda = i;
    else if (strcmp(ei_classifier_inferencing_categories[i], "KOSONG") == 0) idxKosong = i;
  }
  labelOk = idxAda >= 0 && idxKosong >= 0;
  if (!labelOk) Serial.println("# ERROR label model harus ADA_ORANG dan KOSONG. Inferensi tidak dijalankan.");

  if (!psramFound()) Serial.println("# ERROR PSRAM tidak terdeteksi. Pilih board AI Thinker ESP32-CAM.");
  bufRgb = (uint8_t *)ps_malloc(UKURAN_RGB);
  bufModel = (uint8_t *)ps_malloc(UKURAN_MODEL);
  if (!bufRgb || !bufModel) Serial.println("# ERROR memori gambar tidak cukup");

  kameraOk = bufRgb && bufModel && mulaiKamera();
  waktuCobaKamera = millis();
}

void loop() {
  while (Serial.available()) {  // perintah dari Serial Monitor
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      perintah.trim();
      if (perintah.equalsIgnoreCase("W")) cekWarna();
      perintah = "";
    } else if (perintah.length() < 8) {
      perintah += ch;
    }
  }

  if (!kameraOk) {  // kabel pita longgar dsb.: coba lagi berkala
    if (bufRgb && bufModel && millis() - waktuCobaKamera >= JEDA_COBA_ULANG_MS) {
      waktuCobaKamera = millis();
      esp_camera_deinit();
      kameraOk = mulaiKamera();
    }
    delay(10);
    return;
  }

  if (labelOk && millis() - waktuInferensi >= JEDA_INFERENSI_MS) {
    waktuInferensi = millis();
    inferensi();
  }
  delay(2);
}
