/**
 * AURA (Adaptive User-Voted Room Atmosphere) - SIC Batch 8 Stage 3
 * Tahap 1: Uji Fungsi Hardware (firmware/hw_test/hw_test.ino)
 *
 * Menguji seluruh komponen pada ESP32 DevKit V1 secara non-blocking (millis):
 * - Sensor DHT11 (GPIO4)       : Baca suhu & kelembapan tiap 2 detik (dengan proteksi NaN)
 * - 3x Indikator LED           : Hijau (GPIO18), Kuning (GPIO19), Merah (GPIO21) bergantian tiap 1 detik
 * - Relay 1-Channel (GPIO26)   : Siklus ON 3 detik / OFF 3 detik (aman dari glitch saat boot)
 */

#include <Arduino.h>
#include <DHT.h>

// ==================== KONFIGURASI MODUL RELAY ====================
// Ubah ke false jika modul relay Anda menyala saat diberi logika HIGH (Active-HIGH)
const bool RELAY_ACTIVE_LOW = true;

const uint8_t LEVEL_RELAY_ON  = RELAY_ACTIVE_LOW ? LOW : HIGH;
const uint8_t LEVEL_RELAY_OFF = RELAY_ACTIVE_LOW ? HIGH : LOW;

// ==================== PEMETAAN PIN ESP32 DEVKIT V1 ====================
const uint8_t PIN_DHT        = 4;   // DATA DHT11 (VCC -> 3V3, GND -> GND)
const uint8_t PIN_LED_HIJAU  = 18;  // Indikator kelas NYAMAN (+ resistor 220 ohm)
const uint8_t PIN_LED_KUNING = 19;  // Indikator kelas LEMBAP (+ resistor 220 ohm)
const uint8_t PIN_LED_MERAH  = 21;  // Indikator kelas PANAS  (+ resistor 220 ohm)
const uint8_t PIN_RELAY      = 26;  // IN1 Relay Lampu (VCC -> VIN 5V, GND -> GND)

// ==================== KONFIGURASI SENSOR & INTERVAL ====================
#define DHT_TYPE DHT11
DHT dht(PIN_DHT, DHT_TYPE);

const unsigned long INTERVAL_LED_MS   = 1000; // Bergantian tiap 1 detik
const unsigned long INTERVAL_DHT_MS   = 2000; // Baca sensor tiap 2 detik
const unsigned long INTERVAL_RELAY_MS = 3000; // Toggle relay tiap 3 detik

// ==================== VARIABEL STATE & TIMER ====================
unsigned long waktuTerakhirLed   = 0;
unsigned long waktuTerakhirDht   = 0;
unsigned long waktuTerakhirRelay = 0;

uint8_t indeksLedAktif = 0;   // 0 = Hijau, 1 = Kuning, 2 = Merah
bool statusRelayNyala  = false;

// Fungsi bantu untuk mengendalikan relay sesuai tipe Active-LOW / Active-HIGH
void aturRelay(bool nyala) {
  statusRelayNyala = nyala;
  uint8_t levelPin = nyala ? LEVEL_RELAY_ON : LEVEL_RELAY_OFF;
  digitalWrite(PIN_RELAY, levelPin);
}

// Fungsi bantu untuk menyalakan satu LED secara bergantian
void perbaruiSiklusLed(uint8_t indeks) {
  digitalWrite(PIN_LED_HIJAU,  (indeks == 0) ? HIGH : LOW);
  digitalWrite(PIN_LED_KUNING, (indeks == 1) ? HIGH : LOW);
  digitalWrite(PIN_LED_MERAH,  (indeks == 2) ? HIGH : LOW);

  const char* namaLed[] = {"HIJAU (GPIO18)", "KUNING (GPIO19)", "MERAH (GPIO21)"};
  Serial.printf("[LED]   Aktif: %s\n", namaLed[indeks]);
}

void setup() {
  // PENTING: Tulis level OFF ke register output sebelum pinMode agar relay tidak menyala sesaat saat boot
  digitalWrite(PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_RELAY, OUTPUT);

  // Inisialisasi pin ketiga LED sebagai OUTPUT dan pastikan mati di awal
  pinMode(PIN_LED_HIJAU, OUTPUT);
  pinMode(PIN_LED_KUNING, OUTPUT);
  pinMode(PIN_LED_MERAH, OUTPUT);
  digitalWrite(PIN_LED_HIJAU, LOW);
  digitalWrite(PIN_LED_KUNING, LOW);
  digitalWrite(PIN_LED_MERAH, LOW);

  // Inisialisasi komunikasi Serial dan sensor DHT11
  Serial.begin(115200);
  delay(500);
  dht.begin();

  Serial.println();
  Serial.println("======================================================");
  Serial.println("  AURA - UJI FUNGSI HARDWARE ESP32 (TAHAP 1)          ");
  Serial.println("======================================================");
  Serial.printf("Konfigurasi Relay : %s (ON=%s, OFF=%s)\n",
                RELAY_ACTIVE_LOW ? "Active-LOW" : "Active-HIGH",
                RELAY_ACTIVE_LOW ? "LOW" : "HIGH",
                RELAY_ACTIVE_LOW ? "HIGH" : "LOW");
  Serial.println("Status Awal Relay : OFF (Lampu Mati)");
  Serial.println("------------------------------------------------------");

  // Nyalakan LED pertama (Hijau) dan catat waktu awal
  unsigned long sekarang = millis();
  waktuTerakhirLed   = sekarang;
  waktuTerakhirDht   = sekarang;
  waktuTerakhirRelay = sekarang;

  perbaruiSiklusLed(indeksLedAktif);
}

void loop() {
  unsigned long sekarang = millis();

  // 1. Uji LED Hijau -> Kuning -> Merah bergantian setiap 1 detik
  if (sekarang - waktuTerakhirLed >= INTERVAL_LED_MS) {
    waktuTerakhirLed = sekarang;
    indeksLedAktif = (indeksLedAktif + 1) % 3;
    perbaruiSiklusLed(indeksLedAktif);
  }

  // 2. Uji pembacaan DHT11 setiap 2 detik
  if (sekarang - waktuTerakhirDht >= INTERVAL_DHT_MS) {
    waktuTerakhirDht = sekarang;

    float kelembapan = dht.readHumidity();
    float suhu       = dht.readTemperature(); // Dalam satuan Celcius

    // Validasi pembacaan sensor (tangani NaN jika komunikasi one-wire gagal)
    if (isnan(kelembapan) || isnan(suhu)) {
      Serial.println("[DHT11] ERROR: Pembacaan gagal (NaN)! Periksa koneksi GPIO4, 3V3, dan GND.");
    } else {
      float heatIndex = dht.computeHeatIndex(suhu, kelembapan, false);
      Serial.printf("[DHT11] Suhu: %.1f C | Kelembapan: %.1f %% | Heat Index: %.1f C\n",
                    suhu, kelembapan, heatIndex);
    }
  }

  // 3. Uji Relay Lampu ON 3 detik dan OFF 3 detik
  if (sekarang - waktuTerakhirRelay >= INTERVAL_RELAY_MS) {
    waktuTerakhirRelay = sekarang;

    aturRelay(!statusRelayNyala);
    uint8_t levelAktual = statusRelayNyala ? LEVEL_RELAY_ON : LEVEL_RELAY_OFF;

    Serial.printf("[RELAY] Lampu: %-3s (GPIO26 = %s)\n",
                  statusRelayNyala ? "ON" : "OFF",
                  (levelAktual == LOW) ? "LOW" : "HIGH");
  }
}
