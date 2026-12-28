# ORION — Laptop Software, Firmware and Calibration Guide

The laptop runs Python 3 (tested on 3.12) and has two jobs: (1) camera vision + pan/tilt control, and (2) supervisory fire control over **one USB serial link to the ESP32**. The ESP32 generates 50 Hz PWM directly for the two **MG996R** servos (GPIO18 pan, GPIO19 tilt) and switches the relay; there is no USB servo adapter or separate servo serial port. The controller starts **disarmed** and never fires unless explicitly armed and locked on target.

## 1. Install

```bash
# from the repository root
python3 -m pip install -r software/requirements.txt
```

`software/requirements.txt`: `pyserial>=3.5`, `opencv-python>=4.8`, `numpy>=1.24`.

- Tests, the simulator/demo, protocol/PWM math and PID/tracker logic use the **standard library only**; `cv2`, `numpy` and `pyserial` are imported lazily only when the real camera, vision or serial hardware paths are used.
- In the build environment `pyserial`, OpenCV and NumPy were not installed, so hardware paths are **untested**; only stdlib fakes/simulation were exercised.

## 2. Run the offline simulation and tests (no hardware)

```bash
PYTHONPATH=software python3 -m unittest discover -s software/tests -v
PYTHONPATH=software python3 -m orion demo --frames 300 --verbose
PYTHONPATH=software python3 -m orion demo --frames 120 --disarmed
PYTHONPATH=software python3 -m orion demo --json --frames 300 > /tmp/orion_demo.json
```

Expected: **29 tests OK**. The demo uses a virtual clock, simulated camera (target starts at pan 38°, tilt 5°, initially off-screen to exercise search), simulated servos with the same ±70°/−12…+20° limits, and a Python mirror of the firmware relay FSM. Expected armed result (300 frames, ~10 s simulated):

- Target found via pan search; first lock at about 3.13 s; final aim error ≈ **0.55°**; 5 shots at 1.5 s spacing; 0 fire rejections; within servo limits.
- `--disarmed` (or 120-frame disarmed run) tracks and aims but produces **0 shots**.
- Demo exit codes: `0` pass, `2` out of servo limits, `3` armed run did not fire or final error > 2°.
- Display options: `--target-pan/-tilt` (degrees; use 260 for an out-of-view target), `--disarmed`, `--verbose`, `--json`.

## 3. Firmware build and flash (ESP32)

Source: `firmware/platformio.ini`, `firmware/include/orion_config.h`, `firmware/include/relay_fsm.h`, `firmware/include/servo_pwm.h`, `firmware/src/main.cpp`; host test `firmware/test/test_relay_fsm.cpp` (covers both relay FSM and PWM mapping). Firmware version **1.1.0**.

- Target: ESP32 DevKit (`esp32dev`), Arduino framework; PlatformIO config sets `monitor_speed = 115200`. The PWM code uses the ESP32 Arduino core 3.x `ledcAttach/ledcWrite(pin, duty)` API on core 3.x and the 2.x `ledcSetup/ledcAttachPin/ledcWrite(channel, duty)` API otherwise.
- **Not compiled in this environment:** `platformio`/`pio` and `g++` were unavailable. On a machine with the toolchain:

```bash
# host-side relay FSM + servo PWM test (no Arduino needed)
g++ -std=c++11 -Ifirmware/include firmware/test/test_relay_fsm.cpp -o /tmp/orion_fsm && /tmp/orion_fsm

cd firmware
pio run                 # compile
pio run -t upload       # flash over USB
pio device monitor -b 115200
```

- Or create an Arduino sketch from `src/main.cpp` and `include/*.h` in Arduino IDE and select ESP32 Dev Module. `orion_config.h` compile-time settings:
  - `RELAY_PIN 26`, `STATUS_LED_PIN 2`, `STATUS_LED_ENABLED 1`, `RELAY_ACTIVE_LEVEL` (`1` active-high default; set `0` for active-low opto modules — **verify with a multimeter before connecting motors**).
  - `SERVO_PAN_PIN 18`, `SERVO_TILT_PIN 19`, `SERVO_PWM_FREQ_HZ 50`, `SERVO_PWM_RES_BITS 16`, `SERVO_PULSE_MIN_US 500`, `SERVO_PULSE_CENTER_US 1500`, `SERVO_PULSE_MAX_US 2500`, `SERVO_US_PER_DEG (2000.0f / 180.0f)`.
  - `SERVO_PAN_MIN_DEG -70.0f`, `SERVO_PAN_MAX_DEG 70.0f`, `SERVO_TILT_MIN_DEG -12.0f`, `SERVO_TILT_MAX_DEG 20.0f`, `SERVO_PAN_TRIM_US 0.0f`, `SERVO_TILT_TRIM_US 0.0f`.
  - `FIRE_PULSE_MS 600`, `FIRE_COOLDOWN_MS 700`, `HOST_WATCHDOG_MS 1500`, `MAX_PULSE_HARD_LIMIT_MS 2000`, `RX_LINE_MAX 96`, `SERIAL_BAUD 115200`.
- On boot the firmware drives the relay inactive, initialises 50 Hz PWM, **centres both servos at 0°/0° (1500 µs)**, and prints a JSON banner:
  `{"ok":true,"cmd":"BOOT","state":"DISARMED","relay":false,"servo_pan_deg":0.0,"servo_tilt_deg":0.0,"fw":"1.1.0"}`.
  GPIO2 LED: off = disarmed, solid = armed, ~10 Hz blink = relay on. Because boot commands 0°/0°, make sure the mechanism is clear before powering the ESP32/buck with horns fitted.
- Serial command syntax, PWM mapping and responses are documented in `docs/serial_protocol.md`; the laptop client is `software/orion/fire.py`, and `ServoRig` in `software/orion/servos.py` shares that same `FireLink`.

## 4. Connect hardware and run disarmed tracking first

Only the ESP32 serial port and the webcam are connected to the laptop (no servo adapter). Typical Linux ESP32 port is `/dev/ttyUSB0` (or `/dev/ttyACM0` on some boards); macOS uses `/dev/cu.usbserial-*`/`/dev/cu.wchusbserial*`; Windows uses `COMx`. Give your user serial permission (e.g. `dialout` group) and ensure no serial monitor is holding the port. Reset the ESP32 and let the boot banner print before starting `orion run`.

Before the servos and buck are wired, verify the 5 V 5 A buck output is **5.0 V** with a meter and that battery negative, buck GND, ESP32 GND, relay logic GND and both servo grounds share the common ground star described in `hardware/wiring.md`.

```bash
# tracking only, NO firing (no --arm): verify camera, aim and search for 10-20 s
PYTHONPATH=software python3 -m orion run \
  --fire-port /dev/ttyUSB0 --camera 0 \
  --config orion_calibration.json --telemetry-every 30
```

`run` always sends `STOP` at startup, marks the software servo rig enabled, and sends `SERVO 0.00 0.00` to centre both servos. Each loop then runs: camera frame → detector → tracker → send clamped/sign-adjusted `SERVO` command over the shared ESP32 link → periodic heartbeat → optional `FIRE` (only with `--arm`). On clean exit or Ctrl-C it calls `STOP`/disarms; on serial/servo/heartbeat errors it disarms, attempts `STOP`, and exits with code 1 (or 130 if interrupted during setup). **Stopping/disarming turns the relay off but leaves servo PWM active at the last aim** — use the master switch/E-stop/mechanical restraint when motion must be made safe. Never start with `--arm` until the checks in `docs/safety.md` and `docs/assembly.md` section 5 have passed.

Hardware run options:

| Option | Meaning |
|---|---|
| `--config PATH` | JSON partial/full override loaded over `SystemConfig`; unknown keys rejected |
| `--fire-port PORT` | ESP32 USB serial port for both relay and PWM servo commands (default `/dev/ttyUSB0`) |
| `--camera N` | OpenCV camera index (default 0) |
| `--arm` | Enable automatic firing; omit for dry tracking. This is the only way the laptop arms the ESP32. |
| `--frames N` | Stop after N frames (default infinite); `--fps F` overrides camera FPS |
| `--no-search` | Disable pan search sweep when target is lost |
| `--telemetry-every N` | Print a JSON telemetry line every N frames |

Then arm only in a cleared, protected range: add `--arm` (e.g. with `--frames 300` for a bounded test).

## 5. Servo neutral-centring calibration (mechanical)

The MG996R is an analog PWM servo with **no position feedback**. There are no servo IDs, baud rate, register map, torque-enable command or encoder zero ticks. `ServoConfig` has only geometry limits and direction signs: defaults pan −70…+70°, tilt −12…+20°, `pan_sign = +1`, `tilt_sign = +1`. **Calibration is mechanical centring of the horns at 0°/0° (1500 µs).**

1. Make sure the turret is clear to move through a small arc and the relay cannot fire (disarmed; magazine empty; motor power off or wheels clear). Keep hands clear while powering the servos, because boot/PWM centre drives both splines to 0°.
2. With the ESP32 and 5 V buck powered, run:

```bash
PYTHONPATH=software python3 -m orion calibrate \
  --fire-port /dev/ttyUSB0 --out orion_calibration.json
```

It sends `STOP`, then `SERVO 0.00 0.00` (1500 µs on both channels), and writes JSON similar to:

```json
{
  "servos": {"pan_min_deg": -70.0, "pan_max_deg": 70.0,
             "tilt_min_deg": -12.0, "tilt_max_deg": 20.0,
             "pan_sign": 1, "tilt_sign": 1},
  "note": "MG996R PWM servos have no position feedback; horns must be fitted while centred at 0 deg."
}
```

`pyserial` and the live ESP32/servos are required. If you use `--config`, its limits/signs are loaded and the resulting calibration JSON is written.
3. At that powered 0°/0° centre pose, fit the pan servo horn and tilt servo horn/spline so the **barrel points forward (+Y)** and the **cradle is level** when the turret is at pan 0°, tilt 0°. Fasten the horn screws. Verify the wire exits without strain and the horns are fully seated on the splines.
4. Run small disarmed tracking/hand commands and confirm direction: positive pan should move according to your convention; positive tilt should raise the muzzle (image-y is inverted in the tracker). If a joint drives the wrong way, set `pan_sign` or `tilt_sign` to `-1` in JSON config. If the mechanical centre is slightly off, adjust `SERVO_PAN_TRIM_US` / `SERVO_TILT_TRIM_US` in `firmware/include/orion_config.h` and reflash; trim is not a runtime JSON setting.
5. Software hard-clamps pan to **±70°** and tilt to **−12°…+20°** in `load_config()` and again in `ServoRig`; inverted min/max ranges raise `ValueError`. These are software limits only: check by hand and at low speed that the wires, chute and magazine clear over the full range, and add physical stops if desired. Avoid cable wrap; there is no slip ring, and ±70° leaves ~10° margin to each end of the assumed ~159–160° MG996R usable rotation. Do not rely on servo stall to limit travel.

`ServoRig.read_angles()` returns the last **commanded** angles, not measured positions. After a power loss, mechanical bump or servo overload the real pose may differ; there is no closed-loop position feedback to detect that.

## 6. Camera and target tuning

- `hardware/printed_target_A4.pdf` prints at 100% on A4 (solid orange disk Ø124 mm, RGB ≈ (224,106,0)). The default detector (`CameraConfig`) expects OpenCV BGR input, converts to HSV and thresholds:
  - `hsv_lower = [5, 110, 110]`, `hsv_upper = [25, 255, 255]` (OpenCV hue 0–179).
  - Largest orange contour only; must be between `min_area_px = 400` and `max_area_fraction = 0.25` of frame; confidence = 0.5 × circularity + 0.5 × min(1, area/(4×min_area)); tracker ignores detections below `min_detection_confidence = 0.35`.
- 1280 × 720, 30 fps default. If your printed orange reads too dull under club lighting or your webcam white balance drifts, adjust HSV bounds in JSON config and re-test disarmed; avoid orange clothing/backgrounds and direct glare. The paper target should be flat and evenly lit.
- Simulated FOV defaults are 60° horizontal / 36° vertical for the demo only; real aim is closed-loop on image error, so exact FOV is not required for tracking. PID gains in `ControlConfig` (`pan_kp 55`, `pan_kd 2.5`, `tilt_kp 40`, `tilt_kd 2.0`, max rates 100/70 deg/s, deadbands 0.015/0.02, lock tolerances 0.06/0.08 normalized error, dwell 0.6 s) are starting values needing field tuning. With MG996R deadband/speed and real inertia, start with lower rates/gains if the aim overshoots or chatters; keep lock tolerances so a locked target is genuinely centred.

## 7. Configuration JSON overrides

`load_config()` starts from dataclass defaults in `software/orion/config.py` and deep-applies a JSON object. Only include keys you want to change. Example `orion_config.json`:

```json
{
  "servos": {"pan_min_deg": -70.0, "pan_max_deg": 70.0,
             "tilt_min_deg": -12.0, "tilt_max_deg": 20.0,
             "pan_sign": 1, "tilt_sign": 1},
  "fire": {"port": "/dev/ttyUSB0", "baudrate": 115200,
           "heartbeat_interval_s": 0.25, "command_timeout_s": 0.35,
           "relay_pulse_ms": 600, "fire_interval_s": 1.5},
  "camera": {"index": 0, "width": 1280, "height": 720, "fps": 30,
             "hsv_lower": [5, 110, 110], "hsv_upper": [25, 255, 255]},
  "control": {"pan_kp": 55.0, "pan_ki": 0.0, "pan_kd": 2.5,
              "tilt_kp": 40.0, "tilt_ki": 0.0, "tilt_kd": 2.0,
              "lock_dwell_s": 0.6, "lost_timeout_s": 0.4, "search_rate_deg_s": 18.0}
}
```

`servos.pan_min_deg/pan_max_deg` and `tilt_min_deg/tilt_max_deg` are clamped to the CAD limits (−70..70, −12..20) on load; if min ≥ max after clamping, `load_config()` raises `ValueError`. `pan_sign`/`tilt_sign` are normalised to ±1. There is no `servos.port`, baud, ID or tick-zero field. Keep `fire.heartbeat_interval_s` well below the firmware 1.5 s watchdog (default 0.25 s) and `command_timeout_s` (0.35 s) practical for your USB link.

## 8. Control and safety logic (what the code actually enforces)

1. **Startup:** controller `armed=False`; `run` does not arm unless `--arm` is passed. After `STOP` and servo centring, `OrionController.arm()` sends protocol `ARM`, checks `ok`, sets local armed state and starts heartbeat timing. Any failure raises `ControllerError` and leaves disarmed.
2. **Aim loop:** each frame detector output → `TargetTracker.update(now, detection, width, height)`. Normalized errors `ex=(cx-w/2)/(w/2)`, `ey=(cy-h/2)/(h/2)`; deadband zeroes small errors; PID outputs are clamped rates; image-y-down means tilt rate is negated relative to `ey`. Software stops integrating when output saturates (conditional anti-windup). The resulting logical pan/tilt is sent as one `SERVO` command every step over the shared ESP32 link (clamped to limits, signs applied).
3. **Lock:** target must be visible (`confidence >= 0.35`) and inside `|ex| <= 0.06`, `|ey| <= 0.08` continuously for **0.6 s**; any off-target or invisible frame resets lock. `FIRE` requires local armed, locked, no shot within 1.5 s. After each shot, lock is reset so a fresh 0.6 s dwell is required even if the target stayed centred.
4. **Lost target/search:** after 0.4 s without a visible target, pan sweeps at 18°/s within **±70°** reversing at limits and tilt drifts toward +3°; any detection cancels search. `--no-search` holds the last aim.
5. **Heartbeat/fire transport:** `HB` is sent every 0.25 s whenever healthy; `SERVO` is sent every frame and also refreshes the firmware watchdog. `FIRE` is sent only when criteria are met. A rejected `FIRE` (busy/cooldown/not armed) is logged and not counted; a `not_armed` or `watchdog_timeout` rejection clears local arm state. Transport errors (timeout, bad JSON, serial failure) attempt `STOP`, disarm and raise `ControllerError`.
6. **Servo failures and limits:** `ServoRig.command()` is synchronous over the shared serial link; an ESP32 rejection raises `ServoCommandError`, and any command/serial exception disarms, attempts `STOP`, and raises `ControllerError`. There is **no actual-position feedback, current sensing, temperature sensing or torque-enable control**: `read_angles()` only echoes the last commanded angle. If a servo browns out, binds, slips a horn or loses its 5 V rail, software may not know. The ESP32 watchdog cuts the relay and disarms but **keeps outputting the last servo PWM**, so the servos stay energised/holding their last aim as long as power is present; `STOP`/`DISARM` likewise do not cut servo power. Boot/reset centres both servos to 0°/0°. There are no hardware limit switches; mechanical stops/cable routing are the builder's responsibility.
7. **Exit:** `OrionController.run()` always calls `stop()` in `finally`; `run` catches Ctrl-C and `__main__` closes the servo rig, the shared fire link and the camera in nested `finally` blocks. A clean run leaves the relay off/disarmed; servo PWM remains at its last commanded aim until the ESP32/servo power is removed or reset.

## 9. Module reference

| File | Notes |
|---|---|
| `orion/config.py` | Dataclasses `ServoConfig` (limits/signs only), `FireConfig`, `CameraConfig`, `ControlConfig`, `SystemConfig`; JSON loader, geometry clamps and inverted-range rejection |
| `orion/protocol.py` | PWM constants/helpers (`angle_to_pulse_us`, `pulse_us_to_duty`, `clamp`, `format_servo_command`, `ProtocolError`); no bus packet framing |
| `orion/servos.py` | `ServoRig` over the shared ESP32 link: clamp/sign, `command`, `center`, `enable` flag, last-commanded `read_angles`, `ServoCommandError` |
| `orion/fire.py` | `SerialLineTransport` (pyserial line reader), `FireLink` JSON command client incl. `servo`/`servo_command` |
| `orion/vision.py` | `Camera` (OpenCV), `detect_orange_target`, `TargetDetection` |
| `orion/tracker.py` | `PID`, `TargetTracker`, `ControlState` |
| `orion/controller.py` | `OrionController`, `StepResult`, `ControllerError` |
| `orion/sim.py` | `VirtualClock`, `SimServoRig`, `SimCamera`, `SimFireLink`, `sim_detector`, `run_demo` |
| `orion/calibrate.py` | Mechanical centre helper (`STOP` + `SERVO 0 0`) and limits/signs JSON writer |
| `orion/__main__.py` | CLI `demo`, `run`, `calibrate`, `--version` (software version 1.1.0) |
