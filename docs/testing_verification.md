# ORION — Testing and Verification Record

This file records what was actually executed in the build environment (Linux, Python 3.12, CadQuery/matplotlib available; PlatformIO, `g++`, `pyserial`, OpenCV, NumPy and physical hardware unavailable) and what remains unverified. **No claim here is a substitute for bench testing, live-fire measurement, or a certified safety review.** Evidence below is from the MG996R PWM-servo v1.1.0 design.

## 1. Verification summary

| Area | Result | Evidence |
|---|---|---|
| CAD printed parts | **PASS** — 15 unique parts valid, each a single solid, bed-fit ≤ 220 × 220 × 250 mm, 17 printed pieces, **1,353.2 g** total | `python3 cad/build.py`, `python3 cad/checks.py`, `cad/exports/manifest.json`, `cad/verification.json` |
| CAD exports | **PASS** — 15 STLs, 15 part STEPs, 2 STEP assemblies, manifest = **33 files (~6.8 MiB / 7,125,997 bytes)** | `cad/exports/` |
| Envelope | **PASS** — min (−120.0, −100.0, 0.0), max (120.0, 101.16, 288.17) mm → **240.0 × 201.16 × 288.17 mm**, within 300 mm cube | `cad/verification.json` across pan −70/0/+70° and tilt −12/0/+20° |
| Static/motion collision | **PASS** — zero overlaps at zero pose; 0 hits at tilt sweep; 0 hits across **2,850** moving-pair tests at pan −70/−35/0/35/70° × tilt −12/+20° | `cad/verification.json` |
| Clearances | **PASS** — minimum tilt-group clearance above pan deck **5.88 mm** at −12° tilt (group min Z 66.88 mm, deck top Z 61 mm); hopper top Z **288.17 mm** ≤ 300 mm | `cad/verification.json` |
| Servo selection/range | **PASS (analysis)** — 2 × MG996R 180-class PWM servos, ESP32 GPIO18/19 50 Hz, pan **±70°** (140° span, assumed 160° usable, 10° margin each end), tilt **−12…+20°** | `cad/checks.py` `servo_selection` check |
| BB feed path | **PASS (geometry analysis)** — 7×7 mm magazine/chute, steep segment 67.7° (47.7° at +20° tilt), 75 mm drop, 16 mm exit guide, estimated entry speed 1.21 m/s, ~17 BB capacity; flywheel nip intersections 0.74 mm³ each | `cad/verification.json` `bb_feed_path`, `gravity_feed` |
| Launcher | **PASS (analytical)** — 2 × 130 12 V motors counter-rotating, 26 mm flywheels, 5.4 mm dry gap (0.6 mm squeeze on 6 mm BB), wheel Z 140.7/109.3 mm; estimated 16.3–24.5 m/s tip speed at assumed 12k–18k RPM | `cad/verification.json` `launcher`, `firing_motor_decision` |
| Hardware BOM | **PASS (estimate check)** — **19 rows, ₹4,365** total, ≤ ₹7,000 by **₹2,635**; printed parts/target ₹0; includes MG996R ×2 ₹900 and 5 V 5 A buck ₹300; prices are unverified planning estimates | `hardware/BOM.csv` |
| Laptop software unit tests | **PASS** — **29 tests OK** (~0.03 s; 8 protocol/PWM/servo/FireLink, 12 controller/system/sim, 9 tracker/PID) | `PYTHONPATH=software python3 -m unittest discover -s software/tests -v` |
| Offline demo | **PASS** — armed 300 frames: 5 shots at 3.13/4.67/6.20/7.73/9.27 s, first lock 3.13 s, final error **0.546°**, 0 rejections, within limits; disarmed 120 frames: **0 shots**, final error 0.546° | `python3 -m orion demo ...` (see section 3) |
| Wiring diagram | **UPDATED/INSPECTED** — regenerated `hardware/orion_wiring_schematic.{png,svg,pdf}` and inspected contacts: COM/NO wires now connected and visible over the relay box fill; no label collisions noted | `hardware/generate_diagrams.py` |
| ESP32 firmware compile/run | **NOT VERIFIED** — PlatformIO and `g++` absent; v1.1.0 source and host test are written but uncompiled/unrun | `firmware/` |
| Real serial/camera paths | **NOT VERIFIED** — `pyserial`, OpenCV and NumPy absent; fakes/simulation only | `software/orion/fire.py`, `vision.py` |
| Physical build, bench test, live fire | **NOT DONE** — no printed parts, electronics, servo, motor, battery or BB firing were physically tested; 130 motor RPM and launch speed remain assumptions | `cad/verification.json` limitations |

## 2. CAD verification details

`python3 cad/build.py` generated 15 unique STL/STEP parts and two assembly STEPs; `python3 cad/checks.py` ran 12 checks in ~41 s and wrote `cad/verification.json` with `status: "pass"`.

- **Printed parts:** 15 unique, 17 pieces (2 × `base_splice`, 2 × `flywheel`), total **1,353.2 g**. Every part is one valid solid, fits the assumed 220 × 220 × 250 mm bed, STL triangle range **524–3,920**. Exact per-part masses/bboxes are in `cad/exports/manifest.json` and `docs/assembly.md`.
- **Envelope:** 240.0 × 201.16 × 288.17 mm at zero pose and across the checked pan/tilt ranges. Height is set by the magazine top at −12° tilt (288.17 mm).
- **Collision checks:** zero-pose intersection ≤ 0.5 mm³ threshold produced no hits (`hits: []`); tilt sweep at −12/0/+20° produced no hits; pan/tilt collision sweep tested 5 pan angles `[-70, -35, 0, 35, 70]` × 2 tilts `[-12, +20]` = 10 poses and **2,850 pairs** with no hits. Reference hardware envelopes include the 2 × MG996R servos, 6-inch bearing, 608ZZ, 2 × 130 motors, battery, relay and ESP32. Wiring harness, screws and fasteners are not modelled in collision tests.
- **Servo packaging (assumptions to measure):** MG996R 40.7 × 19.7 × 42.9 mm overall, 55 g, 26.8 mm ear offset, 49.5 mm ear pitch, assumed ~159–160° usable rotation, 9.4 kg·cm @ 4.8 V / 11 kg·cm @ 6 V, ~0.15 s/60° @ 6 V, ~1.4 A stall official. Pan servo sits through `pan_servo_bracket` on base top (Z=12), ears on collar top Z=38.8, horn Z=52–55; bracket mount holes at 45° R=29 (`±20.506, ±20.506`). Tilt MG996R lies shaft along −X, case X=47–84, Y=±9.85, Z=138±20.35, ears X=54.7–57.2 on the internal plate; plain `tilt_servo_cap` at X=84–87 has no boss.
- **Feed/launcher results:** unchanged from the original design except packaging; `steep_segment_deg_from_horizontal=67.7`, `steep_segment_deg_at_tilt_plus20=47.7`, `chute_vertical_drop_mm=75`, `exit_guide_length_mm=16`, `capacity_estimate_bb=17`, `nip_contact_at_y42_mm3` 0.74 per flywheel, flywheel dry gap 5.4 mm / squeeze 0.6 mm, nominal tip speed 20.4 m/s (range 16.3–24.5), estimated BB speed 9.8–24.5 m/s. These are analytical/geometry estimates; friction, BB surface, print roughness, motor loaded RPM, belt/slip (none) and BB dynamics are not modelled.
- **Sensor/control limits:** MG996R has no position feedback. CAD and checks assume usable rotation ~159–160°, software pan ±70° (leaving ~10° margin each end), and tilt −12…+20°. Actual clone dimensions, centre, rotation, torque under the tilting cradle, gear backlash and speed must be verified on the bench. Software limits are not physical stops.
- **BOM estimate:** the two-axis servo drive (2 × MG996R ₹900 + 5 V 5 A buck ₹300) is **₹1,200**; final BOM has 19 rows and total line estimates **₹4,365** (₹2,635 under the ₹7,000 target). MG996R, buck and all prices are planning estimates; shipping, taxes, filament and spare parts are excluded.

## 3. Software tests and simulation

Environment: Python 3.12 standard library only for tests/demo. `pyserial`, OpenCV and NumPy are imported lazily on hardware paths and were unavailable, so only fakes and simulation ran.

- **`unittest` result:** `Ran 29 tests ... OK` (~0.02–0.04 s).
  - `test_protocol.py` (8 tests): PWM angle→pulse/duty math (including 1500 µs centre and duty rounding), clamp/command formatting, `ServoRig` clamping/sign application with a fake shared link, non-finite rejection, geometry clamping and inverted-range rejection in config, mechanical centre command/calibration JSON, `FireLink` JSON command handling including `SERVO`, bad JSON/timeout failures. Old STS bus echo/ticks/register tests are gone.
  - `test_system.py` (12 tests): armed/disarmed/no-target demo behaviour, firing only when armed + locked + heartbeat fresh, blocking/low-confidence detections, FIRE rejection recovery, heartbeat failure, not-armed response, servo command failure → STOP/disarm, and Python relay-FSM mirror pulse/cooldown/watchdog.
  - `test_tracker.py` (9 tests): PID dt/limits/integral, deadband, lock dwell, fire spacing/reset after shot, direction, search disabled, pan-limit reversal, target-loss search/shoot behaviour.
- **Armed demo (300 frames, ~9.97 s simulated):** target (38.0, 5.0)°, final (37.576, 4.656)°, final error **0.546°**, first lock **3.13 s**, 116 locked frames, **5 shots** at **3.13, 4.67, 6.20, 7.73, 9.27 s**, within servo limits `True`, fire rejections **0**. The simulated servos use the same pan ±70° / tilt −12…+20° limits and signs as the real `ServoConfig`.
- **Disarmed demo (120 frames, ~3.97 s):** final error 0.546°, first lock 3.13 s, **0 shots**, within limits `True`, 0 rejections. The unit suite also covers a no-target search/no-fire case.
- `python3 -m orion --version` prints `orion 1.1.0` (software version aligned with firmware 1.1.0). The CLI has a single `--fire-port` (default `/dev/ttyUSB0`) for both relay and PWM servo commands. `demo --json --frames 300` emits machine-readable results.

Simulation does **not** test real serial timing, pyserial behaviour, camera latency/colour, ESP32 PWM hardware, MG996R mechanics, or RF/electrical noise.

## 4. Firmware verification gap (uncompiled/unrun)

Firmware files updated for v1.1.0: `firmware/include/orion_config.h` (PWM pins/limits/trims, version 1.1.0), new `firmware/include/servo_pwm.h` (pure mapping/validation), `firmware/src/main.cpp` (LEDC setup with ESP32 Arduino core 2.x/3.x branches, boot centre 0°/0°, `SERVO <pan> <tilt>` parsing/validation/JSON fields, expanded buffers, boot banner), `firmware/platformio.ini` build flag 1.1.0. Host test `firmware/test/test_relay_fsm.cpp` now checks relay FSM **and** PWM mapping: centre 1500 µs; +70°/+20° → 2278/1722 µs; −70°/−12° → 722/1367 µs; out-of-range pan 71/tilt 21/pan 90 rejected; 1500 µs → duty 4915; pan 89° → 2489 µs.

**Not verified here:** none of this C++/Arduino code was compiled or executed because `platformio`, `pio` and `g++` are absent. Required on a machine with the toolchain (commands in `docs/software.md`): compile host test and run it, `pio run` with no errors/warnings, flash ESP32, verify boot banner (`DISARMED`, `relay:false`, 0/0, `fw:"1.1.0"`), relay trigger polarity/contact closure with meter, 600 ms pulse/700 ms cooldown, watchdog timeout ~1.5 s cuts relay and disarms, `STOP`/`DISARM` cut relay immediately, over-long/malformed line handling, 50 Hz PWM with scope at 0° (1500 µs) and limits (~722/2278 µs pan, ~1367/1722 µs tilt), rejected `SERVO` leaves PWM unchanged, numerically valid `SERVO` refreshes watchdog, and **watchdog/STOP leave servo PWM active** (servos hold). Boot/reset re-centres servos to 0°/0°; verify this motion is safe with the mechanism attached. ESP32 core 2.x/3.x branches cannot both be exercised by a single build; test with the core version you flash.

## 5. Hardware/software integration gaps (unverified)

- `pyserial`, OpenCV and NumPy were unavailable; `SerialLineTransport`, `Camera` and real vision/tracker code paths were not exercised. Unit tests use fake line transports, fake cameras and simulated images. Test on the target laptop with `pip install -r software/requirements.txt`.
- No physical ESP32, MG996R, 5 V 5 A buck, relay, 130 motor, bearing, 3S LiPo, camera or printed part was available. Official MG996R specs (torque, speed, stall ~1.4 A, ~159–160° usable range) and all BOM prices are assumptions; clones vary significantly. Measure servo dimensions/fit, actual usable rotation/centre, speed, holding torque under tilt load, free current and simultaneous stall current (~2.8 A nominal total) before trusting pan/tilt limits or the 3 A buck-branch fuse/buck thermal margin.
- **5 V buck and common ground** are untested in hardware. Set/verify 5.0 V under no load and under servo motion before connecting servos; check buck heat/current headroom and brown-out behaviour. Logic/servo ground star shares the battery negative with motor return; verify common-ground continuity, keep heavy motor return direct to the battery-side star, and test for ESP32 resets/serial errors/servo jitter with motors pulsing and the laptop USB connected. Never connect buck output to ESP32 5 V pin or 12 V to logic; never reverse polarity.
- **Servo no-feedback hazard:** with MG996R there is no position telemetry. `ServoRig.read_angles()` returns last commanded angles only. Firmware/host cannot detect horn slip, binding, brown-out, actual angle error or stalled servo; watchdog/`STOP` cut the relay but keep PWM applied, so servos remain energised/holding until master power off/reset. Boot/reset commands 0°/0°, which can sweep the turret unexpectedly. Mechanical stops, guarded wiring, fuse/E-stop checks and physical supervision are mandatory.
- **Feed/launch assumptions:** gravity drop and flywheel nip pass geometry checks only; expect real-world friction, BB variation, double-feeds (no gate) and motor loaded-speed drop. 130 motor RPM on a charged 3S pack, flywheel burst safety, motor/buck/servo heating and long-term PETG creep are unmeasured.

## 6. Required physical validation before trusting the turret

1. **Fit and mechanical check:** measure purchased MG996R, buck, 6-inch bearing, 608ZZ, motors, relay and battery against `cad/params.py`; re-export CAD if any differ. Print all 17 pieces, check servo pockets/ears/horn splines, bearing fits, flywheel concentricity/press fit, yoke spacing, cable routing through pan ±70°/tilt −12…+20°, and add physical stops/guards as appropriate.
2. **Electrical bench checks:** verify 7.5 A main fuse and 3 A buck fuse sizing/protection, E-stop NC contact breaks motor +, relay logic/polarity and contact rating, no 12 V on ESP32/servo signals, common-ground star and motor-return separation, buck adjusted/verified **5.0 V** before connecting servos, LiPo alarm, and no short circuits. Test firmware boot/commands/PWM with scope/servo tester before attaching horns or launching.
3. **Servo calibration/load test:** fit horns at powered `SERVO 0 0` (1500 µs) with barrel forward +Y and cradle level; verify signs and software limits; measure actual pan/tilt travel, current and buck voltage sag under both servos moving/stalled briefly, servo/buck heating, horn slip and stability at tilt extremes; confirm bootstrap/reset centre motion is safe.
4. **Motor/flywheel test:** measure both 130 motors' RPM/current on charged 3S with flywheels (wheels guarded/clear), direction counter-rotation, heating after realistic bursts, relay/E-stop shutdown under load, and inspect flywheels for cracks/runout/vibration. Estimate launch speed with a chronograph before relying on accuracy/safety.
5. **Feed and live-fire validation:** supervised, eye protection, captured target/backstop: test single-BB feed at level, ±70° pan and −12/+20° tilt, full magazine feeding, jams/double-feeds, muzzle velocity spread, target lock/fire accuracy and PID/HSV tuning with real camera/camera mount. Record results and re-check safety; do not assume CAD/simulation results predict physical performance.

## 7. Reproduce the checks in this environment

```bash
cd /root/projects/Orion

# CAD rebuild (optional; rewrites exports) and verification (writes cad/verification.json)
python3 cad/build.py
python3 cad/checks.py                      # expect STATUS: pass (12 checks)

# Software
PYTHONPATH=software python3 -m orion --version                         # orion 1.1.0
PYTHONPATH=software python3 -m unittest discover -s software/tests -v  # Ran 29 tests ... OK
PYTHONPATH=software python3 -m orion demo --frames 300 --verbose
#   expect final error 0.546 deg, first lock 3.13 s, 5 shots, 0 rejections, within limits True
PYTHONPATH=software python3 -m orion demo --frames 120 --disarmed
#   expect 0 shots, within limits True
PYTHONPATH=software python3 -m orion demo --json --frames 300 > /tmp/orion_demo.json

# Wiring diagram, schematic and target PDFs/PNGs/SVGs
python3 hardware/generate_diagrams.py

# BOM count/total
python3 - <<'PY'
import csv
rows = list(csv.DictReader(open('hardware/BOM.csv')))
total = sum(float(r['line_estimate_inr']) for r in rows)
assert len(rows) == 19 and total == 4365.0, (len(rows), total)
print(f"{len(rows)} BOM lines, total INR {total:.1f}")
PY
# Expected BOM output: 19 BOM lines, total INR 4365.0
```

On a machine with the toolchain, also run the host C++ test and firmware build from `docs/software.md` (`g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm`; `cd firmware && pio run`). Those could not be run here. There is deliberately no README file in the repository.
