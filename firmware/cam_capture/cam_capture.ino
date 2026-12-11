/*
  AURA M7 (bagian 1) - Pengambil foto ESP32-CAM untuk dataset okupansi

  Fungsi: mengambil foto JPEG 320x240 saat diminta laptop lewat Serial (USB programmer
  ESP32-CAM-MB), lalu mengirim byte JPEG-nya. Skrip laptop tools/ambil_foto_cam.py
  menyimpan foto berlabel KOSONG / ADA_ORANG untuk dilatih di Edge Impulse.

  Board: "AI Thinker ESP32-CAM" (esp32:esp32:esp32cam), PSRAM aktif bawaan board.
  Serial 921600. Tidak memakai WiFi, jadi tidak perlu secrets.h.

  Protokol (satu perintah per baris dari laptop):
    P      -> "PONG cam_capture 2"
    C      -> "IMG <panjang> <lebar> <tinggi>\n" + <panjang> byte JPEG + "\nEND\n"
              atau "ERR <pesan>" jika kamera gagal
    F<n>   -> nyalakan LED flash dengan kecerahan n (0-255, dibatasi FLASH_MAKS), balas "FLASH <n>".
              Flash mati sendiri jika tidak ada perintah F selama BATAS_FLASH_MS, jadi pengirim
              (tools/preview_cam.py) wajib mengulang perintah F secara berkala.
  Pesan lain dari sketch ini selalu diawali '#', agar tidak tercampur dengan data foto.

  Flash hanya untuk melihat posisi kamera di ruangan gelap. Foto dataset (ambil_foto_cam.py)
  tidak pernah mengirim F, jadi selalu diambil tanpa flash, sama seperti saat inferensi nanti.
*/

#include "esp_camera.h"

// ==================== PIN KAMERA (modul AI-Thinker) ====================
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

const int PIN_LED_FLASH = 4;   // LED putih terang di depan: mati kecuali diminta lewat perintah F
const int PIN_LED_MERAH = 33;  // LED merah kecil di belakang (aktif LOW): menyala saat foto dikirim

// ==================== PARAMETER ====================
const uint32_t    BAUD          = 921600;
const framesize_t UKURAN_FOTO   = FRAMESIZE_QVGA;  // 320x240; Edge Impulse nanti mengecilkan ke 96x96
const int         KUALITAS_JPEG = 12;              // 10-15: makin kecil makin tajam dan makin besar file
const uint32_t    JEDA_COBA_ULANG_MS = 5000;       // jika kamera gagal init, coba lagi tiap 5 detik
// Pengaturan cahaya. WAJIB sama persis di firmware inferensi M7 bagian 2, karena model belajar
// dari foto dengan pengaturan ini.
const int           AE_LEVEL  = 1;               // -2..2: koreksi auto exposure, +1 = lebih terang
const gainceiling_t GAIN_MAKS = GAINCEILING_8X;  // batas penguatan; makin tinggi makin terang tapi berbintik
const bool          PUTAR_180 = true;            // kamera terpasang terbalik: balik gambar di sensor (vflip + hmirror)
// Flash: LED sangat terang dan cepat panas, dan arusnya bisa membuat tegangan USB turun (brownout).
const int      FLASH_MAKS     = 128;    // batas duty PWM 0-255 (128 = setengah terang)
const uint32_t BATAS_FLASH_MS = 30000;  // flash mati sendiri jika 30 detik tidak ada perintah F
const uint8_t  KANAL_FLASH    = 7;      // kanal LEDC 7 (timer 3); kanal 0/timer 0 dipakai XCLK kamera

bool kameraOk = false;
uint32_t waktuCobaTerakhir = 0;
String perintah;
int flashLevel = 0;
uint32_t waktuFlashTerakhir = 0;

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
  c.fb_count = psramFound() ? 2 : 1;
  c.fb_location = psramFound() ? CAMERA_FB_IN_PSRAM : CAMERA_FB_IN_DRAM;
  c.grab_mode = CAMERA_GRAB_LATEST;  // selalu ambil frame terbaru, bukan antrean lama

  esp_err_t err = esp_camera_init(&c);
  if (err != ESP_OK) {
    Serial.printf("# ERROR kamera gagal init (0x%x). Cek kabel pita kamera, lalu tekan RST.\n", err);
    return false;
  }
  sensor_t *s = esp_camera_sensor_get();
  if (s) {
    s->set_exposure_ctrl(s, 1);        // auto exposure
    s->set_aec2(s, 1);                 // auto exposure versi DSP: lebih baik di ruangan redup
    s->set_ae_level(s, AE_LEVEL);
    s->set_gain_ctrl(s, 1);            // auto gain
    s->set_gainceiling(s, GAIN_MAKS);
    s->set_whitebal(s, 1);             // auto white balance
    s->set_vflip(s, PUTAR_180 ? 1 : 0);
    s->set_hmirror(s, PUTAR_180 ? 1 : 0);
  }
  Serial.printf("# Kamera OK: sensor PID 0x%x, PSRAM %s, foto %dx%d JPEG q%d, AE %+d, gain maks %dx, putar 180: %s\n",
                s ? s->id.PID : 0, psramFound() ? "ada" : "TIDAK ADA", 320, 240, KUALITAS_JPEG,
                AE_LEVEL, 2 << (int)GAIN_MAKS, PUTAR_180 ? "ya" : "tidak");

  // Buang beberapa frame awal agar exposure dan white balance sempat menyesuaikan
  for (int i = 0; i < 15; i++) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (fb) esp_camera_fb_return(fb);
    delay(100);
  }
  return true;
}

void kirimFoto() {
  if (!kameraOk) {
    Serial.println("ERR kamera belum siap");
    return;
  }
  // Ambil lalu buang satu frame, supaya foto yang dikirim benar-benar diambil sekarang
  camera_fb_t *fb = esp_camera_fb_get();
  if (fb) esp_camera_fb_return(fb);
  fb = esp_camera_fb_get();
  if (!fb) {
    Serial.println("ERR gagal mengambil frame");
    return;
  }

  digitalWrite(PIN_LED_MERAH, LOW);
  Serial.printf("IMG %u %u %u\n", (unsigned)fb->len, (unsigned)fb->width, (unsigned)fb->height);
  Serial.write(fb->buf, fb->len);
  Serial.print("\nEND\n");
  Serial.flush();
  esp_camera_fb_return(fb);
  digitalWrite(PIN_LED_MERAH, HIGH);
}

// Atur kecerahan flash (dibatasi 0..FLASH_MAKS) dan catat waktunya untuk batas auto-mati
void aturFlash(int level) {
  flashLevel = constrain(level, 0, FLASH_MAKS);
  waktuFlashTerakhir = millis();
  ledcWrite(PIN_LED_FLASH, flashLevel);
}

// true jika teks berisi 1-3 digit angka saja
bool angkaValid(const String &t) {
  if (t.length() == 0 || t.length() > 3) return false;
  for (unsigned i = 0; i < t.length(); i++) {
    if (!isDigit(t[i])) return false;
  }
  return true;
}

void jalankanPerintah(String p) {
  p.trim();
  if (p.length() == 0) return;
  if (p == "P") {
    Serial.println("PONG cam_capture 2");
  } else if (p == "C") {
    kirimFoto();
  } else if (p[0] == 'F') {
    String angka = p.substring(1);
    angka.trim();
    if (!angkaValid(angka)) {
      Serial.println("ERR format flash: F<0-255>");
      return;
    }
    aturFlash(angka.toInt());
    Serial.printf("FLASH %d\n", flashLevel);
  } else {
    Serial.printf("# perintah tidak dikenal: %s\n", p.c_str());
  }
}

// ==================== SETUP & LOOP ====================
void setup() {
  pinMode(PIN_LED_FLASH, OUTPUT);
  digitalWrite(PIN_LED_FLASH, LOW);
  pinMode(PIN_LED_MERAH, OUTPUT);
  digitalWrite(PIN_LED_MERAH, HIGH);

  Serial.begin(BAUD);
  delay(300);
  Serial.println();
  Serial.println("# AURA M7 cam_capture siap (perintah: P = ping, C = ambil foto, F<n> = flash)");
  kameraOk = mulaiKamera();
  waktuCobaTerakhir = millis();

  // PWM flash di kanal terpisah dari XCLK kamera; mulai dalam keadaan mati
  if (!ledcAttachChannel(PIN_LED_FLASH, 5000, 8, KANAL_FLASH)) {
    Serial.println("# ERROR PWM flash gagal dipasang");
  }
  aturFlash(0);
}

void loop() {
  // Baca perintah per baris dari laptop
  while (Serial.available()) {
    char ch = (char)Serial.read();
    if (ch == '\n' || ch == '\r') {
      jalankanPerintah(perintah);
      perintah = "";
    } else if (perintah.length() < 16) {
      perintah += ch;
    }
  }

  // Pengaman: matikan flash jika pengirim berhenti mengulang perintah F (mis. preview ditutup)
  if (flashLevel > 0 && millis() - waktuFlashTerakhir >= BATAS_FLASH_MS) {
    aturFlash(0);
    Serial.println("# flash dimatikan otomatis (tidak ada perintah F selama 30 detik)");
  }

  // Kamera gagal saat boot (mis. kabel pita longgar): coba lagi berkala
  if (!kameraOk && millis() - waktuCobaTerakhir >= JEDA_COBA_ULANG_MS) {
    waktuCobaTerakhir = millis();
    esp_camera_deinit();
    kameraOk = mulaiKamera();
  }
  delay(2);
}
