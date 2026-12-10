
#include <WiFi.h>
#include <HTTPClient.h>
#include <stdio.h>
#include <freertos/FreeRTOS.h>
#include <freertos/queue.h>

// ======================================
// WIFI CONFIGURATION
// ======================================

const char* WIFI_SSID = "OPPO_09B92D_2.4G";
const char* WIFI_PASSWORD = "Y3ppn6HN";

// ======================================
// COMPUTER / FLASK CONFIGURATION
// ======================================

// Replace with your computer's IPv4 address.
// Example: http://192.168.1.100:5000/api/telemetry

const char* SERVER_URL =
  "http://192.168.0.103:5000/api/telemetry";

// Must match API_KEY in your .env and Apps Script.
const char* API_KEY = "momin_prison_alarm_2026_secure_key";

const char* DEVICE_ID = "PRISON_CELL_ESP32_01";

// ======================================
// HARDWARE
// ======================================

const int IR_PIN = 26;
const int BUZZER_PIN = 25;

const int BUZZER_FREQUENCY = 1000;

// ======================================
// TIMING
// ======================================

const unsigned long WIFI_RETRY_INTERVAL = 30000;
const unsigned long HEARTBEAT_INTERVAL = 30000;
const unsigned long DEBOUNCE_INTERVAL = 80;

// ======================================
// STATE VARIABLES
// ======================================

bool detected = false;
bool lastRawDetected = false;
bool startupSent = false;

unsigned long lastWiFiAttempt = 0;
unsigned long lastHeartbeat = 0;
unsigned long lastSensorChange = 0;

// Network requests run in their own task so a slow server cannot hold
// the sensor loop or keep the buzzer on after the area is clear.
struct TelemetryJob {
  bool detectedState;
  char eventName[16];
};

QueueHandle_t telemetryQueue = nullptr;

// ======================================
// WIFI CONNECTION
// ======================================

void connectWiFi() {
  Serial.println("Connecting to Wi-Fi...");

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  lastWiFiAttempt = millis();
}

// ======================================
// SEND DATA TO FLASK
// ======================================

void sendTelemetry(bool detectedState, const char* eventName) {

  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("Telemetry deferred: Wi-Fi disconnected.");
    return;
  }

  HTTPClient http;
  WiFiClient client;
  http.setTimeout(5000);

  const String sensorState = detectedState ? "LOW" : "HIGH";

  String payload = "{";
  payload += "\"api_key\":\"" + String(API_KEY) + "\",";
  payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
  payload += "\"detected\":";
  payload += detectedState ? "true," : "false,";
  payload += "\"buzzer_active\":";
  payload += detectedState ? "true," : "false,";
  payload += "\"sensor_state\":\"" + sensorState + "\",";
  payload += "\"event\":\"" + String(eventName) + "\",";
  payload += "\"rssi\":" + String(WiFi.RSSI());
  payload += "}";

  if (!http.begin(client, SERVER_URL)) {
    Serial.println("Could not start backend request.");
    return;
  }

  http.addHeader("Content-Type", "application/json");
  const int responseCode = http.POST(payload);
  Serial.printf("Event %s: HTTP %d\n", eventName, responseCode);
  http.end();
}

void queueTelemetry(const char* eventName) {
  if (telemetryQueue == nullptr) {
    Serial.println("Telemetry queue is unavailable.");
    return;
  }

  TelemetryJob job{};
  job.detectedState = detected;
  snprintf(job.eventName, sizeof(job.eventName), "%s", eventName);

  if (xQueueSend(telemetryQueue, &job, 0) != pdTRUE) {
    Serial.println("Telemetry queue is full; event was not queued.");
  }
}

void telemetryWorker(void* parameter) {
  TelemetryJob job;
  for (;;) {
    if (xQueueReceive(telemetryQueue, &job, portMAX_DELAY) == pdTRUE) {
      while (WiFi.status() != WL_CONNECTED) {
        vTaskDelay(pdMS_TO_TICKS(250));
      }
      sendTelemetry(job.detectedState, job.eventName);
    }
  }
}

// ======================================
// SENSOR AND BUZZER
// ======================================

void updateSensor() {

  bool rawDetected = digitalRead(IR_PIN) == LOW;

  if (rawDetected != lastRawDetected) {
    lastRawDetected = rawDetected;
    lastSensorChange = millis();
  }

  if (
    millis() - lastSensorChange >= DEBOUNCE_INTERVAL &&
    detected != lastRawDetected
  ) {

    detected = lastRawDetected;

    if (detected) {
      Serial.println("OBJECT DETECTED");

      tone(BUZZER_PIN, BUZZER_FREQUENCY);

      queueTelemetry("detection");

    } else {
      Serial.println("AREA CLEAR");

      noTone(BUZZER_PIN);

      queueTelemetry("clear");
    }
  }
}

// ======================================
// SETUP
// ======================================

void setup() {

  Serial.begin(115200);

  pinMode(IR_PIN, INPUT);
  pinMode(BUZZER_PIN, OUTPUT);

  noTone(BUZZER_PIN);

  Serial.println();
  Serial.println("PRISON CELL ALARM");
  Serial.println("Starting system...");

  detected = digitalRead(IR_PIN) == LOW;
  lastRawDetected = detected;
  if (detected) tone(BUZZER_PIN, BUZZER_FREQUENCY);
  else noTone(BUZZER_PIN);

  telemetryQueue = xQueueCreate(10, sizeof(TelemetryJob));
  if (telemetryQueue == nullptr ||
      xTaskCreatePinnedToCore(telemetryWorker, "telemetry", 8192,
                              nullptr, 1, nullptr, 0) != pdPASS) {
    Serial.println("Could not start telemetry worker.");
  }

  connectWiFi();
}

// ======================================
// MAIN LOOP
// ======================================

void loop() {

  updateSensor();

  if (WiFi.status() != WL_CONNECTED) {

    if (
      millis() - lastWiFiAttempt >= WIFI_RETRY_INTERVAL
    ) {
      Serial.println("Reconnecting to Wi-Fi...");
      connectWiFi();
    }

    return;
  }

  if (!startupSent) {

    Serial.println("System online and armed.");

    queueTelemetry("startup");

    startupSent = true;
    lastHeartbeat = millis();
  }

  if (
    millis() - lastHeartbeat >= HEARTBEAT_INTERVAL
  ) {

    queueTelemetry("heartbeat");
    lastHeartbeat = millis();
  }

  delay(10);
}

