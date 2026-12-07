#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_ADXL345_U.h>
#include "MAX30100_PulseOximeter.h"

#define SDA_PIN 21
#define SCL_PIN 22

// Wi-Fi details
const char* ssid = "OPPO K12x 5G";
const char* password = "padma@25";

// Web server
WebServer server(80);

// OLED display - SH1106
U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(
  U8G2_R0, U8X8_PIN_NONE, SCL_PIN, SDA_PIN
);

// Sensors
PulseOximeter pox;
Adafruit_ADXL345_Unified accel =
  Adafruit_ADXL345_Unified(12345);

// Sensor status
bool max30100Ready = false;
bool accelReady = false;

// Sensor readings
float bpm = 0;
float spo2 = 0;

float x = 0;
float y = 0;
float z = 0;

// Timing
unsigned long lastRead = 0;
unsigned long lastOLED = 0;
unsigned long lastSerial = 0;

// Web dashboard
const char webpage[] PROGMEM = R"rawliteral(
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>BODYVERSE</title>

<style>
body {
  font-family: Arial, sans-serif;
  background: #101827;
  color: white;
  text-align: center;
  padding: 20px;
}

h1 {
  color: #42d9c8;
  font-size: 32px;
}

.container {
  display: grid;
  grid-template-columns: repeat(auto-fit,minmax(140px,1fr));
  gap: 15px;
  max-width: 650px;
  margin: auto;
}

.card {
  background: #1e293b;
  padding: 20px;
  border-radius: 14px;
}

.value {
  font-size: 30px;
  color: #42d9c8;
  margin: 12px;
}

#status {
  background: #1e293b;
  padding: 18px;
  margin: 20px auto;
  max-width: 610px;
  border-radius: 12px;
}

</style>
</head>

<body>

<h1>BODYVERSE</h1>
<p>Smart Health Monitoring System</p>

<div class="container">

<div class="card">
<h3>Heart Rate</h3>
<div class="value" id="bpm">--</div>
BPM
</div>

<div class="card">
<h3>SpO2</h3>
<div class="value" id="spo2">--</div>
%
</div>

<div class="card">
<h3>Movement X</h3>
<div class="value" id="x">--</div>
m/s²
</div>

<div class="card">
<h3>Movement Y</h3>
<div class="value" id="y">--</div>
m/s²
</div>

<div class="card">
<h3>Movement Z</h3>
<div class="value" id="z">--</div>
m/s²
</div>

</div>

<div id="status">
<h3>Health Monitoring Status</h3>
<p id="alert">Waiting for sensor readings...</p>
</div>

<script>

async function updateData() {

  try {

    const response = await fetch('/data');
    const data = await response.json();

    document.getElementById('bpm').textContent =
      data.bpm > 0 ? data.bpm.toFixed(0) : '--';

    document.getElementById('spo2').textContent =
      data.spo2 > 0 ? data.spo2 : '--';

    document.getElementById('x').textContent =
      data.x.toFixed(1);

    document.getElementById('y').textContent =
      data.y.toFixed(1);

    document.getElementById('z').textContent =
      data.z.toFixed(1);

    document.getElementById('alert').textContent =
      data.status;

  } catch(error) {

    document.getElementById('alert').textContent =
      'Connection lost. Check ESP32 Wi-Fi.';

  }
}

setInterval(updateData, 1000);
updateData();

</script>

</body>
</html>
)rawliteral";

// Health status for demonstration
String getStatus() {

  if (!max30100Ready) {
    return "MAX30100 sensor unavailable";
  }

  if (spo2 > 0 && spo2 < 95) {
    return "Low SpO2 reading - Please check";
  }

  if (bpm > 0 && (bpm < 60 || bpm > 100)) {
    return "Heart rate outside demo range";
  }

  if (bpm <= 0 || spo2 <= 0) {
    return "Waiting for valid readings";
  }

  return "Monitoring readings";
}

// OLED display
void updateOLED() {

  oled.clearBuffer();
  oled.setFont(u8g2_font_6x12_tf);

  oled.drawStr(0, 11, "BODYVERSE MONITOR");

  oled.setCursor(0, 25);
  oled.print("Heart Rate: ");

  if (max30100Ready && bpm > 0) {
    oled.print(bpm, 0);
    oled.print(" BPM");
  } else {
    oled.print("--");
  }

  oled.setCursor(0, 38);
  oled.print("SpO2: ");

  if (max30100Ready && spo2 > 0) {
    oled.print(spo2, 0);
    oled.print("%");
  } else {
    oled.print("--");
  }

  oled.setCursor(0, 51);
  oled.print("X:");
  oled.print(x, 1);

  oled.print(" Y:");
  oled.print(y, 1);

  oled.setCursor(0, 63);
  oled.print("Z:");
  oled.print(z, 1);

  oled.sendBuffer();
}

// Send sensor data to browser
void sendData() {

  String status = getStatus();

  String json = "{";

  json += "\"bpm\":" + String(bpm, 1) + ",";
  json += "\"spo2\":" + String(spo2, 0) + ",";
  json += "\"x\":" + String(x, 2) + ",";
  json += "\"y\":" + String(y, 2) + ",";
  json += "\"z\":" + String(z, 2) + ",";
  json += "\"status\":\"" + status + "\"";

  json += "}";

  server.send(200, "application/json", json);
}

void setup() {

  Serial.begin(115200);

  Wire.begin(SDA_PIN, SCL_PIN);

  // Initialize OLED
  oled.setI2CAddress(0x3C * 2);
  oled.begin();

  oled.clearBuffer();
  oled.setFont(u8g2_font_6x12_tf);
  oled.drawStr(10, 30, "BODYVERSE STARTING");
  oled.sendBuffer();

  Serial.println("BODYVERSE starting...");

  // Initialize MAX30100
  Serial.println("Checking MAX30100...");

  max30100Ready = pox.begin();

  if (max30100Ready) {

    pox.setIRLedCurrent(MAX30100_LED_CURR_7_6MA);

    Serial.println("MAX30100 initialized!");

  } else {

    Serial.println("MAX30100 initialization failed!");

  }

  // Initialize ADXL345
  Serial.println("Checking ADXL345...");

  accelReady = accel.begin();

  if (accelReady) {

    accel.setRange(ADXL345_RANGE_16_G);

    Serial.println("ADXL345 initialized!");

  } else {

    Serial.println("ADXL345 initialization failed!");

  }

  // Connect Wi-Fi
  Serial.println("Connecting to Wi-Fi...");

  WiFi.begin(ssid, password);

  while (WiFi.status() != WL_CONNECTED) {

    if (max30100Ready) {
      pox.update();
    }

    delay(10);

  }

  Serial.println("Wi-Fi connected!");

  Serial.print("Open browser: http://");
  Serial.println(WiFi.localIP());

  // Start web server
  server.on("/", []() {
    server.send_P(200, "text/html", webpage);
  });

  server.on("/data", sendData);

  server.begin();

  Serial.println("BODYVERSE server started!");

  updateOLED();

}

void loop() {

  // MAX30100 must be updated continuously
  if (max30100Ready) {
    pox.update();
  }

  // Handle browser requests
  server.handleClient();

  // Read sensors every 500 ms
  if (millis() - lastRead >= 500) {

    lastRead = millis();

    if (max30100Ready) {

      bpm = pox.getHeartRate();
      spo2 = pox.getSpO2();

    }

    if (accelReady) {

      sensors_event_t event;

      accel.getEvent(&event);

      x = event.acceleration.x;
      y = event.acceleration.y;
      z = event.acceleration.z;

    }

  }

  // Update OLED every 500 ms
  if (millis() - lastOLED >= 500) {

    lastOLED = millis();

    updateOLED();

  }

  // Serial Monitor readings every second
  if (millis() - lastSerial >= 1000) {

    lastSerial = millis();

    Serial.print("Heart Rate: ");
    Serial.print(bpm);
    Serial.println(" BPM");

    Serial.print("SpO2: ");
    Serial.print(spo2);
    Serial.println(" %");

    Serial.print("Status: ");
    Serial.println(getStatus());

  }

}