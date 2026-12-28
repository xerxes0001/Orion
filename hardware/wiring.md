# ORION wiring, power and pin reference

> **Status:** design reference, not a tested harness. Verify polarity, relay trigger level, fuse ratings and servo voltage on the bench before connecting the motors. Keep the battery disconnected while soldering.

## 1. Power architecture

```
3S LiPo (11.1 V nominal, 9.0-12.6 V)
  XT60 + -> 7.5 A main fuse -> master rocker switch -> 12 V_SW node
                                                   |
                    +------------------------------+-----------------------------+
                    |                                                            |
            3 A fuse -> Bus adapter DC IN                                E-stop NC (latching)
                    |                                                            |
              STS3215 pan (ID 1) -> STS3215 tilt (ID 2)              Relay COM (dry contact)
              (daisy-chain bus; verify 12 V variant)                          |
                                                                       Relay NO
                                                                             |
                                                      +----------------------+-------------------+
                                                      |                                          |
                                          M1 top 130: red + / black -              M2 bottom 130: black + / red -
                                          (opposite connection gives             (mirrored flywheels; both spin
                                           counter-rotation)                      inward at the nip)
                                                      |                                          |
                                                      +----------------------+-------------------+
                                                                             |
Battery - (XT60 -) ----------------------------------------------------------+------ GND return bus
```

- **Relay switches the high side** of both 130 motors in parallel. Contacts must be rated for the motor current; a 10 A DC-rated relay/contact is the minimum planning assumption. The 7.5 A main fuse protects the harness and relay contact; do not rely on the 130 motors' stall current as a fuse.
- **Relay module coil/logic is a separate 5 V circuit** powered from the ESP32 5 V pin (USB). ESP32 GND and relay module GND are common. The relay dry contact (COM/NO) is isolated from the coil; do **not** connect the 3S LiPo positive to ESP32 5V/3V3/GPIO.
- **E-stop is hardwired NC in series with the motor positive path**. It physically interrupts motor power even if the ESP32 is hung, unplugged or firmware misbehaves. The ESP32 cannot sense the E-stop state (no sense wire is included); treat the relay status as "commanded", not proof that the motors are spinning. Twist and release only when clear.
- **Motor direction:** the two 130 motors are wired with opposite polarity relative to each other so identical motors counter-rotate when mounted mirrored on the sled. Test with the flywheels removed or the motors loose first; swap one motor's two leads if the wheels spin the wrong way. The wheel pair must draw a BB **into** the barrel (toward +Y), not eject it backwards.
- **Servo bus:** 12 V STS3215 servos (verify the label; if your units are 6-8.4 V variants, add a DC-DC converter set to the servo rating before the bus adapter DC input). The USB bus adapter's USB cable goes to the laptop for logic/data; its DC terminal takes the fused 12 V servo branch. Never power servos from the ESP32 5 V pin.
- **USB ports:** laptop has two USB connections: (1) USB-to-bus servo adapter, (2) ESP32 DevKit (fire controller). Webcam is a third USB device (or share a powered hub). Use `/dev/ttyUSB*` or `COMx` as appropriate; configure in `software/orion/config.py` or a JSON config.
- **LiPo alarm:** plug into the 3S balance lead; mount where visible. Alarm threshold 3.5 V/cell recommended. Remove battery for storage/charging. Charge on a non-flammable surface, never unattended.

## 2. ESP32 pin and interface table

| ESP32 pin | Direction | Connects to | Notes |
|---|---|---|---|
| GPIO26 | Output | Relay module `IN` | Active level selected by `RELAY_ACTIVE_LEVEL` in `firmware/include/orion_config.h` (default `1` = active HIGH). Verify module before connecting motor power. |
| GPIO2 | Output | On-board status LED | Off = disarmed, solid = armed, fast blink = relay ON (firmware `STATUS_LED_ENABLED`). |
| 5V | Power out | Relay module `VCC` | From USB 5 V; relay coil ~70 mA. Use a powered USB hub if the laptop port is weak. |
| GND | Ground | Relay module `GND` | Common with ESP32 only; isolated from 3S LiPo power by relay contacts. |
| USB | Data/power | Laptop USB | CDC serial 115200 8N1, newline-terminated JSON-line responses. |

Relay module terminal labels vary. Typical opto-isolated module: `VCC`, `GND`, `IN` on logic header; `COM`, `NO`, `NC` screw terminals on the relay. Use **COM** and **NO** (normally open). Leave `NC` unused. If your module has a `HIGH/LOW` trigger jumper, set it to match `RELAY_ACTIVE_LEVEL` and verify with a multimeter before connecting the 12 V motor path.

## 3. Bus servo wiring and IDs

| Device | Bus ID | Wiring |
|---|---|---|
| Pan servo (inside central tower) | 1 | Daisy-chain 3-pin bus from adapter to pan servo to tilt servo. Verify adapter pin order (VCC/GND/DATA). |
| Tilt servo (right yoke pocket) | 2 | Same bus, last servo in chain. |

- Default bus baud: **1,000,000 bps** (`ServoConfig.baudrate`); verify with vendor tool and change config if your servos ship at another baud.
- STS3215 registers assumed by `software/orion/protocol.py`: Torque Enable `40`, Goal Position `42` (2 bytes LE), Present Position `56` (2 bytes LE), 0–4095 maps 0–360°. Confirm against your exact servo manual before enabling torque.
- Software limits: pan **−120°…+120°** (no slip ring — do not rotate past cable wrap limits), tilt **−12°…+20°**.
- Calibrate zero positions: hold barrel forward/level, run `PYTHONPATH=software python3 -m orion calibrate --servo-port /dev/ttyUSB0 --out orion_calibration.json` (requires `pyserial` and hardware), merge the saved `servos.pan_zero_ticks` / `tilt_zero_ticks` into config. Check pan/tilt sign with small commands and `--arm` omitted.

## 4. Electrical/current planning table (estimates — measure before finalizing)

| Rail / branch | Estimated draw | Protection / source | Notes |
|---|---|---|---|
| 3S LiPo main | Motor surge up to relay/fuse rating | 7.5 A main fuse, >=10 A switch | 2200 mAh 25C pack can source far more than wiring; fuse is mandatory. |
| Servo branch | ~0.1–2 A typical, peaks higher on stall | 3 A fuse -> bus adapter DC IN | 2× STS3215 moving a light printed turret. Never stall servos against hard stops. |
| 130 motor branch | No-load ~0.2–0.4 A each; loaded ~0.5–1.5 A each; stall several A each | E-stop NC -> relay COM/NO -> parallel motors | Both motors switch together; pulse 600 ms limits heating. Measure actual current with wheels loaded. |
| ESP32 5 V / relay coil | ESP32 ~80–250 mA; relay coil ~70 mA | Laptop USB 5 V | Keep motor 12 V entirely separate from this rail. |
| Webcam | ~100–300 mA | Laptop USB | Use powered hub if ports brown out. |

## 5. Safety interlocks and failure behavior

1. **Hardware E-stop** opens the motor positive path; it is independent of firmware and software.
2. **Relay default OFF:** ESP32 drives relay inactive at boot; `FIRE` only works after `ARM` and requires fresh host heartbeat.
3. **Host watchdog:** if no valid serial command for 1.5 s, firmware cuts the relay and disarms.
4. **Firmware pulse/cooldown:** relay ON for 600 ms per `FIRE`, then 700 ms cooldown (compile-time defaults); software adds a 1.5 s firing interval.
5. **Software disarmed default:** laptop `run` requires explicit `--arm`; tracking without `--arm` never calls `FIRE`.
6. **Loss of vision/lock/heartbeat/servo bus:** software clears lock and calls `STOP`/disarms on communication failure.
7. **Limitations:** no current sensor, no motor tachometer, no E-stop feedback, no physical trigger. A welded relay contact or shorted switch can keep motors running; keep the battery reachable or use the main switch/E-stop and never leave the turret armed unattended.
