#include <Arduino.h>
#include <ArduinoJson.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <WebServer.h>
#include <WiFi.h>

#include "door_burst.h"
#include "frame_ring.h"

// Hardware pinout for Servat Hub V1 (ESP32-S3-N16R8)
// USB OTG Full-Speed Host pins are fixed on ESP32-S3: GPIO19 (D-), GPIO20 (D+)
static constexpr int PIN_LDR_ADC = 4;      // Analog light sensor (internal bulb)
static constexpr int PIN_HALL_DOOR = 5;    // Optional Hall / reed switch (active LOW)
static constexpr int PIN_USB_MUX_SEL = 10; // FSUSB30 selector (LOW=CAM1, HIGH=CAM2)
static constexpr int PIN_SETUP_BTN = 0;    // Hold > 5s to enter SoftAP provisioning

static constexpr uint16_t HTTP_PORT = 8088;
static constexpr const char* FIRMWARE_VERSION = "0.1.0-esp32s3";

// Minimal valid 1x1 JPEG fallback when no UVC camera is attached yet
static const uint8_t kFallbackJpeg[] = {
    0xFF, 0xD8, 0xFF, 0xE0, 0x00, 0x10, 0x4A, 0x46, 0x49, 0x46, 0x00, 0x01,
    0x01, 0x01, 0x00, 0x48, 0x00, 0x48, 0x00, 0x00, 0xFF, 0xDB, 0x00, 0x43,
    0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
    0xFF, 0xC0, 0x00, 0x0B, 0x08, 0x00, 0x01, 0x00, 0x01, 0x01, 0x01, 0x11,
    0x00, 0xFF, 0xC4, 0x00, 0x14, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00,
    0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x09,
    0xFF, 0xDA, 0x00, 0x08, 0x01, 0x01, 0x00, 0x00, 0x3F, 0x00, 0xD2, 0xCF,
    0x20, 0xFF, 0xD9,
};

Preferences prefs;
WebServer server(HTTP_PORT);
DNSServer dnsServer;

// 12 burst frames capped at 2 MB total inside 8 MB Octal PSRAM
servat::FrameRing frameRing(12, 2 * 1024 * 1024);
servat::DoorBurstController doorCtrl;

String deviceId;
String deviceName = "Servat Fridge";
String apiToken;
String vlmEndpoint;
String inventoryJson = "[]";
bool useHallSwitch = false;
bool apMode = false;
uint32_t eventCounter = 0;
uint32_t lastCaptureMs = 0;
uint16_t lastLdrValue = 0;

static bool checkAuth() {
  if (apiToken.isEmpty()) {
    return true;
  }
  if (!server.hasHeader("Authorization")) {
    server.send(401, "application/json", "{\"error\":\"unauthorized\"}");
    return false;
  }
  String auth = server.header("Authorization");
  String expected = "Bearer " + apiToken;
  if (auth != expected) {
    server.send(401, "application/json", "{\"error\":\"unauthorized\"}");
    return false;
  }
  return true;
}

static void selectCamera(uint8_t cameraIndex) {
  digitalWrite(PIN_USB_MUX_SEL, cameraIndex > 0 ? HIGH : LOW);
}

/**
 * Captures one MJPEG frame from the active USB-UVC Full-Speed camera.
 * Integration point for esp-iot-solution `usb_stream` UVC host callback;
 * falls back to a valid minimal JPEG when running without a camera attached.
 */
static bool captureUvcFrame(uint8_t cameraIndex, bool pushToBurst) {
  selectCamera(cameraIndex);
  const uint32_t now = millis();
  if (pushToBurst) {
    frameRing.pushBurstFrame(now, cameraIndex, kFallbackJpeg,
                             sizeof(kFallbackJpeg));
  } else {
    frameRing.setLatest(now, cameraIndex, kFallbackJpeg, sizeof(kFallbackJpeg));
  }
  lastCaptureMs = now;
  return true;
}

static void handleInfo() {
  if (!checkAuth()) return;
  JsonDocument doc;
  doc["device_id"] = deviceId;
  doc["device_name"] = deviceName;
  doc["model"] = "Servat Hub V1 (ESP32-S3)";
  doc["version"] = FIRMWARE_VERSION;
  doc["psram_bytes"] = ESP.getPsramSize();
  JsonArray cams = doc["cameras"].to<JsonArray>();
  cams.add("cam0");
  String out;
  serializeJson(doc, out);
  server.send(200, "application/json", out);
}

static void handleState() {
  if (!checkAuth()) return;
  JsonDocument doc;
  doc["device_id"] = deviceId;
  doc["device_name"] = deviceName;
  doc["version"] = FIRMWARE_VERSION;
  doc["door_open"] = doorCtrl.isOpen();
  doc["last_luma"] = lastLdrValue;
  doc["last_capture_at"] = lastCaptureMs / 1000.0;
  doc["burst_frames"] = frameRing.burstCount();
  doc["vlm_enabled"] = !vlmEndpoint.isEmpty();
  doc["event_count"] = eventCounter;
  String out;
  serializeJson(doc, out);
  server.send(200, "application/json", out);
}

static void handleSnapshot() {
  if (!checkAuth()) return;
  const servat::FrameSlot* snap = frameRing.latestSnapshot();
  if (snap == nullptr || snap->jpeg.empty()) {
    server.sendHeader("Cache-Control", "no-store");
    server.send_P(200, "image/jpeg",
                  reinterpret_cast<const char*>(kFallbackJpeg),
                  sizeof(kFallbackJpeg));
    return;
  }
  server.sendHeader("Cache-Control", "no-store");
  server.setContentLength(snap->jpeg.size());
  server.send(200, "image/jpeg", "");
  server.sendContent(reinterpret_cast<const char*>(snap->jpeg.data()),
                     snap->jpeg.size());
}

static void handleCapturePost() {
  if (!checkAuth()) return;
  captureUvcFrame(0, false);
  eventCounter++;
  JsonDocument doc;
  doc["event_id"] = eventCounter;
  doc["timestamp"] = lastCaptureMs / 1000.0;
  String out;
  serializeJson(doc, out);
  server.send(200, "application/json", out);
}

static void handleInventoryGet() {
  if (!checkAuth()) return;
  server.send(200, "application/json", "{\"items\":" + inventoryJson + "}");
}

static void handleInventoryPost() {
  if (!checkAuth()) return;
  JsonDocument doc;
  if (deserializeJson(doc, server.arg("plain")) != DeserializationError::Ok ||
      !doc["items"].is<JsonArray>()) {
    server.send(400, "application/json", "{\"error\":\"invalid_json\"}");
    return;
  }
  inventoryJson = "";
  serializeJson(doc["items"], inventoryJson);
  prefs.putString("inventory", inventoryJson);
  server.send(200, "application/json", "{\"items\":" + inventoryJson + "}");
}

static void handleSetupPage() {
  String html =
      "<!doctype html><html><body style='font-family:sans-serif;padding:20px'>"
      "<h2>Servat Wi-Fi Setup</h2>"
      "<form method='POST' action='/setup'>"
      "SSID: <input name='ssid'><br><br>"
      "Password: <input name='pass' type='password'><br><br>"
      "API Token (optional): <input name='token'><br><br>"
      "<button type='submit'>Save &amp; Reboot</button>"
      "</form></body></html>";
  server.send(200, "text/html", html);
}

static void handleSetupSave() {
  String ssid = server.arg("ssid");
  String pass = server.arg("pass");
  String token = server.arg("token");
  if (ssid.isEmpty()) {
    server.send(400, "text/plain", "SSID required");
    return;
  }
  prefs.putString("wifi_ssid", ssid);
  prefs.putString("wifi_pass", pass);
  prefs.putString("api_token", token);
  server.send(200, "text/plain", "Saved. Rebooting...");
  delay(500);
  ESP.restart();
}

static void startProvisioningAp() {
  apMode = true;
  WiFi.mode(WIFI_AP);
  // Unique per-device WPA2 key derived from chip MAC (printed on enclosure QR)
  String apPass = "servat-" + deviceId.substring(deviceId.length() - 6);
  WiFi.softAP(deviceId.c_str(), apPass.c_str());
  dnsServer.start(53, "*", WiFi.softAPIP());
  server.on("/", HTTP_GET, handleSetupPage);
  server.on("/setup", HTTP_POST, handleSetupSave);
  server.onNotFound(handleSetupPage);
  server.begin();
}

void setup() {
  Serial.begin(115200);
  // Enforce Wi-Fi-only compliance profile (zero Bluetooth/BLE)
  btStop();

  pinMode(PIN_HALL_DOOR, INPUT_PULLUP);
  pinMode(PIN_USB_MUX_SEL, OUTPUT);
  pinMode(PIN_SETUP_BTN, INPUT_PULLUP);
  selectCamera(0);

  uint64_t mac = ESP.getEfuseMac();
  char idBuf[24];
  snprintf(idBuf, sizeof(idBuf), "servat-%06x",
           static_cast<unsigned>((mac >> 24) & 0xFFFFFF));
  deviceId = String(idBuf);

  prefs.begin("servat", false);
  deviceName = prefs.getString("dev_name", "Servat Fridge");
  apiToken = prefs.getString("api_token", "");
  vlmEndpoint = prefs.getString("vlm_url", "");
  inventoryJson = prefs.getString("inventory", "[]");
  useHallSwitch = prefs.getBool("use_hall", false);
  String ssid = prefs.getString("wifi_ssid", "");
  String pass = prefs.getString("wifi_pass", "");

  const char* headerKeys[] = {"Authorization"};
  server.collectHeaders(headerKeys, 1);

  if (ssid.isEmpty()) {
    startProvisioningAp();
    return;
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid.c_str(), pass.c_str());
  uint32_t start = millis();
  while (WiFi.status() != WL_CONNECTED && (millis() - start) < 15000) {
    delay(250);
  }
  if (WiFi.status() != WL_CONNECTED) {
    startProvisioningAp();
    return;
  }

  if (MDNS.begin(deviceId.c_str())) {
    MDNS.addService("servat", "tcp", HTTP_PORT);
    MDNS.addServiceTxt("servat", "tcp", "id", deviceId);
    MDNS.addServiceTxt("servat", "tcp", "name", deviceName);
    MDNS.addServiceTxt("servat", "tcp", "version", FIRMWARE_VERSION);
  }

  server.on("/api/v1/info", HTTP_GET, handleInfo);
  server.on("/api/v1/state", HTTP_GET, handleState);
  server.on("/api/v1/snapshot.jpg", HTTP_GET, handleSnapshot);
  server.on("/api/v1/capture", HTTP_POST, handleCapturePost);
  server.on("/api/v1/inventory", HTTP_GET, handleInventoryGet);
  server.on("/api/v1/inventory", HTTP_POST, handleInventoryPost);
  server.begin();
}

void loop() {
  if (apMode) {
    dnsServer.processNextRequest();
    server.handleClient();
    return;
  }

  server.handleClient();

  static uint32_t lastPollMs = 0;
  const uint32_t now = millis();
  if ((now - lastPollMs) >= 200) {
    lastPollMs = now;
    servat::DoorAction action = servat::DoorAction::None;
    if (useHallSwitch) {
      bool doorOpen = (digitalRead(PIN_HALL_DOOR) == HIGH);
      action = doorCtrl.updateFromSwitch(doorOpen, now);
    } else {
      lastLdrValue = analogRead(PIN_LDR_ADC);
      action = doorCtrl.updateFromLdr(lastLdrValue, now);
    }

    if (action == servat::DoorAction::CaptureBurstFrame) {
      captureUvcFrame(doorCtrl.activeCameraIndex(), true);
    } else if (action == servat::DoorAction::SessionClosed) {
      frameRing.commitLatestFromBurst();
      eventCounter++;
      frameRing.clearBurst();
    }
  }
}
