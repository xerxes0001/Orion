// Host-side unit test for relay_fsm.h (g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm)
#include "relay_fsm.h"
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
  printf("relay_fsm host tests passed (fire_count=%u)\n", (unsigned)f.fireCount());
  return 0;
}
