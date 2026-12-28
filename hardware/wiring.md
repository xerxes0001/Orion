# ORION wiring, power and pin reference

> **Status:** design reference, not a tested harness. Verify polarity, relay trigger level, fuse ratings and the buck output voltage with a multimeter before connecting the servos or motors. Keep the battery disconnected while soldering.

## 1. Power architecture

```
3S LiPo (11.1 V nominal, 9.0-12.6 V)
  XT60 + -> 7.5 A main fuse -> master rocker switch -> 12 V_SW node
                                                   |
                 +---------------------------------+-------------------------------+
                 |                                                                 |
          3 A fuse -> 5 V 5 A buck/UBEC                                  E-stop NC (latching)
                 |   (set/verify 5.0 V before connecting)                         |
                 +5V_SERVO -> MG996R pan VCC                                      Relay COM (dry contact)
                 +5V_SERVO -> MG996R tilt VCC                                          |
                 buck GND ---> common ground star point (see below)                 Relay NO
                                                                                       |
                                                                  +--------------------+--------------------+
                                                                  |                                         |
                                                     M1 top 130: red + / black -                M2 bottom 130: black + / red -
                                                     (opposite connection gives                (mirrored flywheels; both spin
                                                      counter-rotation)                        inward at the nip)
                                                                  |                                         |
                                                                  +--------------------+--------------------+
                                                                                       |
Battery - (XT60 -) ---- heavy motor return ---- common ground star point ---- ESP32 GND / relay GND / buck GND
```

- **Relay switches the high side** of both 130 motors in parallel. Contacts must be 10 A DC rated minimum. The 7.5 A main fuse protects the harness and relay contact; do not rely on motor stall current as a fuse.
- **5 V servo rail:** the 3S pack feeds a fused 12 V branch into a **5 V 5 A buck converter/UBEC**; its output powers only the two MG996R VCC pins. Adjust the buck to **5.0 V and measure it before connecting servos**. Never connect servo VCC to the ESP32 5V or 3V3 pin, and never feed raw 3S voltage to the servos.
- **Common ground is required:** ESP32 GPIO18/19 PWM signals need a shared reference with the servos. The buck input/output grounds are common, so **battery negative, buck GND, ESP32 GND, relay module GND and both servo GND leads are all tied together** at one star point. Run the heavy motor negative return directly to the battery-side star point and keep logic/servo ground wires separate from motor current. This means the 3S battery and laptop USB ground are no longer isolated; never reverse battery polarity or connect 12 V to any ESP32/servo signal pin.
- **Relay module coil/logic** stays powered from the ESP32 5 V pin (USB). The relay dry contact remains in the motor positive path; do not connect the 3S positive to ESP32 5V/3V3/GPIO.
- **E-stop is hardwired NC in series with motor positive**, upstream of relay COM. It cuts firing motor power even if the ESP32 is hung or firmware fails, but it does **not** cut servo power (the turret may keep aiming until `STOP`/disarm). The ESP32 cannot sense E-stop state; relay status is "commanded", not proof motors are spinning. Twist and release only when clear.
- **Motor direction:** wire the two 130 motors with opposite polarity so identical motors counter-rotate when mirrored on the sled. Test with flywheels removed or motors loose first; the pair must draw a BB **into** the barrel (toward +Y), not eject it backwards.
- **USB connections:** one ESP32 DevKit USB cable carries both relay/fire and servo commands (115200 8N1). The webcam is a second USB device; use a powered hub if the laptop ports brown out. There is no USB servo adapter.
- **LiPo alarm:** plug into the 3S balance lead and mount visible; set 3.5 V/cell warning. Remove battery for storage/charging; charge on a non-flammable surface, never unattended.

## 2. ESP32 pin and interface table

| ESP32 pin | Direction | Connects to | Notes |
|---|---|---|---|
| GPIO26 | Output | Relay module `IN` | Active level selected by `RELAY_ACTIVE_LEVEL` in `firmware/include/orion_config.h` (default `1` = active HIGH). Verify module before connecting motor power. |
| GPIO18 | Output | Pan MG996R signal (orange/yellow) | 50 Hz PWM, 500–2500 µs, 16-bit LEDC; 0° = 1500 µs, limits −70°…+70°. |
| GPIO19 | Output | Tilt MG996R signal (orange/yellow) | 50 Hz PWM, 500–2500 µs, 16-bit LEDC; 0° = 1500 µs, limits −12°…+20°. |
| GPIO2 | Output | On-board status LED | Off = disarmed, solid = armed, fast blink = relay ON (firmware `STATUS_LED_ENABLED`). |
| 5V | Power out | Relay module `VCC` | From USB 5 V; relay coil ~70 mA. Use a powered USB hub if the laptop port is weak. |
| GND | Ground | Relay `GND`, buck `GND`, both servo GND | Common star ground with battery negative; see Section 1. |
| USB | Data/power | Laptop USB | CDC serial 115200 8N1, newline-terminated ASCII/JSON-line protocol. |

Relay module terminal labels vary. Typical opto-isolated module: `VCC`, `GND`, `IN` on logic header; `COM`, `NO`, `NC` screw terminals. Use **COM** and **NO** (normally open); leave `NC` unused. Match the module trigger jumper to `RELAY_ACTIVE_LEVEL` and verify with a multimeter before connecting the 12 V motor path.

## 3. Servo wiring and mechanical centring

| Servo | Cable | Wiring |
|---|---|---|
| Pan MG996R (upright through bracket, base top) | 3-pin: brown/black = GND, red = VCC, orange/yellow = signal | VCC → buck +5 V; GND → common GND; signal → GPIO18. Route wire through bracket notch; cable exits near bottom. |
| Tilt MG996R (right yoke, shaft toward cradle) | same | VCC → buck +5 V; GND → common GND; signal → GPIO19. Insert from outer +X side, ears on internal plate; cap covers outer face. |

- **PWM mapping:** 50 Hz (20 ms period), 500–2500 µs nominal 180° class range, centre 1500 µs. Firmware maps 0° to 1500 µs with `2000/180 µs/deg` (so ±90° reaches 2500/500 µs). Both MG996R servos draw stall current ~1.4 A each (TowerPro official); the 5 V 5 A buck and 3 A 12 V input fuse cover this with margin. Never stall servos against hard stops.
- **Software limits:** pan **−70°…+70°** (140° sweep; conservative margin inside official ~159° usable rotation and avoids cable wrap), tilt **−12°…+20°**. Firmware rejects out-of-range `SERVO` commands with `pan_out_of_range` / `tilt_out_of_range`; software clamps to the same limits. No slip ring is fitted.
- **Calibration (mechanical):** MG996R has **no position feedback**. Power the ESP32/servos disarmed and run `PYTHONPATH=software python3 -m orion calibrate --fire-port /dev/ttyUSB0 --out orion_calibration.json`: it sends `STOP`, then `SERVO 0.00 0.00` (1500 µs centre). With the barrel pointing forward and cradle level, fit both servo horns/spline at that centred pose and fasten the horn screws. Then test small pan/tilt moves with `--arm` omitted and fix direction signs (`pan_sign`/`tilt_sign`) in JSON config if reversed. Optional trim offsets (`SERVO_PAN_TRIM_US`, `SERVO_TILT_TRIM_US` in `orion_config.h`) adjust the mechanical centre in hardware; reflash after changing.

## 4. Electrical/current planning table (estimates — measure before finalizing)

| Rail / branch | Estimated draw | Protection / source | Notes |
|---|---|---|---|
| 3S LiPo main | Motor surge up to relay/fuse rating | 7.5 A main fuse, ≥10 A switch | 2200 mAh 25C pack can source far more than wiring; fuse is mandatory. |
| 5 V servo branch | 2× MG996R moving: ~0.5–1.5 A typical, up to ~2.8 A if both stalled (official 1.4 A each) | 3 A fuse (12 V side) -> 5 V 5 A buck -> servo VCC | Buck input current at 12 V is roughly 1/2.2 of output current; 3 A input fuse ≈ 30 W+ capacity. Keep buck output set to 5.0 V. |
| 130 motor branch | No-load ~0.2–0.4 A each; loaded ~0.5–1.5 A each; stall several A each | E-stop NC -> relay COM/NO -> parallel motors | Both motors switch together; 600 ms pulse limits heating. Measure actual current with wheels loaded. |
| ESP32 5 V / relay coil | ESP32 ~80–250 mA; relay coil ~70 mA | Laptop USB 5 V | Keep motor 12 V and servo 5 V entirely separate from this rail. |
| Webcam | ~100–300 mA | Laptop USB | Use powered hub if ports brown out. |

## 5. Safety interlocks and failure behavior

1. **Hardware E-stop** opens the motor positive path; independent of firmware/software. Does not remove servo holding power.
2. **Relay default OFF:** ESP32 drives relay inactive at boot; `FIRE` only works after `ARM` and fresh host heartbeat.
3. **Host watchdog:** if no valid serial command for 1.5 s, firmware cuts the relay and disarms. **Servos stay energised at their last commanded PWM position** (analog servos have no safe torque-off), so do not treat watchdog as a full motion stop; press E-stop/master switch if the turret is unsafe.
4. **Firmware pulse/cooldown:** relay ON 600 ms per `FIRE`, then 700 ms cooldown (compile-time defaults); software adds a 1.5 s firing interval.
5. **Software disarmed default:** laptop `run` requires explicit `--arm`; tracking without `--arm` never calls `FIRE`.
6. **Loss of vision/lock/heartbeat/servo link:** software clears lock and calls `STOP`/disarms on communication failure; servo commands stop being updated.
7. **Limitations:** no current sensor, no motor tachometer, no E-stop feedback, no physical trigger, no servo position feedback. A welded relay contact or shorted switch can keep motors running; keep the battery reachable via main switch/E-stop and never leave the turret armed unattended.
