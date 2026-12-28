# ORION — Testing and Verification Record

This file records what was actually executed in the build environment (Linux, Python 3.12, CadQuery/matplotlib available; PlatformIO, `g++`, `pyserial`, OpenCV, NumPy and physical hardware unavailable) and what remains unverified. **No claim here is a substitute for bench testing, live-fire measurement, or a certified safety review.**

## 1. Verification summary

| Area | Result | Evidence |
|---|---|---|
| CAD printed parts | **PASS** — 15 unique parts valid, each a single solid, bed-fit ≤ 220 × 220 × 250 mm, 17 printed pieces, 1,347.1 g total | `python3 cad/build.py`, `python3 cad/checks.py`, `cad/exports/manifest.json`, `cad/verification.json` |
| CAD exports | **PASS** — 15 STLs, 15 part STEPs, 2 STEP assemblies, manifest = 33 files (~6.6 MB) | `cad/exports/` |
| Envelope | **PASS** — min (−120.0, −101.16, 0.0), max (120.0, 101.16, 288.17) mm → **240.0 × 202.32 × 288.17 mm**, within 300 mm cube | `cad/verification.json` across pan 0..315° step 45° and tilt −12/0/+20° |
| Static/motion collision | **PASS** — zero overlaps at zero pose; 0 hits at tilt sweep; 0 hits across **4,560** moving-vs-static pan/tilt pairs including reference envelopes | `cad/verification.json` |
| Clearances | **PASS** — tilt group clears pan deck by **5.88 mm** at −12°; hopper top **288.17 mm** at worst tilt | `cad/verification.json` |
| BB feed path & nip | **PASS** — 6 mm sphere clear through magazine, steep chute, horizontal guide and barrel; both flywheels contact BB at Y = 42 mm with **0.74 mm³** intersection each; 7×7 mm channel; guide 16 mm; steep 67.7° (47.7° at +20° tilt); entry speed ≈ 1.21 m/s; magazine capacity estimate 17 BBs | `cad/verification.json` |
| Launcher / N20 decision | **PASS (analysis)** — Ø26 × 9 mm wheels, 5.4 mm dry gap (0.6 mm squeeze), wheel centres Z 140.7/109.3 mm; assumed 12k–18k RPM gives 16.3–24.5 m/s tip speed, nominal 20.4 m/s; estimated BB speed 9.8–24.5 m/s; N20 rejected for ~2 m/s tip speed at 1,500 RPM | `cad/verification.json` |
| Laptop software tests | **PASS** — **31 tests OK** | `PYTHONPATH=software python3 -m unittest discover -s software/tests -v` |
| Software-in-the-loop demo | **PASS** — armed 300-frame run: target found by search, first lock 3.13 s, final error **0.546°**, **5 shots** at 3.13/4.67/6.20/7.73/9.27 s, 0 rejections, within limits; disarmed 120 frames: 0 shots, final error 0.546° | `PYTHONPATH=software python3 -m orion demo --frames 300 --verbose` and `--disarmed` |
| BOM budget | **PASS (estimates)** — 19 BOM lines, total planning estimate **₹6,885** ≤ ₹7,000 (₹115 margin), printed parts/target ₹0, laptop excluded; shipping/tax not included | `hardware/BOM.csv`; sum check script |
| Wiring/target deliverables | Generated and visually inspected/regenerated: `hardware/orion_wiring_schematic.{png,svg,pdf}`, `hardware/printed_target_A4.{png,svg,pdf}`, `hardware/wiring.md`, `hardware/generate_diagrams.py` | `hardware/` |
| ESP32 firmware compile | **NOT VERIFIED** — `platformio`/`pio` and `g++` unavailable | must run on a machine with toolchain |
| ESP32 host FSM test | **WRITTEN, NOT RUN** — `firmware/test/test_relay_fsm.cpp` | must compile/run with g++ |
| Hardware camera/serial paths | **NOT VERIFIED** — `pyserial`, `cv2`, `numpy` unavailable; no physical ESP32/servos/camera | tests use stdlib fakes |
| Physical build/live fire | **NOT DONE** — no printed parts, motors, servos, battery or BBs tested; velocities/currents/temps/accuracy/jam rate are unmeasured | bench-test checklist in `docs/assembly.md`, `docs/safety.md` |

## 2. CAD details

`cad/verification.json` records `"status": "pass"` after regenerating exports and re-running checks (latest run after correcting the bottom motor shaft reference envelope in `cad/assembly.py`; geometry/envelope/path results unchanged).

**Printed parts (15 unique, quantity, material, mass):**

| Part | Qty | Material | Mass each (g) | Total (g) |
|---|---:|---|---:|---:|
| base_left | 1 | PLA | 177.2 | 177.2 |
| base_right | 1 | PLA | 178.3 | 178.3 |
| base_splice | 2 | PLA | 2.8 | 5.6 |
| bearing_clamp | 1 | PLA | 35.3 | 35.3 |
| pan_servo_bracket | 1 | PETG | 30.9 | 30.9 |
| pan_deck | 1 | PETG | 289.6 | 289.6 |
| yoke_left | 1 | PETG | 46.0 | 46.0 |
| yoke_right | 1 | PETG | 185.7 | 185.7 |
| tilt_servo_cap | 1 | PETG | 12.4 | 12.4 |
| cradle_frame | 1 | PETG | 242.7 | 242.7 |
| launcher_sled | 1 | PETG | 69.2 | 69.2 |
| barrel | 1 | PETG | 7.1 | 7.1 |
| flywheel | 2 | PETG | 5.6 | 11.2 |
| hopper_magazine | 1 | PLA | 40.9 | 40.9 |
| feed_chute | 1 | PETG | 15.0 | 15.0 |
| **Total** | **17** | | | **1,347.1** |

Key CAD checks:

- **Validity:** every builder is valid, positive volume, exactly one solid; STL triangles range 524–3,920; all STL bounding boxes match STEP within tolerance; bed fit assumed 220 × 220 × 250 mm.
- **Zero pose:** all printed and reference envelopes pairwise intersection volume ≤ 0.5 mm³ threshold (none).
- **Tilt collision:** moving tilt group vs pan group at −12°, 0°, +20° — 0 hits.
- **Pan+tilt sweep:** 8 pan angles × 2 tilt extremes = 16 poses; moving pan+tilt groups vs all static printed/reference parts — 4,560 pairs, 0 hits.
- **Tilt clearance:** minimum tilt-group Z at −12° is 66.88 mm; pan deck top is 61.0 mm → **5.88 mm** clearance.
- **BB path:** sphere samples down magazine at Z 275/240/220/205/195/190/186; 11 samples along steep segment; horizontal guide Y 14..38; barrel Y 60/75/95 — no hits. Nip sphere contact 0.74 mm³ per wheel at Y=42.
- **Analytical limits:** gravity drop speed `sqrt(2·9.81·0.075)=1.21 m/s`; steep segment angle `atan2(186−125, 14−(−11)) = 67.7°`; at +20° tilt effective 47.7°, rise along 16 mm guide = 16·sin20° = 5.5 mm; capacity `floor((280−200)/6)+4 = 17` (estimate); flywheel tip speed at 12k–18k RPM: `π·0.026·RPM/60` = 16.3–24.5 m/s; nominal 15k RPM = 20.4 m/s.
- **Minor observability:** actual nozzle/servo/bearing dimensions, fastener engagement, insert strength, wiring harness collision, vibration, FEA/fatigue, and BB dynamics are not modelled in CAD checks.

## 3. Software tests and demo

Command: `PYTHONPATH=software python3 -m unittest discover -s software/tests -v` → **Ran 31 tests ... OK** (0.02 s).

- `test_protocol.py` (11 tests): checksum/PING frame, read packet layout, status parsing/checksum/bad frames/wrong ID, sync-write layout/validation, angle↔ticks and wrap, LE16 encode/decode, write-register with adapter echo + ack, read-register, ServoRig enable/sync-write/clamp/angles, FireLink commands/rejections, bad JSON/timeout errors.
- `test_tracker.py` (10 tests): PID clamp/anti-windup, zero dt, lock dwell, off-target direction (pan right / tilt up), deadband and limits, lost-target lock reset and search, search reversal at limit, search disable, fire spacing and fresh-dwell reset after shot.
- `test_system.py` (10 tests): armed demo tracks/searches/fires with spacing and limits; disarmed demo never fires; out-of-view target searches without firing; fire only when armed + locked + dwelled; blocking detection/low confidence prevent fire; disarm/stop cut fire; rejected fire not counted and recovers; `not_armed` forces local disarm; heartbeat failure and servo failure trigger STOP/disarm; SimFireLink mirrors firmware pulse/cooldown/watchdog/STOP.

Demo metrics (JSON output):

```json
{
  "frames": 300, "duration_s": 9.97, "armed": true, "shots": 5,
  "shot_times_s": [3.13, 4.67, 6.2, 7.73, 9.27],
  "locked_frames": 116, "first_lock_time_s": 3.13, "first_fire_time_s": 3.13,
  "target_pan_deg": 38.0, "target_tilt_deg": 5.0,
  "final_pan_deg": 37.576, "final_tilt_deg": 4.656,
  "final_abs_error_deg": 0.546, "within_limits": true, "fire_rejections": 0
}
```

Disarmed 120-frame run: `shots: 0`, `first_lock_time_s: 3.13`, `final_abs_error_deg: 0.546`, `within_limits: true`. The simulated camera uses 60°/36° FOV and a static target at (38°, 5°); the simulation validates software logic only.

## 4. Firmware verification gap

Files: `firmware/platformio.ini`, `firmware/include/orion_config.h`, `firmware/include/relay_fsm.h`, `firmware/src/main.cpp`, `firmware/test/test_relay_fsm.cpp`.

- **Not executed here:** `platformio`/`pio`/`g++` are absent from the environment. The ESP32 C++ source has not been compiled or flashed, and the host FSM test has not been compiled/run.
- **To verify on your machine:**

```bash
g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm
cd firmware && pio run && pio run -t upload && pio device monitor -b 115200
```

- **Bench checks still required:** compile warnings, boot banner, GPIO polarity with meter, relay contact switching, pulse width measured with oscilloscope/stopwatch, cooldown rejection, watchdog cutoff after 1.5 s, STOP/DISARM immediate relay drop, overlong line behavior, serial noise/reconnect behavior. Do not connect motors until these pass.

## 5. Hardware/vision integration gaps

- `cv2`, `numpy`, `pyserial` were not installed; `Camera`, `detect_orange_target`, `SerialBusTransport`, `SerialLineTransport` and `ServoRig.from_config` were only exercised via stdlib fakes for packet/JSON framing, not real hardware.
- Real webcam HSV thresholds, lighting, focus, frame rate, USB latency, and 1280×720 FOV mapping are untested; PID gains and search rates need field tuning.
- Real STS3215 ID/baud/register map, 12 V rating, bus adapter pinout and half-duplex behavior are unverified assumptions (see `docs/serial_protocol.md`).
- The 26-item source list was not externally re-fetched/re-verified in the environment; `hardware/BOM.csv` is the final planning BOM with 19 lines, estimate total ₹6,885. Prices (especially 2 × STS3215 at ₹3,300 combined) are unverified, and shipping/tax, spare batteries, flywheel guard, pitch/roll tools and camera mount hardware are not included or priced.

## 6. Physical/live-fire validation plan (required before trusting performance)

1. Measure purchased parts against `cad/params.py`; re-export STLs/STEP if dimensions differ.
2. Print and fit-check all 17 pieces; verify fasteners, bearing rotation, servo pockets, flywheel press fit and feed channel smoothness.
3. Electrical bench tests per `docs/assembly.md` §5 and `docs/safety.md`: continuity, E-stop, relay polarity, firmware protocol, watchdog/pulse/cooldown timing, servo calibration/limits.
4. Measure 130 motor no-load and loaded RPM/current on a charged 3S pack with the flywheels mounted; check temperature after repeated 600 ms bursts; inspect wheels for cracks.
5. Feed tests: single BB and full magazine at level, −12°, +20° tilt and pan range; count jams/misfeeds/double feeds; measure entry/exit velocity with a chronograph (do not stand in front).
6. Accuracy/repeatability: fixed target at known distances, group size and aim error over repeated shots; tune PID/HSV/lock tolerances; verify search behavior.
7. Safety review: add flywheel guard and mechanical stops if appropriate, verify E-stop under load, check LiPo alarm/fuse/wiring, define supervised range procedures, then update this document with measured results and any changed limits.

## 7. Reproduce the checks

```bash
cd /root/projects/Orion
python3 cad/build.py                                  # rebuild STL/STEP/manifest (~25 s)
python3 cad/checks.py                                 # CAD verification (~35 s)
PYTHONPATH=software python3 -m unittest discover -s software/tests -v
PYTHONPATH=software python3 -m orion demo --frames 300 --verbose
PYTHONPATH=software python3 -m orion demo --frames 120 --disarmed
PYTHONPATH=software python3 -m orion demo --frames 300 --json
python3 hardware/generate_diagrams.py                # regenerate wiring schematic/target
python3 - <<'PY'
import csv
rows = list(csv.DictReader(open('hardware/BOM.csv')))
print(len(rows), 'BOM lines, total INR', sum(float(r['line_estimate_inr']) for r in rows))
PY
```

Expected BOM output: `19 BOM lines, total INR 6885.0`.
