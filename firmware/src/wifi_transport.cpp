#include "transport_interface.h"

#ifdef ARDUINO
#include <Arduino.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <time.h>

#include "config.h"

namespace {
class WifiHttpTransport final : public TelemetryTransport {
 public:
  void begin() {
    WiFi.mode(WIFI_STA);
    WiFi.begin(FIRMWARE_WIFI_SSID, FIRMWARE_WIFI_PASSWORD);
    lastReconnectMs_ = millis();
  }

  void maintain(uint64_t uptimeMs) override {
    const bool connected = WiFi.status() == WL_CONNECTED;
    if (connected != previouslyConnected_) {
#if FIRMWARE_DEBUG_LOGS
      Serial.printf("{\"event\":\"wifi_state\",\"connected\":%s}\n",
                    connected ? "true" : "false");
#endif
      previouslyConnected_ = connected;
    }
    if (WiFi.status() != WL_CONNECTED &&
        uptimeMs - lastReconnectMs_ >= FIRMWARE_WIFI_RECONNECT_INTERVAL_MS) {
      WiFi.disconnect();
      WiFi.begin(FIRMWARE_WIFI_SSID, FIRMWARE_WIFI_PASSWORD);
      lastReconnectMs_ = uptimeMs;
    }
    if (connected && !clockSynchronized_) {
      time_t current;
      time(&current);
      clockSynchronized_ = current >= 1704067200;
    }
    if (connected && !clockSynchronized_ &&
        (!ntpRequested_ ||
         uptimeMs - lastNtpAttemptMs_ >= FIRMWARE_NTP_RETRY_INTERVAL_MS)) {
      configTime(0, 0, "pool.ntp.org", "time.cloudflare.com");
      lastNtpAttemptMs_ = uptimeMs;
      ntpRequested_ = true;
#if FIRMWARE_DEBUG_LOGS
      Serial.println("{\"event\":\"ntp_sync_requested\"}");
#endif
    }
  }

  bool isClockSynchronized() const override { return clockSynchronized_; }

  std::string utcTimestamp() const override {
    if (!clockSynchronized_) {
      return {};
    }
    time_t current;
    time(&current);
    if (current < 1704067200) {
      return {};
    }
    struct tm utc {};
    gmtime_r(&current, &utc);
    char timestamp[25];
    strftime(timestamp, sizeof(timestamp), "%Y-%m-%dT%H:%M:%SZ", &utc);
    return timestamp;
  }

  TransportResult send(const std::string& payload) override {
    if (WiFi.status() != WL_CONNECTED) {
      return {TransportOutcome::ConnectionFailure, 0, "wifi disconnected"};
    }
    const char* scheme = FIRMWARE_USE_HTTPS ? "https" : "http";
    char url[192];
    const int written = snprintf(url, sizeof(url), "%s://%s:%d%s", scheme,
                                 FIRMWARE_BACKEND_HOST, FIRMWARE_BACKEND_PORT,
                                 FIRMWARE_TELEMETRY_ENDPOINT);
    if (written <= 0 || static_cast<size_t>(written) >= sizeof(url)) {
      return {TransportOutcome::ConnectionFailure, 0, "URL too long"};
    }
    HTTPClient http;
    http.setTimeout(FIRMWARE_HTTP_TIMEOUT_MS);
    if (!http.begin(url)) {
      return {TransportOutcome::ConnectionFailure, 0, "HTTP begin failed"};
    }
    http.addHeader("Content-Type", "application/json");
    const int statusCode = http.POST(String(payload.c_str()));
    const String response = statusCode > 0 ? http.getString() : String();
    http.end();
    if (statusCode >= 200 && statusCode < 300 &&
        response.indexOf("accepted") >= 0) {
      return {TransportOutcome::Accepted, statusCode, "accepted"};
    }
    if (statusCode >= 400 && statusCode < 500) {
      return {TransportOutcome::ValidationRejected, statusCode,
              response.substring(0, 160).c_str()};
    }
    if (statusCode >= 500) {
      return {TransportOutcome::TemporaryFailure, statusCode,
              "backend unavailable"};
    }
    return {TransportOutcome::ConnectionFailure, statusCode,
            "request failed"};
  }

 private:
  uint64_t lastReconnectMs_ = 0;
  uint64_t lastNtpAttemptMs_ = 0;
  bool clockSynchronized_ = false;
  bool ntpRequested_ = false;
  bool previouslyConnected_ = false;
};
}  // namespace

TelemetryTransport& wifiTransport() {
  static WifiHttpTransport transport;
  return transport;
}

void beginWifiTransport() {
  static_cast<WifiHttpTransport&>(wifiTransport()).begin();
}
#endif
