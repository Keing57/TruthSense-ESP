#include <Arduino.h>

#define SENSOR_PIN 4
const int WINDOW_SIZE = 20;

int readings[WINDOW_SIZE] = {0};
int readIndex = 0;
long total = 0;
int average = 0;
int baseline = 0;
unsigned long lastSampleTime = 0;
const unsigned long SAMPLE_INTERVAL = 50;

int readOptimizedADC(int pin) {
  int sum = 0;
  for (int i = 0; i < 4; i++) {
    sum += analogRead(pin);
    delayMicroseconds(50);
  }
  return sum >> 2;
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  analogSetPinAttenuation(SENSOR_PIN, ADC_11db);

  unsigned long startTime = millis();
  unsigned long count = 0;
  unsigned long sum = 0;
  while (millis() - startTime < 5000) {
    sum += readOptimizedADC(SENSOR_PIN);
    count++;
    delay(10);
  }
  if (count > 0) {
    baseline = sum / count;
  }
  for (int i = 0; i < WINDOW_SIZE; i++) {
    readings[i] = baseline;
    total += baseline;
  }
}

void loop() {
  unsigned long currentMillis = millis();
  if (currentMillis - lastSampleTime >= SAMPLE_INTERVAL) {
    lastSampleTime = currentMillis;

    int rawValue = readOptimizedADC(SENSOR_PIN);
    total = total - readings[readIndex];
    readings[readIndex] = rawValue;
    total = total + readings[readIndex];
    readIndex = (readIndex + 1) % WINDOW_SIZE;
    average = total / WINDOW_SIZE;

    Serial.print("{\"raw\": ");
    Serial.print(rawValue);
    Serial.print(", \"filtered\": ");
    Serial.print(average);
    Serial.print(", \"baseline\": ");
    Serial.print(baseline);
    Serial.println("}");
  }
}
