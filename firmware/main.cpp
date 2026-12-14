#include <Arduino.h>

#define SENSOR_PIN 4
#define LED_PIN 8

const int WINDOW_SIZE = 20;
const unsigned long SAMPLE_INTERVAL = 40;
const unsigned long CALIBRATION_DURATION = 3000;
const unsigned long CALIBRATION_SAMPLE_INTERVAL = 15;
const unsigned long CALIBRATION_REPORT_INTERVAL = 150;

int readings[WINDOW_SIZE] = {0};
int readIndex = 0;
long total = 0;
int average = 0;
int baseline = 0;

bool isCalibrating = false;
unsigned long calibrationStart = 0;
unsigned long lastCalSample = 0;
unsigned long lastCalReport = 0;
unsigned long calibrationSum = 0;
unsigned long calibrationCount = 0;
unsigned long lastSampleTime = 0;
String serialBuffer = "";

int readOptimizedADC(int pin) {
  long sum = 0;
  for (int i = 0; i < 16; i++) {
    sum += analogRead(pin);
    delayMicroseconds(40);
  }
  return (int)(sum >> 4);
}

void startCalibration() {
  isCalibrating = true;
  calibrationStart = millis();
  lastCalSample = 0;
  lastCalReport = 0;
  calibrationSum = 0;
  calibrationCount = 0;
  Serial.println("{\"status\": \"calibrating\", \"progress\": 0}");
}

void finishCalibration() {
  if (calibrationCount > 0) {
    baseline = (int)(calibrationSum / calibrationCount);
  }
  total = 0;
  readIndex = 0;
  for (int i = 0; i < WINDOW_SIZE; i++) {
    readings[i] = baseline;
    total += baseline;
  }
  average = baseline;
  isCalibrating = false;
  digitalWrite(LED_PIN, LOW);
  Serial.print("{\"status\": \"ready\", \"baseline\": ");
  Serial.print(baseline);
  Serial.println("}");
}

void handleSerialCommands() {
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      serialBuffer.trim();
      if (serialBuffer.length() > 0) {
        if (serialBuffer.equalsIgnoreCase("RECAL")) {
          startCalibration();
        } else if (serialBuffer.equalsIgnoreCase("PING")) {
          Serial.println("{\"status\": \"pong\"}");
        }
        serialBuffer = "";
      }
    } else {
      serialBuffer += c;
      if (serialBuffer.length() > 64) {
        serialBuffer = "";
      }
    }
  }
}

void setup() {
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, HIGH);
  Serial.begin(115200);
  delay(300);
  analogReadResolution(12);
  analogSetPinAttenuation(SENSOR_PIN, ADC_11db);
  startCalibration();
}

void loop() {
  handleSerialCommands();
  unsigned long currentMillis = millis();

  if (isCalibrating) {
    digitalWrite(LED_PIN, ((currentMillis / 150) % 2 == 0) ? LOW : HIGH);
    if (currentMillis - lastCalSample >= CALIBRATION_SAMPLE_INTERVAL) {
      lastCalSample = currentMillis;
      calibrationSum += readOptimizedADC(SENSOR_PIN);
      calibrationCount++;
    }
    unsigned long elapsed = currentMillis - calibrationStart;
    if (currentMillis - lastCalReport >= CALIBRATION_REPORT_INTERVAL) {
      lastCalReport = currentMillis;
      int progress = (int)((elapsed * 100UL) / CALIBRATION_DURATION);
      if (progress > 99) {
        progress = 99;
      }
      Serial.print("{\"status\": \"calibrating\", \"progress\": ");
      Serial.print(progress);
      Serial.println("}");
    }
    if (elapsed >= CALIBRATION_DURATION) {
      finishCalibration();
    }
    return;
  }

  if (currentMillis - lastSampleTime >= SAMPLE_INTERVAL) {
    lastSampleTime = currentMillis;

    int rawValue = readOptimizedADC(SENSOR_PIN);
    total = total - readings[readIndex];
    readings[readIndex] = rawValue;
    total = total + readings[readIndex];
    readIndex = (readIndex + 1) % WINDOW_SIZE;
    average = (int)(total / WINDOW_SIZE);

    Serial.print("{\"raw\": ");
    Serial.print(rawValue);
    Serial.print(", \"filtered\": ");
    Serial.print(average);
    Serial.print(", \"baseline\": ");
    Serial.print(baseline);
    Serial.println("}");
  }
}
