/**
 * AURA (Adaptive User-Voted Room Atmosphere) - SIC Batch 8 Stage 3
 * Milestone M1: Uji Fungsi Hardware (firmware/hw_test/hw_test.ino)
 *
 * Menguji seluruh komponen pada ESP32 DevKit V1 secara non-blocking (millis):
 * - Sensor DHT11 (GPIO4)       : Baca suhu & kelembapan tiap 2 detik (dengan penanda NaN)
 * - 3x Indikator LED           : Hijau (GPIO18), Kuning (GPIO19), Merah (GPIO21) bergantian tiap 1 detik
 * - Relay CH1 Kipas (GPIO26)   : Siklus ON 5 detik / OFF 5 detik (aman dari glitch saat boot)
 *
 * Pin UART2 (GPIO16 RX, GPIO17 TX) sudah dicadangkan untuk menerima label okupansi
 * dari ESP32-CAM di M7, tetapi belum dipakai di sketch ini.
 *
 * Kipas memakai sumber daya terpisah lewat kontak COM-NO relay, bukan dari pin ESP32.
 * Lihat docs/m1_wiring.md untuk tabel wiring dan checklist keselamatan.
 */

#include <Arduino.h>
#include <DHT.h>
#include <driver/gpio.h>  // gpio_set_level: tulis level relay sebelum pinMode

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
const uint8_t PIN_RELAY      = 26;  // IN1 Relay CH1 -> Kipas (VCC relay -> VIN 5V, GND -> GND)

// Dicadangkan untuk M7 (UART2 dari ESP32-CAM), belum dipakai di sketch uji ini
const uint8_t PIN_UART_CAM_RX = 16; // RX2 ESP32 <- TX ESP32-CAM
const uint8_t PIN_UART_CAM_TX = 17; // TX2 ESP32 -> RX ESP32-CAM (opsional)

// ==================== KONFIGURASI SENSOR & INTERVAL ====================
#define DHT_TYPE DHT11
DHT dht(PIN_DHT, DHT_TYPE);

const unsigned long INTERVAL_LED_MS   = 1000; // LED bergantian tiap 1 detik
const unsigned long INTERVAL_DHT_MS   = 2000; // DHT11 tidak boleh dibaca lebih cepat dari 1 detik
const unsigned long INTERVAL_RELAY_MS = 5000; // Toggle relay kipas tiap 5 detik

// ==================== VARIABEL STATE & TIMER ====================
unsigned long waktuTerakhirLed   = 0;
unsigned long waktuTerakhirDht   = 0;
unsigned long waktuTerakhirRelay = 0;

uint8_t indeksLedAktif = 0;   // 0 = Hijau, 1 = Kuning, 2 = Merah
bool statusKipasNyala  = false;
uint32_t jumlahGagalBeruntun = 0; // Hitung NaN berturut-turut untuk diagnosis wiring

// Fungsi bantu untuk mengendalikan relay kipas sesuai tipe Active-LOW / Active-HIGH
void aturKipas(bool nyala) {
  statusKipasNyala = nyala;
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
  // PENTING: Relay OFF sejak awal. Di core ESP32 3.x, digitalWrite sebelum pinMode diabaikan
  // (pin keluar LOW = relay ON), jadi level OFF ditulis langsung ke register output
  // lewat gpio_set_level, lalu pinMode, lalu digitalWrite lagi sebagai pengaman.
  gpio_set_level((gpio_num_t)PIN_RELAY, LEVEL_RELAY_OFF);
  pinMode(PIN_RELAY, OUTPUT);
  digitalWrite(PIN_RELAY, LEVEL_RELAY_OFF);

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
  Serial.println("  AURA - UJI FUNGSI HARDWARE ESP32 (M1)               ");
  Serial.println("======================================================");
  Serial.printf("Pin map : DHT11=GPIO%u | LED H/K/M=GPIO%u/%u/%u | Relay kipas=GPIO%u\n",
                PIN_DHT, PIN_LED_HIJAU, PIN_LED_KUNING, PIN_LED_MERAH, PIN_RELAY);
  Serial.printf("UART CAM (dicadangkan, M7) : RX=GPIO%u, TX=GPIO%u\n",
                PIN_UART_CAM_RX, PIN_UART_CAM_TX);
  Serial.printf("Konfigurasi Relay : %s (ON=%s, OFF=%s)\n",
                RELAY_ACTIVE_LOW ? "Active-LOW" : "Active-HIGH",
                RELAY_ACTIVE_LOW ? "LOW" : "HIGH",
                RELAY_ACTIVE_LOW ? "HIGH" : "LOW");
  Serial.println("Status Awal Relay : OFF (Kipas Mati)");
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

    // Tandai pembacaan gagal (NaN) jika komunikasi one-wire gagal
    if (isnan(kelembapan) || isnan(suhu)) {
      jumlahGagalBeruntun++;
      Serial.printf("[DHT11] ERROR: Pembacaan gagal (NaN), %lu kali beruntun. Periksa GPIO4, 3V3, dan GND.\n",
                    (unsigned long)jumlahGagalBeruntun);
    } else {
      jumlahGagalBeruntun = 0;
      float heatIndex = dht.computeHeatIndex(suhu, kelembapan, false);
      Serial.printf("[DHT11] Suhu: %.1f C | Kelembapan: %.1f %% | Heat Index: %.1f C\n",
                    suhu, kelembapan, heatIndex);
    }
  }

  // 3. Uji relay kipas ON 5 detik dan OFF 5 detik
  if (sekarang - waktuTerakhirRelay >= INTERVAL_RELAY_MS) {
    waktuTerakhirRelay = sekarang;

    aturKipas(!statusKipasNyala);
    uint8_t levelAktual = statusKipasNyala ? LEVEL_RELAY_ON : LEVEL_RELAY_OFF;

    Serial.printf("[RELAY] Kipas: %-3s (GPIO26 = %s)\n",
                  statusKipasNyala ? "ON" : "OFF",
                  (levelAktual == LOW) ? "LOW" : "HIGH");
  }
}
