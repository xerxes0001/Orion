# ORION — Design Overview

ORION is an original, from-scratch automated BB turret: a webcam on a laptop finds an orange target, a Python controller aims a printed pan/tilt turret through two serial-bus servos, and an ESP32 firmware controller fires two counter-rotating 130-size brushed DC motors through a single 5 V relay. It uses a gravity-fed 6 mm BB magazine, no AEG, no physical trigger and no feeder motor.

> **Verification status:** CAD geometry, collision sweeps, the BB feed path, the laptop software and the software-in-the-loop demo were verified in this environment. The ESP32 firmware was **not compiled** here (`platformio`/`g++` unavailable), no hardware was built, and no shot was live-fired. See `docs/testing_verification.md` for the exact evidence and open risks.

## 1. Requirements and constraints

| Requirement | Design response |
|---|---|
| Camera-guided autonomous target engagement | USB webcam → OpenCV orange-blob detector → PID tracker with lock dwell, search sweep and software safety gating |
| Two rotating DC motors launch yellow hard BBs (6 mm assumed) | 2 × 130-size 12 V brushed DC motors driving printed 26 mm counter-rotating flywheels; 5.4 mm dry nip gap = 0.6 mm squeeze on a 6 mm BB |
| Fully automatic, relay firing; no physical trigger | Single opto-isolated relay module switches both motors from ESP32 GPIO26; firmware/software are the only trigger |
| Gravity feed, no feeder motor | 7 × 7 mm vertical magazine + funnel (capacity estimate ~17 BBs), steep drop chute, 16 mm horizontal exit guide into the flywheel nip |
| Fit inside 300 × 300 × 300 mm | CAD envelope **240.0 × 202.32 × 288.17 mm** across pan/tilt sweep |
| Hardware budget ≤ ₹7,000 | 19-line planning BOM totals **₹6,885** (estimates only; printing free in club lab, laptop excluded; shipping/tax not included) |
| No copied files, no README | All CAD, firmware, software, wiring and docs were newly authored for this repo; documentation lives under `docs/` and `hardware/` |

The final build is based on the 26-item 12 V component list. The listed stock blaster/dart/battery hardware was intentionally **not** used; that role is replaced by the printed flywheel launcher and the two added 130 motors plus the added 5 V relay. The BOM in `hardware/BOM.csv` is the build list, not a vendor quotation.

## 2. Mechanical architecture

Coordinate convention: **+X right, +Y forward (muzzle direction), +Z up**, floor at Z = 0. The supplied STEP assemblies and STLs use millimetres.

```
                 [ hopper_magazine + funnel ]  Z 196..286
                              |
                        [ feed_chute ]  steep drop -> 16 mm horizontal guide
                              |
   [ cradle_frame + launcher_sled + barrel + 2 flywheels ]  tilts about X at Z=138
            |                         |
   608ZZ pivot (left yoke)     tilt servo ID 2 (right yoke)
            |                         |
   ================= pan_deck (Z 55..61) =================
                    pan servo ID 1 horn
                    [ central tower on 6" turntable ]
                    ========== base (Z 0..12) ==========
        battery / relay / ESP32 reference envelopes on static base
```

### 2.1 Printed structure

- **15 unique printed parts / 17 pieces / 1,347.1 g** at declared densities (`cad/exports/manifest.json`). Structural parts are PETG; base halves, splices, bearing clamp and magazine are PLA.
- **Base:** two halves (`base_left`, `base_right`) joined by alignment pins, two `base_splice` plates front/rear, and four rubber-foot positions at (±100, ±78 mm). Printed-in M3 nut traps exist for base/clamp/pan-bracket screws; assembly still requires the consumer M3 hardware listed in the BOM.
- **Pan stage:** a 6-inch turntable bearing (assumed OD 144 / ID 89 / H 8.5 mm) centred on the base, retained by `bearing_clamp` (OD 172 / ID 132, 6 × M3 at R79). `pan_servo_bracket` centres pan servo ID 1; its 30 mm horn drives `pan_deck` through 4 × M3 at R10. The `pan_deck` tower surrounds the servo and seats over the bearing inner region. Software pan limit is **±120°** because there is no slip ring.
- **Tilt stage:** left `yoke_left` carries a 608ZZ bearing pocket (8 × 22 × 7 mm, assumed) for the cradle pivot pin; right `yoke_right` carries tilt servo ID 2 and `tilt_servo_cap`. The cradle's right-side horn is driven by the tilt servo; tilt axis is the +X line through **(0, 0, 138)**. Software tilt limit is **−12° to +20°**.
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
Laptop USB --(1)--> servo bus adapter --3-pin bus--> pan servo ID1 -> tilt servo ID2
Laptop USB --(2)--> ESP32 (115200 JSON line) --GPIO26--> 5 V relay module (isolated coil)
Laptop USB --(3)--> webcam (vision)
3S LiPo -> 7.5 A fuse -> master switch ->+-- E-stop NC -> relay COM/NO -> M1 & M2 (opposite polarity)
                                         +-- 3 A fuse -> servo bus adapter DC IN
ESP32 5 V/GND -> relay logic VCC/GND (separate from motor 12 V)
```

- **Hardware E-stop** is a latching NC contact in series with the motor positive path. It is independent of firmware and software, but **not sensed** by the ESP32.
- **Firmware (`firmware/`):** boots DISARMED with relay OFF; relay is active only for `FIRE` while ARMED, not already pulsing, outside cooldown, and with a fresh host heartbeat. Defaults: **600 ms pulse**, **700 ms cooldown**, **1500 ms host watchdog** (any valid command refreshes it), serial 115200, GPIO26 relay, GPIO2 status LED. `PULSE <ms>` is clamped to 250–2000 ms. `STOP`/`DISARM` cut relay and disarm immediately. Relay trigger polarity is compile-time `RELAY_ACTIVE_LEVEL` (default active high) and must be verified with a meter before motor power is connected.
- **Laptop software (`software/orion/`):** starts disarmed; `run` requires explicit `--arm`; detects the target, sends synchronized STS3215 position commands, sends heartbeat every 0.25 s, and only sends `FIRE` after **0.6 s continuous lock** inside image-center tolerances, then enforces a **1.5 s software firing interval** and requires a fresh lock dwell after every shot. Loss of vision clears lock and triggers search; serial/servo failures try `STOP` and raise a controller error; clean exit disarms.
- **Limits:** software clamps pan to ±120° and tilt to −12°..+20°; there are no hard mechanical limit switches modeled. Servo torque must be enabled only after calibration and mechanical clearance checks.

## 4. Software architecture

| Module | Role |
|---|---|
| `software/orion/vision.py` | Lazy OpenCV/NumPy camera wrapper; HSV orange threshold, morphology, largest contour, circularity/area confidence. `cv2` is imported only on hardware paths. |
| `software/orion/tracker.py` | Stdlib PID (conditional anti-windup), normalized image error, deadband, tilt sign inversion for image-y-down, lock-dwell state, lost-target timer, pan search sweep, fire-readiness spacing. |
| `software/orion/servos.py` plus `protocol.py` | STS3215 packet construction/parsing with checksum and echo skip; `ServoBus` ping/read/write/sync-write; `ServoRig` synchronized pan/tilt goals, clamping and angle/ticks calibration. |
| `software/orion/fire.py` | JSON-line serial transport to ESP32; heartbeat/arm/fire/stop/disarm commands; rejects raise `FireCommandError`, malformed/timeout responses raise `FireLinkError`. |
| `software/orion/controller.py` | Closed-loop step: camera frame → detector → tracker → servo command → heartbeat → fire decision; handles failures by disarming and attempting `STOP`. |
| `software/orion/sim.py` | Virtual clock, simulated camera/servo/fire-link (mirrors firmware relay FSM), deterministic demo with metrics. |
| `software/orion/calibrate.py` and `__main__.py` | Zero-position calibration helper and CLI (`demo`, `run`, `calibrate`). |

Simulation defaults (60° horizontal / 36° vertical FOV, 30 fps, 1280 × 720) are used only for the demo; real webcam geometry and PID gains require field tuning. Details and commands are in `docs/software.md`; wire formats are in `docs/serial_protocol.md`.

## 5. Budget and build list

`hardware/BOM.csv` contains **19 rows** with a total planning estimate of **₹6,885**, under the ₹7,000 target by ₹115. Rows for printed parts and the printed target are ₹0 because club-lab printing is free per the brief; the laptop is excluded as already owned.

- **Dominant cost risk:** 2 × STS3215 12 V serial servos are estimated at ₹1,650 each = **₹3,300**, almost half the budget. Prices are unverified planning estimates from memory, not live vendor quotes; Indian retail/shipping/tax could push the build over ₹7,000. Check current prices first; buying the servos used/group-buy or a verified 12 V-compatible equivalent is the main lever.
- **Other assumptions:** 3S LiPo + B3 charger, 720p webcam, 6-inch bearing, 608ZZ, ESP32, relay, 2 × 130 motors, E-stop, switch, fuses, low-voltage alarm, 6 mm yellow hard BBs, and M3/wire consumables are all estimated. Shipping/tax, a polycarbonate flywheel guard, and a second charger/battery are **not** included.
- **Dropped from the stock 26-item concept:** stock blaster mechanism/darts/AA battery holder (replaced by printed flywheel launcher, custom feed path, 130 motors and relay). Confirm the exact 26-item list against the buyer's list before ordering; this repo records the final build, not vendor links or quotations.

## 6. Known limitations and next engineering gates

1. **Firmware not compiled here** (PlatformIO/g++ absent). On a machine with the toolchain, run the host FSM test and `pio run`; then verify relay polarity and serial responses with a meter and terminal before connecting motor power.
2. **No physical build or live fire yet.** Measure 130 motor RPM under 3S load, current draw, flywheel balance/burst behaviour, BB velocity (chronograph), feed reliability/jams, repeatability, and servo heating before trusting accuracy or safety claims.
3. **Assumed purchased-part dimensions:** STS3215 body 45.2 × 24.7 × 35.2 mm, 6-inch bearing 144/89/8.5 mm, relay module footprint/height, 3S pack envelope. Measure before printing/assembly; adjust `cad/params.py` and re-export if dimensions differ.
4. **No physical flywheel guard, hard stops, current sensing, tachometer or E-stop feedback.** Do not operate without eye protection and a clear range; add an external guard and mechanical travel stops if the turret will be used beyond supervised bench tests.
5. **Feed is passive and unmodelled:** printed channel roughness, BB manufacturing tolerances, tilt extremes and vibration can jam or double-feed. Test single-BB and full-magazine behaviour before arming with a loaded magazine.
6. **Software/hardware integration paths are untested:** `pyserial`, OpenCV/NumPy and physical hardware were not available in the build environment. The included tests use stdlib fakes/virtual clock. Calibrate the real serial ports, webcam HSV thresholds and PID gains.
7. **Safety not certified:** this is a hobby/club prototype, not a safety-rated device. See `docs/safety.md` before any powered test.
