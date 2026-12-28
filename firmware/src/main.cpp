// ORION automated turret - ESP32 fire controller firmware.
// Listens on USB serial (115200 8N1) for newline-terminated ASCII commands:
//   HB | ARM | DISARM | FIRE | STOP | STATUS | PING | PULSE <ms>
// Every command receives one JSON line. The relay only turns on for FIRE when
// ARMED, outside cooldown, and the host watchdog is fresh.
#include <Arduino.h>
#include <stdlib.h>
#include <string.h>
#include "orion_config.h"
#include "relay_fsm.h"

static RelayConfig makeConfig() {
  RelayConfig c;
  c.pulse_ms = FIRE_PULSE_MS;
  c.cooldown_ms = FIRE_COOLDOWN_MS;
  c.watchdog_ms = HOST_WATCHDOG_MS;
  return c;
}

static RelayFsm fsm(makeConfig());
static char line_buf[RX_LINE_MAX];
static size_t line_len = 0;
static bool last_led = false;

static void setRelayHardware(bool on) {
#if RELAY_ACTIVE_LEVEL
  digitalWrite(RELAY_PIN, on ? HIGH : LOW);
#else
  digitalWrite(RELAY_PIN, on ? LOW : HIGH);
#endif
}

static const char* stateName() { return fsm.armed() ? "ARMED" : "DISARMED"; }

static void sendJson(bool ok, const char* cmd, const char* detail, uint32_t now) {
  char out[320];
  uint32_t cooldown_left = 0;
  if (!RelayFsm::timeReached(now, fsm.cooldownUntilMs())) {
    cooldown_left = fsm.cooldownUntilMs() - now;
  }
  uint32_t pulse_left = 0;
  if (fsm.relayOn() && !RelayFsm::timeReached(now, fsm.relayOffAtMs())) {
    pulse_left = fsm.relayOffAtMs() - now;
  }
  snprintf(out, sizeof(out),
           "{\"ok\":%s,\"cmd\":\"%s\",\"state\":\"%s\",\"relay\":%s,"
           "\"cooldown_ms\":%lu,\"pulse_left_ms\":%lu,\"fire_count\":%lu,"
           "\"pulse_ms\":%lu,\"watchdog_ok\":%s,\"uptime_ms\":%lu,"
           "\"fw\":\"%s\",\"detail\":\"%s\"}\n",
           ok ? "true" : "false", cmd, stateName(), fsm.relayOn() ? "true" : "false",
           (unsigned long)cooldown_left, (unsigned long)pulse_left,
           (unsigned long)fsm.fireCount(), (unsigned long)fsm.pulseMs(),
           fsm.watchdogFresh(now) ? "true" : "false", (unsigned long)now,
           ORION_FW_VERSION, detail);
  Serial.print(out);
}

static void handleCommand(char* line, uint32_t now) {
  // Trim leading/trailing whitespace
  while (*line == ' ' || *line == '\t') line++;
  char* end = line + strlen(line);
  while (end > line && (end[-1] == ' ' || end[-1] == '\t' || end[-1] == '\r' || end[-1] == '\n')) *--end = '\0';
  if (*line == '\0') return;

  // Split first token and optional argument
  char* arg = strchr(line, ' ');
  if (arg) { *arg = '\0'; arg++; while (*arg == ' ') arg++; }
  for (char* p = line; *p; ++p) { if (*p >= 'a' && *p <= 'z') *p = (char)(*p - 'a' + 'A'); }

  // Any syntactically valid command refreshes the host watchdog.
  if (strcmp(line, "HB") == 0) {
    fsm.heartbeat(now);
    sendJson(true, "HB", "heartbeat", now);
  } else if (strcmp(line, "PING") == 0) {
    fsm.heartbeat(now);
    sendJson(true, "PING", "pong", now);
  } else if (strcmp(line, "STATUS") == 0) {
    fsm.heartbeat(now);
    sendJson(true, "STATUS", "status", now);
  } else if (strcmp(line, "ARM") == 0) {
    bool ok = fsm.arm(now);
    sendJson(ok, "ARM", ok ? "armed" : "watchdog_timeout", now);
  } else if (strcmp(line, "DISARM") == 0) {
    fsm.disarm(now);
    fsm.heartbeat(now);
    sendJson(true, "DISARM", "disarmed", now);
  } else if (strcmp(line, "STOP") == 0) {
    fsm.stop(now);
    fsm.heartbeat(now);
    sendJson(true, "STOP", "stopped_disarmed", now);
  } else if (strcmp(line, "FIRE") == 0) {
    bool was_armed = fsm.armed();
    bool ok = fsm.fire(now);
    if (ok) {
      fsm.heartbeat(now);
      sendJson(true, "FIRE", "relay_on", now);
    } else if (!was_armed) {
      sendJson(false, "FIRE", "not_armed", now);
    } else if (fsm.relayOn()) {
      sendJson(false, "FIRE", "busy_relay_on", now);
    } else {
      sendJson(false, "FIRE", "cooldown_or_watchdog", now);
    }
  } else if (strcmp(line, "PULSE") == 0) {
    if (arg && *arg) {
      long ms = strtol(arg, NULL, 10);
      if (ms >= 250 && ms <= MAX_PULSE_HARD_LIMIT_MS) {
        fsm.setPulseMs((uint32_t)ms);
        fsm.heartbeat(now);
        sendJson(true, "PULSE", "pulse_updated", now);
      } else {
        char msg[48];
        snprintf(msg, sizeof(msg), "range_250_%d", MAX_PULSE_HARD_LIMIT_MS);
        sendJson(false, "PULSE", msg, now);
      }
    } else {
      sendJson(false, "PULSE", "missing_ms", now);
    }
  } else if (strcmp(line, "HELP") == 0) {
    fsm.heartbeat(now);
    sendJson(true, "HELP", "HB ARM DISARM FIRE STOP STATUS PING PULSE<ms>", now);
  } else {
    sendJson(false, "UNKNOWN", "unknown_command", now);
  }
}

void setup() {
#if RELAY_ACTIVE_LEVEL
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, LOW);
#else
  pinMode(RELAY_PIN, OUTPUT);
  digitalWrite(RELAY_PIN, HIGH);
#endif
  pinMode(STATUS_LED_PIN, OUTPUT);
  digitalWrite(STATUS_LED_PIN, LOW);
  Serial.begin(SERIAL_BAUD);
  uint32_t now = millis();
  fsm.begin(now);
  setRelayHardware(false);
  delay(50);
  Serial.print("\n{\"ok\":true,\"cmd\":\"BOOT\",\"state\":\"DISARMED\",\"relay\":false,\"fw\":\"");
  Serial.print(ORION_FW_VERSION);
  Serial.print("\"}\n");
}

void loop() {
  uint32_t now = millis();
  while (Serial.available() > 0) {
    int c = Serial.read();
    if (c < 0) break;
    if (c == '\n' || c == '\r') {
      if (line_len > 0) {
        line_buf[line_len] = '\0';
        handleCommand(line_buf, now);
        line_len = 0;
      }
    } else if (line_len < RX_LINE_MAX - 1) {
      line_buf[line_len++] = (char)c;
    } else {
      // Overlong line: discard and report error without executing.
      line_len = 0;
      sendJson(false, "LINE", "too_long", now);
    }
  }
  fsm.update(now);
  setRelayHardware(fsm.relayOn());
#if STATUS_LED_ENABLED
  // LED: off = disarmed, solid = armed, fast blink = relay on.
  bool led = false;
  if (fsm.relayOn()) led = ((now / 100) % 2) == 0;
  else led = fsm.armed();
  digitalWrite(STATUS_LED_PIN, led ? HIGH : LOW);
#endif
  delay(5);
}
