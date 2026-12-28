# ORION — Laptop Software, Firmware and Calibration Guide

The laptop runs Python 3 (tested on 3.12) and has two jobs: (1) camera vision + pan/tilt control, and (2) supervisory fire control over USB serial to the ESP32. It starts **disarmed** and never fires unless explicitly armed and locked on target.

## 1. Install

```bash
# from the repository root
python3 -m pip install -r software/requirements.txt
```

`software/requirements.txt`: `pyserial>=3.5`, `opencv-python>=4.8`, `numpy>=1.24`.

- Tests, the simulator/demo, protocol encoding and PID/tracker logic use the **standard library only**; `cv2`, `numpy` and `pyserial` are imported lazily only when the real camera, vision or serial hardware paths are used.
- In the build environment `pyserial`, OpenCV and NumPy were not installed, so hardware paths are **untested**; only fakes/simulation were exercised.

## 2. Run the offline simulation and tests (no hardware)

```bash
PYTHONPATH=software python3 -m unittest discover -s software/tests -v
PYTHONPATH=software python3 -m orion demo --frames 300 --verbose
PYTHONPATH=software python3 -m orion demo --frames 120 --disarmed
PYTHONPATH=software python3 -m orion demo --json --frames 300 > /tmp/orion_demo.json
```

The demo uses a virtual clock, simulated camera (target starts at pan 38°, tilt 5°, initially off-screen to exercise search), simulated servos with the same software limits, and a Python mirror of the firmware relay FSM. Expected armed result (300 frames, ~10 s simulated):

- Target found via pan search; first lock at about 3.13 s; final aim error ≈ **0.55°**; 5 shots at 1.5 s spacing; 0 fire rejections; within servo limits.
- `--disarmed` tracks and aims but produces **0 shots**.
- Demo exit codes: `0` pass, `2` out of servo limits, `3` armed run did not fire or final error > 2°.
- Display options: `--target-pan/-tilt` (degrees; try 260 for an out-of-view-memory target), `--verbose` (fire/heartbeat log), `--json`.

## 3. Firmware build and flash (ESP32)

Source: `firmware/platformio.ini`, `firmware/include/orion_config.h`, `firmware/include/relay_fsm.h`, `firmware/src/main.cpp`, host test `firmware/test/test_relay_fsm.cpp`.

- Target: ESP32 DevKit (`esp32dev`), Arduino framework; PlatformIO config sets `monitor_speed = 115200`.
- **Not compiled in this environment:** `platformio`/`pio` and `g++` were unavailable. On a machine with the toolchain:

```bash
# optional host-side FSM test (no Arduino needed)
g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm

cd firmware
pio run                 # compile
pio run -t upload       # flash over USB
pio device monitor -b 115200
```

- Or create an Arduino sketch from `src/main.cpp`, `include/*.h` in Arduino IDE and select ESP32 Dev Module. `orion_config.h` compile-time settings:
  - `RELAY_PIN 26`, `STATUS_LED_PIN 2`, `STATUS_LED_ENABLED 1`, `RELAY_ACTIVE_LEVEL` (`1` active-high default; set `0` for active-low opto modules — **verify with a multimeter**)
  - `FIRE_PULSE_MS 600`, `FIRE_COOLDOWN_MS 700`, `HOST_WATCHDOG_MS 1500`, `MAX_PULSE_HARD_LIMIT_MS 2000`, `RX_LINE_MAX 96`, `SERIAL_BAUD 115200`.
- On boot the firmware prints a JSON banner with `state:"DISARMED", relay:false`, drives relay inactive, and blinks/illuminates GPIO2 LED: off = disarmed, solid = armed, 10 Hz blink = relay on.
- Serial command syntax and responses are documented in `docs/serial_protocol.md`; the laptop client is `software/orion/fire.py`.

## 4. Connect hardware and run disarmed tracking first

Identify the two serial devices plus the webcam. Typical Linux ports are `/dev/ttyUSB0` (Feetech bus adapter) and `/dev/ttyUSB1` (ESP32); macOS uses `/dev/cu.usbserial-*`/`/dev/cu.wchusbserial*`; Windows uses `COMx`. Give your user serial permission (e.g. `dialout` group) and ensure no serial monitor is holding the ports.

```bash
# tracking only, NO firing (no --arm): verify camera, aim and search for 10-20 s
PYTHONPATH=software python3 -m orion run \
  --servo-port /dev/ttyUSB0 --fire-port /dev/ttyUSB1 --camera 0 \
  --config orion_calibration.json --telemetry-every 30
```

`run` always calls `STOP` at startup, enables servo torque, then loops: camera frame → detector → tracker → sync-write pan/tilt goals → heartbeat → optional fire (only with `--arm`). On clean exit or Ctrl-C it calls `STOP`/disarms; on serial/servo/heartbeat errors it disarms, attempts `STOP`, and exits with code 1 or 130. Never start with `--arm` until the checks in `docs/safety.md` and `docs/assembly.md` section 5 have passed.

Hardware run options:

| Option | Meaning |
|---|---|
| `--config PATH` | JSON partial/full override loaded over `SystemConfig`; unknown keys rejected |
| `--servo-port PORT` | STS3215 USB-bus adapter port (default `/dev/ttyUSB0`) |
| `--fire-port PORT` | ESP32 CDC serial port (default `/dev/ttyUSB1`) |
| `--camera N` | OpenCV camera index (default 0) |
| `--arm` | Enable automatic firing; omit for dry tracking. This is the only way the laptop arms the ESP32. |
| `--frames N` | Stop after N frames (default infinite); `--fps F` overrides camera FPS |
| `--no-search` | Disable pan search sweep when target is lost |
| `--telemetry-every N` | Print a JSON telemetry line every N frames |

Then arm only in a cleared, protected range: add `--arm` (e.g. with `--frames 300` for a bounded test).

## 5. Servo zero calibration

The turret uses `ServoConfig` defaults: pan ID 1, tilt ID 2, bus 1,000,000 bps, 0–4095 ticks = 0–360°, initial zero ticks 2048, signs +1. Registers assumed: Torque Enable 40, Goal Position 42 (LE16), Present Position 56 (LE16). **Verify these against your exact STS3215 manual/vendor tool.**

1. Mechanically hold/align the turret with the barrel pointing **forward (+Y)** and the cradle **level** (tilt 0). Do not torque the servos for this step; read-only calibration does not enable torque.
2. Run:

```bash
PYTHONPATH=software python3 -m orion calibrate \
  --servo-port /dev/ttyUSB0 --out orion_calibration.json
```

It prints the raw present positions and writes `{"servos":{"pan_zero_ticks":..., "tilt_zero_ticks":...}}`; merge into your config JSON if you have other overrides. `pyserial` and live servos are required. If the ports differ, `--config` and `--servo-port` are both honored.
3. Run disarmed tracking; command small pan/tilt movements to verify sign and zero. If a joint drives the wrong way, set `pan_sign` or `tilt_sign` to `-1` in config. Software hard-clamps pan to ±120° and tilt to −12°..+20° (also enforced in `load_config` and `ServoRig`); avoid cable wrap beyond ±120° pan. If your servo reports direction opposite from the mechanical dial, flip the sign rather than the limits.

## 6. Camera and target tuning

- `hardware/printed_target_A4.pdf` prints at 100% on A4 (solid orange disk Ø124 mm, RGB ≈ (224,106,0)). The default detector (`CameraConfig`) expects OpenCV BGR input, converts to HSV and thresholds:
  - `hsv_lower = [5, 110, 110]`, `hsv_upper = [25, 255, 255]` (OpenCV hue 0–179).
  - Largest orange contour only; must be between `min_area_px = 400` and `max_area_fraction = 0.25` of frame; confidence = 0.5 × circularity + 0.5 × min(1, area/(4×min_area)); tracker ignores detections below `min_detection_confidence = 0.35`.
- 1280 × 720, 30 fps default. If your printed orange reads too dull under club lighting or your webcam white balance drifts, adjust HSV bounds in JSON config and re-test disarmed; avoid orange clothing/backgrounds and direct glare. The paper target should be flat and evenly lit.
- Simulated FOV defaults are 60° horizontal / 36° vertical for the demo only; real aim is closed-loop on image error, so exact FOV is not required for tracking. PID gains in `ControlConfig` (`pan_kp 55`, `pan_kd 2.5`, `tilt_kp 40`, `tilt_kd 2.0`, max rates 100/70 deg/s, deadbands 0.015/0.02, lock tolerances 0.06/0.08 normalized error, dwell 0.6 s) are starting values needing field tuning. Lower gains/rates if the real turret overshoots; keep lock tolerances so a locked target is genuinely centred.

## 7. Configuration JSON overrides

`load_config()` starts from dataclass defaults in `software/orion/config.py` and deep-applies a JSON object. Only include keys you want to change. Example `orion_config.json`:

```json
{
  "servos": {"port": "/dev/ttyUSB0", "pan_zero_ticks": 2048, "tilt_zero_ticks": 2048, "pan_sign": 1, "tilt_sign": 1},
  "fire": {"port": "/dev/ttyUSB1", "heartbeat_interval_s": 0.25, "fire_interval_s": 1.5},
  "camera": {"index": 0, "width": 1280, "height": 720, "fps": 30,
             "hsv_lower": [5, 110, 110], "hsv_upper": [25, 255, 255]},
  "control": {"pan_kp": 55.0, "pan_ki": 0.0, "pan_kd": 2.5,
              "tilt_kp": 40.0, "tilt_ki": 0.0, "tilt_kd": 2.0,
              "lock_dwell_s": 0.6, "lost_timeout_s": 0.4, "search_rate_deg_s": 18.0}
}
```

`servos.pan_min/max` and `tilt_min/max` are additionally clamped to the CAD limits (−120..120, −12..20) on load. `software/orion/config.py` has the full field list. Keep `fire.heartbeat_interval_s` well below the firmware 1.5 s watchdog (default 0.25 s) and `command_timeout_s` (0.35 s) practical for your USB link.

## 8. Control and safety logic (what the code actually enforces)

1. **Startup:** controller `armed=False`; `run` does not arm unless `--arm` is passed. `OrionController.arm()` sends protocol `ARM`, checks `ok`, sets local armed state and starts heartbeat timing. Any failure raises `ControllerError` and leaves disarmed.
2. **Aim loop:** each frame detector output → `TargetTracker.update(now, detection, width, height)`. Normalized errors `ex=(cx-w/2)/(w/2)`, `ey=(cy-h/2)/(h/2)`; deadband zeroes small errors; PID outputs are clamped rates; image-y-down means tilt rate is negated relative to `ey`. Software stops integrating when output saturates (conditional anti-windup).
3. **Lock:** target must be visible (`confidence >= 0.35`) and inside `|ex| <= 0.06`, `|ey| <= 0.08` continuously for **0.6 s**; any off-target or invisible frame resets lock. `FIRE` requires local armed, locked, no shot within 1.5 s. After each shot, lock is reset so a fresh 0.6 s dwell is required even if the target stayed centred.
4. **Lost target/search:** after 0.4 s without a visible target, pan sweeps at 18°/s within ±120° reversing at limits and tilt drifts toward +3°; any detection cancels search. `--no-search` holds the last aim.
5. **Heartbeat/fire transport:** `HB` is sent every 0.25 s whenever healthy; `FIRE` is sent only when criteria are met. A rejected `FIRE` (busy/cooldown/not armed) is logged and not counted; a `not_armed`/watchdog rejection clears local arm state. Transport errors (timeout, bad JSON, serial failure) attempt `STOP`, disarm and raise `ControllerError`.
6. **Servo failures:** `sync_write` exceptions disarm, attempt `STOP`, and raise `ControllerError`. There is no continuous servo-position feedback check in the main loop (present-position reads exist for calibration/tests), no vision-based safety margin beyond lock tolerance, and no current/tachometer/E-stop feedback.
7. **Exit:** `OrionController.run()` always calls `stop()` in `finally`; `run` catches Ctrl-C gracefully and closes fire, servo and camera resources.

## 9. Module reference

| File | Notes |
|---|---|
| `orion/config.py` | Dataclasses `ServoConfig`, `FireConfig`, `CameraConfig`, `ControlConfig`, `SystemConfig`; JSON loader and geometry clamps |
| `orion/protocol.py` | Feetech packet helpers (`build_*`, `parse_status_from_buffer`, checksum, angle/tick conversion, position LE16) |
| `orion/servos.py` | `SerialBusTransport` (pyserial), `ServoBus` with echo skipping/timeouts, `ServoRig` angle API, enable/sync writes/reads |
| `orion/fire.py` | `SerialLineTransport` (pyserial line reader), `FireLink` JSON command client |
| `orion/vision.py` | `Camera` (OpenCV), `detect_orange_target`, `TargetDetection` |
| `orion/tracker.py` | `PID`, `TargetTracker`, `ControlState` |
| `orion/controller.py` | `OrionController`, `StepResult`, `ControllerError` |
| `orion/sim.py` | `VirtualClock`, `SimServoRig`, `SimCamera`, `SimFireLink`, `sim_detector`, `run_demo` |
| `orion/calibrate.py` | Read raw positions, write calibration JSON |
| `orion/__main__.py` | CLI `demo`, `run`, `calibrate`, `--version` |
