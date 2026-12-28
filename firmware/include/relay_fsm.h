#pragma once
// Pure C++ safety state machine for the ORION firing relay.
// Kept free of Arduino dependencies so it can be unit-tested on a host.
#include <stdint.h>

struct RelayConfig {
  uint32_t pulse_ms = 600;
  uint32_t cooldown_ms = 700;
  uint32_t watchdog_ms = 1500;
};

class RelayFsm {
 public:
  enum class ArmState : uint8_t { Disarmed = 0, Armed = 1 };

  explicit RelayFsm(const RelayConfig& cfg = RelayConfig()) : cfg_(cfg) {}

  void begin(uint32_t now) {
    initialized_ = true;
    armed_ = false;
    relay_on_ = false;
    last_heartbeat_ms_ = now;
    relay_off_at_ms_ = now;
    cooldown_until_ms_ = now;
    last_fire_ms_ = 0;
    fire_count_ = 0;
    pulse_ms_ = cfg_.pulse_ms;
  }

  // Refresh host watchdog; called for any valid host command.
  void heartbeat(uint32_t now) {
    if (!initialized_) begin(now);
    last_heartbeat_ms_ = now;
  }

  bool arm(uint32_t now) {
    if (!initialized_) begin(now);
    last_heartbeat_ms_ = now;
    update(now);
    if (!watchdogFresh(now)) return false;
    armed_ = true;
    return true;
  }

  void disarm(uint32_t now) {
    if (!initialized_) begin(now);
    armed_ = false;
    if (relay_on_) {
      relay_on_ = false;
      cooldown_until_ms_ = now + cfg_.cooldown_ms;
    }
  }

  // Emergency stop: relay off and disarm immediately.
  void stop(uint32_t now) { disarm(now); }

  bool fire(uint32_t now) {
    if (!initialized_) begin(now);
    update(now);
    if (!armed_ || relay_on_) return false;
    if (!watchdogFresh(now)) {
      armed_ = false;
      return false;
    }
    if (!timeReached(now, cooldown_until_ms_)) return false;
    relay_on_ = true;
    relay_off_at_ms_ = now + pulse_ms_;
    last_fire_ms_ = now;
    fire_count_++;
    return true;
  }

  // Call every loop; handles pulse end, cooldown and watchdog timeout.
  void update(uint32_t now) {
    if (!initialized_) begin(now);
    if (armed_ && !watchdogFresh(now)) {
      armed_ = false;
      if (relay_on_) {
        relay_on_ = false;
        cooldown_until_ms_ = now + cfg_.cooldown_ms;
      }
      return;
    }
    if (relay_on_ && timeReached(now, relay_off_at_ms_)) {
      relay_on_ = false;
      cooldown_until_ms_ = now + cfg_.cooldown_ms;
    }
  }

  void setPulseMs(uint32_t ms) {
    if (ms < 250) ms = 250;
    if (ms > 2000) ms = 2000;
    pulse_ms_ = ms;
  }

  bool initialized() const { return initialized_; }
  bool armed() const { return armed_; }
  bool relayOn() const { return relay_on_; }
  bool watchdogFresh(uint32_t now) const {
    return (uint32_t)(now - last_heartbeat_ms_) <= cfg_.watchdog_ms;
  }
  uint32_t lastFireMs() const { return last_fire_ms_; }
  uint32_t fireCount() const { return fire_count_; }
  uint32_t pulseMs() const { return pulse_ms_; }
  uint32_t relayOffAtMs() const { return relay_off_at_ms_; }
  uint32_t cooldownUntilMs() const { return cooldown_until_ms_; }
  const RelayConfig& config() const { return cfg_; }

  static bool timeReached(uint32_t now, uint32_t deadline) {
    return (int32_t)(now - deadline) >= 0;
  }

 private:
  RelayConfig cfg_;
  bool initialized_ = false;
  bool armed_ = false;
  bool relay_on_ = false;
  uint32_t last_heartbeat_ms_ = 0;
  uint32_t relay_off_at_ms_ = 0;
  uint32_t cooldown_until_ms_ = 0;
  uint32_t last_fire_ms_ = 0;
  uint32_t fire_count_ = 0;
  uint32_t pulse_ms_ = 600;
};
