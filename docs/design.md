# ORION — Design Overview

ORION is an original, from-scratch automated BB turret: a webcam on a laptop finds an orange target, a Python controller aims a printed pan/tilt turret through two **MG996R PWM servos driven directly by the ESP32**, and an ESP32 firmware controller fires two counter-rotating 130-size brushed DC motors through a single 5 V relay. It uses a gravity-fed 6 mm BB magazine, no AEG, no physical trigger and no feeder motor.

> **Verification status:** CAD geometry, collision sweeps, the BB feed path, the laptop software and the software-in-the-loop demo were verified in this environment. The ESP32 firmware was **not compiled** here (`platformio`/`g++` unavailable), no hardware was built, and no shot was live-fired. See `docs/testing_verification.md` for the exact evidence and open risks.

## 1. Requirements and constraints

| Requirement | Design response |
|---|---|
| Camera-guided autonomous target engagement | USB webcam → OpenCV orange-blob detector → PID tracker with lock dwell, search sweep and software safety gating |
| Two rotating DC motors launch yellow hard BBs (6 mm assumed) | 2 × 130-size 12 V brushed DC motors driving printed 26 mm counter-rotating flywheels; 5.4 mm dry nip gap = 0.6 mm squeeze on a 6 mm BB |
| Fully automatic, relay firing; no physical trigger | Single opto-isolated relay module switches both motors from ESP32 GPIO26; firmware/software are the only trigger |
| Gravity feed, no feeder motor | 7 × 7 mm vertical magazine + funnel (capacity estimate ~17 BBs), steep drop chute, 16 mm horizontal exit guide into the flywheel nip |
| Fit inside 300 × 300 × 300 mm | CAD envelope **240.0 × 201.16 × 288.17 mm** across the verified pan/tilt sweep |
| Hardware budget ≤ ₹7,000 | 19-line planning BOM totals **₹4,365** (estimates only; printing free in club lab, laptop excluded; shipping/tax not included) |
| No copied files, no README | All CAD, firmware, software, wiring and docs were newly authored for this repo; documentation lives under `docs/` and `hardware/` |

The servo drive uses 2 × TowerPro MG996R 180-class metal-gear PWM servos, a 5 V 5 A buck converter/UBEC, and direct ESP32 LEDC PWM on GPIO18 (pan) and GPIO19 (tilt), with no separate USB servo adapter or second serial link. This keeps the servo drive inexpensive and simple, with two trade-offs: **no servo position feedback** and a pan sweep of **±70°** (software-limited for a conservative margin inside the MG996R's ~159–160° usable rotation). The printed flywheel launcher with two 130 motors and the 5 V relay replaces the stock blaster/dart/AA concept; the BOM in `hardware/BOM.csv` is the build list, not a vendor quotation.

## 2. Mechanical architecture

Coordinate convention: **+X right, +Y forward (muzzle direction), +Z up**, floor at Z = 0. The supplied STEP assemblies and STLs use millimetres.

```
                 [ hopper_magazine + funnel ]  Z 196..286
                              |
                        [ feed_chute ]  steep drop -> 16 mm horizontal guide
                              |
   [ cradle_frame + launcher_sled + barrel + 2 flywheels ]  tilts about X at Z=138
            |                         |
   608ZZ pivot (left yoke)     tilt MG996R (right yoke)
            |                         |
   ================= pan_deck (Z 55..61) =================
                    pan MG996R horn
                    [ central tower on 6" turntable ]
                    ========== base (Z 0..12) ==========
        battery / buck / relay / ESP32 on static base
```

### 2.1 Printed structure

- **15 unique printed parts / 17 pieces / 1,353.2 g** at declared densities (`cad/exports/manifest.json`). Structural parts are PETG; base halves, splices, bearing clamp and magazine are PLA.
- **Base:** two halves (`base_left`, `base_right`) joined by alignment pins, two `base_splice` plates front/rear, and four rubber-foot positions at (±100, ±78 mm). Printed-in M3 nut traps exist for base/clamp/pan-bracket screws; pan-bracket mount holes use a **45° pattern at R=29 mm** (`(±20.506, ±20.506)`). Assembly still requires the consumer M3 hardware listed in the BOM.
- **Pan stage:** a 6-inch turntable bearing (assumed OD 144 / ID 89 / H 8.5 mm) centred on the base, retained by `bearing_clamp` (OD 172 / ID 132, 6 × M3 at R79). `pan_servo_bracket` is a flange + rectangular collar (66 × 66 × 26.8 mm, 38.7 g) with a through-pocket and wire notch. The pan MG996R case sits on the base top at **Z=12**, passing through the bracket; its 54 mm mounting ears rest on the collar top at **Z=38.8** and are fixed with M3 self-tapping screws at the 49.5 mm ear pitch. Its 30 mm horn at Z=52..55 drives `pan_deck` (Z=55..61) through 4 × M3 at R10. Pan software limit is **±70°** (140° sweep, ~10° margin each end assumed from the official ~159° usable rotation); there is no slip ring.
- **Tilt stage:** left `yoke_left` carries a 608ZZ bearing pocket (8 × 22 × 7 mm, assumed) for the cradle pivot pin. Right `yoke_right` (185.8 g) carries the tilt MG996R with its shaft along **−X** toward the cradle: case **X=47..84**, Y ±9.85, Z ±20.35; mounting ears X=54.7..57.2 rest on an internal plate at X=54.7 with M3 self-tapping pilots at Z=138±24.75; an outer insertion/ear/access pocket opens at +X and `tilt_servo_cap` (plate at X=84..87 mm, 10.8 g, no boss) covers the outer face. The cradle's right-side horn at X=40..44 engages the spline. Tilt axis is the +X line through **(0, 0, 138)**; software tilt limit is **−12° to +20°**.
- **Launcher:** `launcher_sled` bolts to the cradle tray and provides two half-round 20.5 mm motor cradles and a barrel saddle. `barrel` is an OD 14 / ID 6.6 mm tube (Y = 56..100), with a 14.3 mm saddle and 16 mm muzzle step. Two printed `flywheel` disks are Ø26 × 9 mm, Ø2.1 mm bore, with two shallow rim grooves and lightening holes.
- **Feed:** `hopper_magazine` (7 × 7 mm internal channel from Z 200..280 with a 30 × 30 mm funnel top to Z 286 and rear mounting flange to the cradle mast) feeds `feed_chute`. The chute drops from the magazine flange at Z 196..200 through a vertical stub and steep section (from (0, −11, 186) to elbow (0, 14, 125), about **67.7° below horizontal**, 75 mm drop), then a **16 mm horizontal guide** to exit (0, 30, 125). The tilt group moves the chute and magazine together.

### 2.2 Launcher geometry and feed path

- **Nip:** flywheel centres at Y = 42 mm, Z = **140.7 mm** (top) and **109.3 mm** (bottom); dry gap **5.4 mm**; BB chord squeeze 0.6 mm. CAD sphere-contact check at Y = 42, Z = 125 gives **0.74 mm³** contact volume per wheel (both wheels touch the 6 mm sphere).
- **BB path:** 6 mm test spheres are free through the 7 × 7 mm magazine/chute, the 16 mm horizontal guide, and the 6.6 mm barrel bore in the CAD check. Magazine/chute clearances are intentionally 1 mm total on diameter; print quality, supports and burrs matter.
- **Gravity behaviour:** at level, available drop is 75 mm (ideal frictionless speed ≈ 1.21 m/s); at +20° tilt the steep chute is still 47.7° below horizontal and the BB must rise 5.5 mm along the guide. There is no gate or agitator: once BBs are in the guide/chute and the motors spin, the stack can move as a burst. The ~17-BB capacity is an estimate from channel length; friction, BB surface and print roughness are not modelled.
- **Motor choice — why not N20:** common N20 gearmotors output roughly 30–1,500 RPM. At 1,500 RPM a 26 mm flywheel has only π × 0.026 × 1500/60 ≈ **2 m/s** rim speed, far below the ~16–25 m/s target rim speed from the assumed 12,000–18,000 RPM of 130 motors (nominal 20.4 m/s). N20 is rejected for flywheels; it remains only a possible future magazine agitator. Selecting 2 × 130 12 V motors is a cost/power trade-off based on an **unmeasured RPM assumption**. Loaded RPM will be lower than no-load; estimated BB speed 9.8–24.5 m/s is analytical only and must be measured with a chronograph.
- **Relay firing:** both 130 motors are in parallel on the switched high side, wired with opposite polarity so mirrored wheels spin inward at the nip. One 600 ms relay pulse gives spin-up and a short feed burst. The relay contact must be rated for DC motor current (≥10 A DC planning minimum); the 7.5 A main fuse protects the harness.

## 3. Electrical and safety architecture

Full wiring, pin table, current-planning table and schematic are in `hardware/wiring.md`, `hardware/orion_wiring_schematic.pdf` (also PNG/SVG), and `hardware/BOM.csv`.

```
Laptop USB --(1)--> ESP32 (115200 JSON line, fire + PWM servo commands)
Laptop USB --(2)--> webcam (vision; add a powered hub if laptop ports are limited)
ESP32 GPIO26 --> 5 V relay module (coil from ESP32 5 V/USB)
ESP32 GPIO18 --> pan MG996R signal (50 Hz PWM)     ESP32 GPIO19 --> tilt MG996R signal
ESP32 GND/5V  --> relay logic VCC/GND
3S LiPo -> 7.5 A fuse -> master switch ->+-- 3 A fuse -> 5 V 5 A buck -> MG996R VCC (set 5.0 V)
                                         +-- E-stop NC -> relay COM/NO -> M1 & M2 (opposite polarity)
Battery - / buck GND / ESP32 GND / relay GND / servo GND -> common ground star
```

- **Common ground is now required:** the buck input/output grounds are common, so battery negative, buck GND, ESP32 GND, relay logic GND and both servo grounds are tied at a star point. The heavy motor return runs directly to the battery-side star point; keep logic/servo ground wires separated from motor current to reduce noise. Never connect 3S positive to ESP32 5V/3V3/GPIO or servo VCC; servo VCC comes only from the 5 V buck.
- **Hardware E-stop** is a latching NC contact in series with the motor positive path upstream of relay COM. It is independent of firmware and software, but **not sensed** by the ESP32, and it does **not** remove servo power.
- **Firmware (`firmware/` v1.1.0):** boots DISARMED with relay OFF and centres both servos at 0° (1500 µs). Relay is active only for `FIRE` while ARMED, not already pulsing, outside cooldown, and with a fresh host heartbeat. Defaults: **600 ms pulse**, **700 ms cooldown**, **1500 ms host watchdog** (any valid command refreshes it), serial 115200, GPIO26 relay, GPIO18/19 PWM (50 Hz, 16-bit LEDC, 500–2500 µs, 0°=1500 µs), GPIO2 status LED. `SERVO <pan> <tilt>` validates finite values and the pan ±70° / tilt −12°..+20° limits, rejecting out-of-range commands without changing PWM; responses include commanded angles and pulse widths. `PULSE <ms>` is clamped to 250–2000 ms. `STOP`/`DISARM` cut relay and disarm immediately; **the watchdog cuts the relay and disarms but leaves the servos holding their last PWM aim**. Relay trigger polarity is compile-time `RELAY_ACTIVE_LEVEL` (default active high) and must be verified with a meter before motor power is connected.
- **Laptop software (`software/orion/`):** starts disarmed; `run` requires explicit `--arm`. It shares one ESP32 serial link for servos and firing: each loop sends a clamped/sign-adjusted `SERVO` command, sends heartbeat every 0.25 s, and only sends `FIRE` after **0.6 s continuous lock** inside image-center tolerances, then enforces a **1.5 s software firing interval** and requires a fresh lock dwell after every shot. Loss of vision clears lock and triggers search; serial/servo failures try `STOP` and raise a controller error; clean exit disarms.
- **Limits and calibration:** software clamps pan to **±70°** and tilt to **−12°..+20°**; there are no hard mechanical limit switches modeled. MG996R has no position feedback, so calibration is mechanical: `orion calibrate` sends `STOP` then `SERVO 0 0`, and the horns are fitted with the barrel forward/cradle level at that centred pose. Verify small moves disarmed and flip `pan_sign`/`tilt_sign` if needed.

## 4. Software architecture

| Module | Role |
|---|---|
| `software/orion/vision.py` | Lazy OpenCV/NumPy camera wrapper; HSV orange threshold, morphology, largest contour, circularity/area confidence. `cv2` is imported only on hardware paths. |
| `software/orion/tracker.py` | Stdlib PID (conditional anti-windup), normalized image error, deadband, tilt sign inversion for image-y-down, lock-dwell state, lost-target timer, pan search sweep within ±70°, fire-readiness spacing. |
| `software/orion/servos.py` plus `protocol.py` | PWM maths (`angle_to_pulse_us`, `pulse_us_to_duty`, command formatting) and `ServoRig`: clamps logical angles, applies direction signs, sends `SERVO` over the shared ESP32 link; tracks only the last commanded angles (no feedback). |
| `software/orion/fire.py` | JSON-line serial transport to ESP32; heartbeat/arm/fire/stop/disarm/servo commands; rejects raise `FireCommandError`, malformed/timeout responses raise `FireLinkError`. |
| `software/orion/controller.py` | Closed-loop step: camera frame → detector → tracker → servo command → heartbeat → fire decision; handles failures by disarming and attempting `STOP`. |
| `software/orion/sim.py` | Virtual clock, simulated camera/servo/fire-link (mirrors firmware relay FSM), deterministic demo with metrics. |
| `software/orion/calibrate.py` and `__main__.py` | Mechanical neutral-centering helper and CLI (`demo`, `run`, `calibrate`). |

Simulation defaults (60° horizontal / 36° vertical FOV, 30 fps, 1280 × 720) are used only for the demo; real webcam geometry and PID gains require field tuning. Details and commands are in `docs/software.md`; wire formats are in `docs/serial_protocol.md`.

## 5. Budget and build list

`hardware/BOM.csv` contains **19 rows** with a total planning estimate of **₹4,365**, under the ₹7,000 target by **₹2,635**. Rows for printed parts and the printed target are ₹0 because club-lab printing is free per the brief; the laptop is excluded as already owned.

- **Servo drive cost:** 2 × MG996R at ~₹450 each = **₹900** plus a 5 V 5 A buck/UBEC at ~₹300 = **₹1,200** total for two-axis pan/tilt drive.
- **Other assumptions:** 3S LiPo + B3 charger, 720p webcam, 6-inch bearing, 608ZZ, ESP32, relay, 2 × 130 motors, E-stop, switch, fuses (7.5 A main + 3 A on the 12 V side of the buck branch), low-voltage alarm, 6 mm yellow hard BBs, and M3/wire consumables are all planning estimates, **not live vendor quotes**. Shipping/tax, a polycarbonate flywheel guard, and a second charger/battery are **not** included.
- **Build list scope:** all rows reflect the final MG996R PWM/flywheel design; no separate USB servo adapter or stock blaster hardware is included. This repo records the final build, not vendor links or quotations.

## 6. Known limitations and next engineering gates

1. **Firmware not compiled here** (PlatformIO/g++ absent). On a machine with the toolchain, run the host FSM/PWM test and `pio run`; then verify relay polarity, PWM pulse widths (50 Hz, centre 1500 µs, ±70° limits), and serial responses with a scope/meter before connecting motor power.
2. **No physical build or live fire yet.** Verify MG996R usable rotation is at least the assumed ~160° before relying on ±70°, check centring/trim and holding torque under the real tilt load, measure 130 motor RPM/current, flywheel balance/burst behaviour, BB velocity (chronograph), feed reliability/jams, repeatability, and servo/buck heating before trusting accuracy or safety.
3. **Assumed purchased-part dimensions:** MG996R case 40.7 × 19.7 × 37 mm (42.9 mm overall including spline), 26.8 mm ear offset, 49.5 mm ear pitch, 6-inch bearing 144/89/8.5 mm, relay module footprint/height, 3S pack envelope. Measure before printing/assembly; adjust `cad/params.py` and re-export if dimensions differ.
4. **Power/ground integration:** the 5 V buck must be set and verified at 5.0 V before connecting servos; battery negative, buck, ESP32, relay and servos share a common ground star. Keep the heavy motor return separate from logic/servo ground wiring and avoid ground loops; never feed 12 V into the ESP32 or servo signal pins.
5. **No physical flywheel guard, hard stops, current sensing, tachometer, E-stop feedback or servo feedback.** Do not operate without eye protection and a clear range; add an external guard and mechanical travel stops if the turret will be used beyond supervised bench tests.
6. **Feed is passive and unmodelled:** printed channel roughness, BB manufacturing tolerances, tilt extremes and vibration can jam or double-feed. Test single-BB and full-magazine behaviour before arming with a loaded magazine.
7. **Software/hardware integration paths are untested:** `pyserial`, OpenCV/NumPy and physical hardware were not available in the build environment. The included tests use stdlib fakes/virtual clock. Calibrate real serial ports, webcam HSV thresholds and PID gains.
8. **Safety not certified:** this is a hobby/club prototype, not a safety-rated device. See `docs/safety.md` before any powered test.
