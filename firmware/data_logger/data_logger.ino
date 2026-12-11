/**
 * AURA (Adaptive User-Voted Room Atmosphere) - SIC Batch 8 Stage 3
 * Milestone M2: Firmware mode logging (firmware/data_logger/data_logger.ino)
 *
 * - Membaca DHT11 tiap 2 detik dan mengirim SATU baris JSON tiap 10 detik lewat Serial (115200).
 * - Belum ada inferensi. Relay kipas dipaksa OFF selama logging.
 * - LED hanya indikator status logger: hijau berkedip = data terkirim dan sensor OK,
 *   merah berkedip = sensor gagal dibaca.
 *
 * Format baris data (baris lain diawali '#' dan diabaikan logger Python):
 * {"seq":12,"uptime_ms":120034,"temperature":24.4,"humidity":56.0,"sensor_ok":true,"read_fail":0}
 *
 * ESP32 tidak punya jam waktu nyata. Waktu sebenarnya (timestamp) ditambahkan oleh
 * tools/serial_logger.py memakai jam laptop, yaitu jam yang sama dengan aplikasi vote,
 * sehingga data sensor dan vote bisa dicocokkan. uptime_ms adalah waktu sejak ESP32 menyala.
 *
 * MQTT sengaja belum dipakai di M2: laptop sudah tersambung lewat USB, dan MQTT
 * ditambahkan di firmware utama M5.
 */

#include <Arduino.h>
#include <DHT.h>
#include <driver/gpio.h>  // gpio_set_level: tulis level relay sebelum pinMode

// ==================== KONFIGURASI RELAY (sama dengan M1) ====================
const bool RELAY_ACTIVE_LOW = true;  // Terkonfirmasi active-LOW saat uji M1
const uint8_t LEVEL_RELAY_OFF = RELAY_ACTIVE_LOW ? HIGH : LOW;

// ==================== PIN MAP (tetap, dari M1) ====================
const uint8_t PIN_DHT        = 4;
const uint8_t PIN_LED_HIJAU  = 18;
const uint8_t PIN_LED_KUNING = 19;
const uint8_t PIN_LED_MERAH  = 21;
const uint8_t PIN_RELAY      = 26;

#define DHT_TYPE DHT11
DHT dht(PIN_DHT, DHT_TYPE);

// ==================== INTERVAL ====================
const unsigned long INTERVAL_BACA_MS  = 2000;   // DHT11 tidak boleh dibaca lebih cepat dari 1 detik
const unsigned long INTERVAL_KIRIM_MS = 10000;  // Satu baris JSON tiap 10 detik
const unsigned long BATAS_SEGAR_MS    = 4500;   // Bacaan valid terakhir harus lebih baru dari ini
const unsigned long DURASI_KEDIP_MS   = 120;

// ==================== STATE ====================
unsigned long waktuBacaTerakhir  = 0;
unsigned long waktuKirimTerakhir = 0;
unsigned long waktuValidTerakhir = 0;
unsigned long waktuLedNyala      = 0;
uint8_t pinLedAktif = 0;              // 0 = tidak ada LED yang sedang berkedip

bool adaBacaanValid = false;
float suhuTerakhir = NAN;
float kelembapanTerakhir = NAN;
uint32_t nomorUrut = 0;
uint16_t gagalDalamJendela = 0;       // Jumlah pembacaan gagal sejak baris JSON terakhir

// Nyalakan satu LED sebentar (dimatikan non-blocking di loop)
void kedipkan(uint8_t pin) {
  if (pinLedAktif != 0) digitalWrite(pinLedAktif, LOW);
  digitalWrite(pin, HIGH);
  pinLedAktif = pin;
  waktuLedNyala = millis();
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
  digitalWrite(PIN_LED_HIJAU, LOW);
  digitalWrite(PIN_LED_KUNING, LOW);
  digitalWrite(PIN_LED_MERAH, LOW);

  Serial.begin(115200);
  delay(300);
  dht.begin();

  Serial.println();
  Serial.println("# AURA M2 data_logger siap");
  Serial.println("# Format: JSON per 10 detik (seq, uptime_ms, temperature, humidity, sensor_ok, read_fail)");

  unsigned long sekarang = millis();
  waktuBacaTerakhir  = sekarang;
  waktuKirimTerakhir = sekarang;
}

void loop() {
  unsigned long sekarang = millis();

  // 1. Baca DHT11 tiap 2 detik, simpan bacaan valid terakhir
  if (sekarang - waktuBacaTerakhir >= INTERVAL_BACA_MS) {
    waktuBacaTerakhir = sekarang;
    float kelembapan = dht.readHumidity();
    float suhu = dht.readTemperature();

    if (isnan(kelembapan) || isnan(suhu)) {
      gagalDalamJendela++;
    } else {
      suhuTerakhir = suhu;
      kelembapanTerakhir = kelembapan;
      waktuValidTerakhir = sekarang;
      adaBacaanValid = true;
    }
  }

  // 2. Kirim satu baris JSON tiap 10 detik
  if (sekarang - waktuKirimTerakhir >= INTERVAL_KIRIM_MS) {
    waktuKirimTerakhir = sekarang;
    nomorUrut++;

    // Sensor dianggap OK hanya jika ada bacaan valid yang masih segar
    bool sensorOk = adaBacaanValid && (sekarang - waktuValidTerakhir <= BATAS_SEGAR_MS);

    if (sensorOk) {
      Serial.printf("{\"seq\":%lu,\"uptime_ms\":%lu,\"temperature\":%.1f,\"humidity\":%.1f,"
                    "\"sensor_ok\":true,\"read_fail\":%u}\n",
                    (unsigned long)nomorUrut, (unsigned long)sekarang,
                    suhuTerakhir, kelembapanTerakhir, (unsigned)gagalDalamJendela);
    } else {
      Serial.printf("{\"seq\":%lu,\"uptime_ms\":%lu,\"temperature\":null,\"humidity\":null,"
                    "\"sensor_ok\":false,\"read_fail\":%u}\n",
                    (unsigned long)nomorUrut, (unsigned long)sekarang, (unsigned)gagalDalamJendela);
    }

    gagalDalamJendela = 0;
    kedipkan(sensorOk ? PIN_LED_HIJAU : PIN_LED_MERAH);
  }

  // 3. Matikan LED kedip setelah durasinya habis
  if (pinLedAktif != 0 && sekarang - waktuLedNyala >= DURASI_KEDIP_MS) {
    digitalWrite(pinLedAktif, LOW);
    pinLedAktif = 0;
  }
}
