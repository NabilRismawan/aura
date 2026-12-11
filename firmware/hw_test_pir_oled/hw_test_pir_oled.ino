/*
  AURA - Uji PIR HC-SR501 + OLED 0.96" (SSD1306) sebelum dipakai firmware M5

  Yang diuji:
    - I2C scan di SDA=GPIO32, SCL=GPIO33 -> OLED harus muncul di 0x3C atau 0x3D
    - PIR OUT di GPIO27: setiap picu dicatat di Serial, LED hijau menyala selama PIR HIGH
    - DHT11 tetap dibaca agar terlihat semua sensor bisa jalan bersamaan
  Relay kipas (GPIO26) dipaksa OFF selama uji.

  Board: ESP32 Dev Module. Library: Adafruit SSD1306 (+ GFX, BusIO), DHT sensor library.
  Serial Monitor 115200. Setelah uji, upload kembali firmware yang dibutuhkan (mis. data_logger).
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <DHT.h>
#include <driver/gpio.h>  // gpio_set_level: tulis level relay sebelum pinMode

// Pin sama dengan firmware M5
const uint8_t PIN_DHT = 4;
const uint8_t PIN_LED_HIJAU = 18;
const uint8_t PIN_LED_KUNING = 19;
const uint8_t PIN_LED_MERAH = 21;
const uint8_t PIN_RELAY = 26;
const uint8_t PIN_PIR = 27;
const int PIN_I2C_SDA = 32;
const int PIN_I2C_SCL = 33;
const uint8_t LEVEL_RELAY_OFF = HIGH;  // relay active-LOW (terkonfirmasi M1)

const uint32_t PIR_PEMANASAN_MS = 60000;  // HC-SR501 belum stabil ±1 menit pertama

Adafruit_SSD1306 oled(128, 64, &Wire, -1);
DHT dht(PIN_DHT, DHT11);

bool oledAda = false;
uint8_t alamatOled = 0;
bool pirSebelum = false;
uint32_t jumlahPicu = 0, waktuNaik = 0, waktuGerakTerakhir = 0;
uint32_t waktuCetak = 0, waktuDht = 0;
float suhu = NAN, rh = NAN;

// Baca level pin tanpa pull, dengan pull-up, dan dengan pull-down internal untuk menebak kondisi kabel.
// Dipanggil sebelum Wire.begin(). Modul OLED yang menyala punya pull-up sendiri (4,7-10 kOhm),
// jadi pin tetap HIGH walau pull-down internal (±45 kOhm) aktif.
// Untuk PIR (pir = true) artinya berbeda: OUT HC-SR501 yang menyala didorong LOW saat tidak ada gerakan.
void diagnosaPin(int pin, const char *nama, bool pir = false) {
  pinMode(pin, INPUT);
  delay(5);
  int bebas = digitalRead(pin);
  pinMode(pin, INPUT_PULLUP);
  delay(5);
  int up = digitalRead(pin);
  pinMode(pin, INPUT_PULLDOWN);
  delay(5);
  int down = digitalRead(pin);
  pinMode(pin, INPUT);
  const char *arti;
  if (pir) {
    if (up == LOW) arti = "LOW -> normal untuk PIR yang menyala tanpa gerakan; jika tidak pernah GERAK setelah pemanasan, cek VCC (VIN 5V) dan GND";
    else if (down == HIGH) arti = "HIGH -> ada gerakan, atau OUT tersangkut HIGH jika terus HIGH saat kubah ditutup";
    else arti = "MENGAMBANG -> kabel OUT lepas / salah pin, atau GND PIR tidak tersambung";
  } else if (up == LOW) arti = "TERTAHAN LOW -> modul tidak dapat daya, VCC/GND tertukar, atau korslet ke GND";
  else if (down == HIGH) arti = "ada pull-up modul -> kabel tersambung ke modul yang menyala (normal)";
  else arti = "MENGAMBANG -> tidak tersambung ke modul (kabel lepas / salah pin)";
  Serial.printf("[DIAG] %s GPIO%d: tanpa-pull=%d pull-up=%d pull-down=%d -> %s\n", nama, pin, bebas, up, down, arti);
}

uint8_t scanI2C(int sda, int scl) {
  uint8_t ketemu = 0;
  Wire.begin(sda, scl);
  Wire.setClock(100000);
  Wire.setTimeOut(20);
  Serial.printf("[I2C] Scan di SDA=GPIO%d SCL=GPIO%d ...\n", sda, scl);
  uint32_t t0 = millis();
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) {
      Serial.printf("[I2C] Perangkat di 0x%02X\n", a);
      ketemu++;
    }
  }
  Serial.printf("[I2C] %u perangkat, scan %lu ms%s\n", ketemu, (unsigned long)(millis() - t0),
                millis() - t0 > 1000 ? " (lambat = jalur tertahan LOW / timeout)" : "");
  return ketemu;
}

void tampil() {
  if (!oledAda) return;
  uint32_t t = millis();
  oled.clearDisplay();
  oled.setTextSize(1);
  oled.setCursor(0, 0);
  oled.print("UJI PIR + OLED");
  oled.setTextSize(2);
  oled.setCursor(0, 12);
  oled.print(pirSebelum ? "GERAK!" : "diam");
  oled.setTextSize(1);
  oled.setCursor(0, 32);
  if (waktuGerakTerakhir) oled.printf("picu %lu, %lus lalu", (unsigned long)jumlahPicu, (unsigned long)((t - waktuGerakTerakhir) / 1000));
  else oled.printf("picu %lu", (unsigned long)jumlahPicu);
  oled.setCursor(0, 44);
  if (isnan(suhu)) oled.print("DHT11: gagal baca");
  else {
    oled.printf("%.1f", suhu);
    oled.write(248);  // simbol derajat
    oled.printf("C  %.0f%%RH", rh);
  }
  oled.setCursor(0, 56);
  if (t < PIR_PEMANASAN_MS) oled.printf("PIR pemanasan %lus", (unsigned long)((PIR_PEMANASAN_MS - t) / 1000));
  else oled.print("PIR siap");
  oled.display();
}

void setup() {
  // Kipas OFF sejak awal. digitalWrite sebelum pinMode diabaikan di core ESP32 3.x,
  // jadi level OFF ditulis lewat gpio_set_level, lalu pinMode, lalu digitalWrite lagi.
  gpio_set_level((gpio_num_t)PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_LED_HIJAU, OUTPUT);
  pinMode(PIN_LED_KUNING, OUTPUT);
  pinMode(PIN_LED_MERAH, OUTPUT);
  digitalWrite(PIN_LED_HIJAU, LOW);
  digitalWrite(PIN_LED_KUNING, LOW);
  digitalWrite(PIN_LED_MERAH, LOW);
  pinMode(PIN_PIR, INPUT_PULLDOWN);

  Serial.begin(115200);
  delay(300);
  Serial.println();
  Serial.println("# AURA uji PIR (GPIO27) + OLED (SDA32/SCL33) + DHT11 (GPIO4)");

  diagnosaPin(PIN_I2C_SDA, "SDA");
  diagnosaPin(PIN_I2C_SCL, "SCL");
  diagnosaPin(PIN_PIR, "PIR OUT", true);
  pinMode(PIN_PIR, INPUT_PULLDOWN);  // kembalikan pull-down setelah diagnosa (tanpa ini pin mengambang = picu palsu)
  if (scanI2C(PIN_I2C_SDA, PIN_I2C_SCL) == 0) {
    // Coba dengan SDA/SCL ditukar untuk mendeteksi kabel tertukar
    Wire.end();
    if (scanI2C(PIN_I2C_SCL, PIN_I2C_SDA) > 0) {
      Serial.println("[I2C] Ketemu saat ditukar: kabel SDA dan SCL TERTUKAR. Pindahkan SDA->GPIO32, SCL->GPIO33.");
    }
    Wire.end();
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  }
  Wire.setClock(400000);
  const uint8_t kandidat[] = {0x3C, 0x3D};
  for (uint8_t a : kandidat) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0 && oled.begin(SSD1306_SWITCHCAPVCC, a, true, false)) {
      oledAda = true;
      alamatOled = a;
      break;
    }
  }
  if (oledAda) {
    oled.cp437(true);
    oled.setTextColor(SSD1306_WHITE);
    Serial.printf("[OLED] OK di 0x%02X. Layar harus menampilkan 'UJI PIR + OLED'.\n", alamatOled);
  } else {
    Serial.println("[OLED] GAGAL: tidak ada SSD1306 di 0x3C/0x3D.");
  }
  dht.begin();
  Serial.println("[PIR] Pemanasan 60 detik; picu selama itu bisa palsu. Lambaikan tangan setelah 'PIR siap'.");
}

void loop() {
  uint32_t t = millis();
  bool pir = digitalRead(PIN_PIR) == HIGH;
  if (pir && !pirSebelum) {
    jumlahPicu++;
    waktuNaik = t;
    waktuGerakTerakhir = t;
    Serial.printf("[PIR] GERAK (picu ke-%lu, detik ke-%lu)%s\n", (unsigned long)jumlahPicu, (unsigned long)(t / 1000),
                  t < PIR_PEMANASAN_MS ? " - masih pemanasan" : "");
  } else if (!pir && pirSebelum) {
    Serial.printf("[PIR] diam lagi; OUT HIGH selama %.1f detik\n", (t - waktuNaik) / 1000.0f);
  }
  if (pir) waktuGerakTerakhir = t;
  pirSebelum = pir;
  digitalWrite(PIN_LED_HIJAU, pir);  // umpan balik langsung di breadboard

  if (t - waktuDht >= 2000) {
    waktuDht = t;
    suhu = dht.readTemperature();
    rh = dht.readHumidity();
  }
  if (t - waktuCetak >= 1000) {
    waktuCetak = t;
    Serial.printf("[STATUS] t=%lus PIR=%s picu=%lu OLED=%s DHT=%s\n", (unsigned long)(t / 1000), pir ? "HIGH" : "low",
                  (unsigned long)jumlahPicu, oledAda ? "ok" : "GAGAL",
                  isnan(suhu) ? "gagal" : String(String(suhu, 1) + "C " + String(rh, 0) + "%").c_str());
    tampil();
  }
}
