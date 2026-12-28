#pragma once
// Pure C++ helpers for ORION pan/tilt PWM servo mapping (host-testable).
#include <stdint.h>

struct ServoLimits {
  float pan_min;
  float pan_max;
  float tilt_min;
  float tilt_max;
  float pulse_min_us;
  float pulse_center_us;
  float pulse_max_us;
  float us_per_deg;
  float pan_trim_us;
  float tilt_trim_us;
};

struct ServoPulse {
  bool valid;
  uint16_t pan_us;
  uint16_t tilt_us;
  const char* error;
};

inline bool servoFinite(float x) {
  return (x == x) && x <= 3.4e38f && x >= -3.4e38f;
}

inline ServoPulse servosFromAngles(float pan_deg, float tilt_deg, const ServoLimits& lim) {
  ServoPulse out;
  out.valid = false;
  out.pan_us = 0;
  out.tilt_us = 0;
  out.error = "";
  if (!servoFinite(pan_deg) || !servoFinite(tilt_deg)) {
    out.error = "bad_numbers";
    return out;
  }
  if (pan_deg < lim.pan_min || pan_deg > lim.pan_max) {
    out.error = "pan_out_of_range";
    return out;
  }
  if (tilt_deg < lim.tilt_min || tilt_deg > lim.tilt_max) {
    out.error = "tilt_out_of_range";
    return out;
  }
  float pan_us = lim.pulse_center_us + pan_deg * lim.us_per_deg + lim.pan_trim_us;
  float tilt_us = lim.pulse_center_us + tilt_deg * lim.us_per_deg + lim.tilt_trim_us;
  if (pan_us < lim.pulse_min_us || pan_us > lim.pulse_max_us ||
      tilt_us < lim.pulse_min_us || tilt_us > lim.pulse_max_us) {
    out.error = "pulse_out_of_range";
    return out;
  }
  out.pan_us = (uint16_t)(pan_us + 0.5f);
  out.tilt_us = (uint16_t)(tilt_us + 0.5f);
  out.valid = true;
  return out;
}

inline uint32_t servoPulseToDuty(uint16_t pulse_us, uint32_t freq_hz, uint8_t res_bits) {
  uint32_t max_duty = (1UL << res_bits) - 1UL;
  uint32_t period_us = 1000000UL / freq_hz;
  uint32_t duty = (uint32_t)(((float)pulse_us * (float)max_duty) / (float)period_us + 0.5f);
  if (duty > max_duty) duty = max_duty;
  return duty;
}
