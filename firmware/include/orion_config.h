#pragma once
// Compile-time configuration for ORION ESP32 fire controller.
// Wiring: relay module IN <- GPIO26. Relay module VCC <- ESP32 5V (USB), GND common.
// Motor power (3S LiPo -> fuse -> switch -> E-stop NC -> relay NO -> motors) is isolated from logic.

#ifndef ORION_FW_VERSION
#define ORION_FW_VERSION "1.0.0"
#endif
#define RELAY_PIN 26
// Set to 1 for active-HIGH trigger modules, 0 for active-LOW opto modules.
// Verify your module with a multimeter BEFORE connecting motors.
#ifndef RELAY_ACTIVE_LEVEL
#define RELAY_ACTIVE_LEVEL 1
#endif
#define STATUS_LED_PIN 2
#define STATUS_LED_ENABLED 1

// Safety timing (milliseconds)
#define FIRE_PULSE_MS 600        // relay ON time per FIRE: ~spin-up + short gravity-fed burst
#define FIRE_COOLDOWN_MS 700     // minimum time after relay OFF before next FIRE
#define HOST_WATCHDOG_MS 1500    // relay OFF + disarm if no valid command for this long
#define MAX_PULSE_HARD_LIMIT_MS 2000  // absolute compile-time safety limit
#define SERIAL_BAUD 115200
#define RX_LINE_MAX 96
