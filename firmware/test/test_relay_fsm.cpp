// Host-side unit test for relay_fsm.h and servo_pwm.h:
// g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm
#include "relay_fsm.h"
#include "servo_pwm.h"
#include <cassert>
#include <cstdio>

int main() {
  RelayConfig cfg; cfg.pulse_ms = 600; cfg.cooldown_ms = 700; cfg.watchdog_ms = 1500;
  RelayFsm f(cfg);
  f.begin(1000);
  assert(!f.armed() && !f.relayOn());
  assert(!f.fire(1000));                 // cannot fire while disarmed
  assert(f.arm(1000)); assert(f.armed());
  assert(f.fire(1100)); assert(f.relayOn());
  assert(!f.fire(1150));                 // busy during pulse
  f.update(1700);                        // pulse ended (600 ms)
  assert(!f.relayOn());
  assert(!f.fire(1701));                 // still in cooldown (700 ms from 1700)
  assert(f.fire(2400)); assert(f.relayOn());
  f.update(3000); assert(!f.relayOn());
  // heartbeat timeout cuts relay and disarms
  assert(f.heartbeat(3000));
  assert(f.fire(3701)); assert(f.relayOn());
  f.update(4500);                        // 1500 ms since last heartbeat -> watchdog trip
  assert(!f.relayOn()); assert(!f.armed());
  // re-arm with fresh heartbeat, then timeout during relay on
  assert(f.arm(4600)); assert(f.fire(5300)); assert(f.relayOn());
  f.update(6101); assert(!f.relayOn()); assert(!f.armed());
  // STOP cuts immediately and disarms
  f.heartbeat(7000); assert(f.arm(7000));
  assert(f.fire(7800)); assert(f.relayOn());
  f.stop(7900); assert(!f.relayOn() && !f.armed());
  assert(!f.fire(8500));

  // PWM servo mapping: MG996R 500..2500 us for 180 deg class, 0 at 1500 us.
  ServoLimits lim;
  lim.pan_min = -70.0f; lim.pan_max = 70.0f;
  lim.tilt_min = -12.0f; lim.tilt_max = 20.0f;
  lim.pulse_min_us = 500.0f; lim.pulse_center_us = 1500.0f; lim.pulse_max_us = 2500.0f;
  lim.us_per_deg = 2000.0f / 180.0f;
  lim.pan_trim_us = 0.0f; lim.tilt_trim_us = 0.0f;
  ServoPulse z = servosFromAngles(0.0f, 0.0f, lim);
  assert(z.valid && z.pan_us == 1500 && z.tilt_us == 1500);
  ServoPulse p = servosFromAngles(70.0f, 20.0f, lim);
  assert(p.valid && p.pan_us == 2278 && p.tilt_us == 1722);
  p = servosFromAngles(-70.0f, -12.0f, lim);
  assert(p.valid && p.pan_us == 722 && p.tilt_us == 1367);
  p = servosFromAngles(71.0f, 0.0f, lim);
  assert(!p.valid);
  p = servosFromAngles(0.0f, 21.0f, lim);
  assert(!p.valid);
  p = servosFromAngles(0.0f, 0.0f, lim);
  assert(servoPulseToDuty(p.pan_us, 50, 16) == 4915);
  p = servosFromAngles(90.0f, 0.0f, lim);
  assert(!p.valid);  // 90 deg outside configured pan range
  lim.pan_max = 89.0f;
  p = servosFromAngles(89.0f, 0.0f, lim);
  assert(p.valid && p.pan_us == 2489);

  printf("relay_fsm + servo_pwm host tests passed (fire_count=%u)\n", (unsigned)f.fireCount());
  return 0;
}
