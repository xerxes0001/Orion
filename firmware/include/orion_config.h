#pragma once
// Compile-time configuration for ORION ESP32 fire controller.
// Wiring: relay module IN <- GPIO26. Relay module VCC <- ESP32 5V (USB), GND common.
// Motor power (3S LiPo -> fuse -> switch -> E-stop NC -> relay NO -> motors) is switched
// separately from logic/servo power; logic, servo, buck and battery grounds share one star point.

#ifndef ORION_FW_VERSION
#define ORION_FW_VERSION "1.1.0"
#endif
#define RELAY_PIN 26
// Set to 1 for active-HIGH trigger modules, 0 for active-LOW opto modules.
// Verify your module with a multimeter BEFORE connecting motors.
#ifndef RELAY_ACTIVE_LEVEL
#define RELAY_ACTIVE_LEVEL 1
#endif
#define STATUS_LED_PIN 2
#define STATUS_LED_ENABLED 1

// Pan/tilt hobby PWM servos (2 x MG996R, 4.8-6.6 V, powered from 5 V buck).
#define SERVO_PAN_PIN 18
#define SERVO_TILT_PIN 19
#define SERVO_PWM_FREQ_HZ 50
#define SERVO_PWM_RES_BITS 16
#define SERVO_PULSE_MIN_US 500
#define SERVO_PULSE_CENTER_US 1500
#define SERVO_PULSE_MAX_US 2500
#define SERVO_US_PER_DEG (2000.0f / 180.0f)
#define SERVO_PAN_MIN_DEG -70.0f
#define SERVO_PAN_MAX_DEG 70.0f
#define SERVO_TILT_MIN_DEG -12.0f
#define SERVO_TILT_MAX_DEG 20.0f
#define SERVO_PAN_TRIM_US 0.0f
#define SERVO_TILT_TRIM_US 0.0f

// Safety timing (milliseconds)
#define FIRE_PULSE_MS 600        // relay ON time per FIRE: ~spin-up + short gravity-fed burst
#define FIRE_COOLDOWN_MS 700     // minimum time after relay OFF before next FIRE
#define HOST_WATCHDOG_MS 1500    // relay OFF + disarm if no valid command for this long
#define MAX_PULSE_HARD_LIMIT_MS 2000  // absolute compile-time safety limit
#define SERIAL_BAUD 115200
#define RX_LINE_MAX 96
