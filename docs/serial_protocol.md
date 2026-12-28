# ORION — Serial Protocol, PWM Mapping and Client API

ORION has **one serial link**: **laptop ↔ ESP32 over USB CDC at 115200 8N1** (ASCII newline commands, one JSON object response per line). The ESP32 directly generates the PWM signals for both **MG996R** servos on GPIO18 (pan) and GPIO19 (tilt), so servo commands travel over the same link as relay commands. There is **no separate USB servo adapter or second serial link**.

## 1. ESP32 controller protocol (newline ASCII + JSON)

Source of truth: `firmware/src/main.cpp`, `firmware/include/relay_fsm.h`, `firmware/include/servo_pwm.h`, `firmware/include/orion_config.h`, client `software/orion/fire.py`.

- Send one command per line (`\n` or `\r` ending). Leading/trailing spaces/tabs/CR/LF are trimmed; the first token is matched case-insensitively after uppercasing.
- Every command produces one compact JSON line. A boot banner is emitted once on startup (`cmd:"BOOT"`); `FireLink` sends a command and reads the next JSON response, so reset the ESP32 **before** starting `orion run` (or wait for boot to finish).
- Maximum input line buffer: 95 characters (`RX_LINE_MAX 96` including NUL). Overlong lines are discarded and answered with `{"ok":false,"cmd":"LINE","detail":"too_long",...}` without executing anything.
- `SERVO` parses **exactly two** numeric arguments (stricter than the single-argument commands). Missing, extra or non-numeric tokens are rejected.

### 1.1 Commands

| Command | Effect | Typical `ok` / `detail` |
|---|---|---|
| `HB` | Refresh host watchdog; relay and PWM unchanged | `true`, `heartbeat` |
| `PING` | Refresh watchdog; liveness check | `true`, `pong` |
| `STATUS` | Refresh watchdog; report relay + last commanded servo fields | `true`, `status` |
| `ARM` | Refresh watchdog; set state ARMED (relay stays off, PWM unchanged) | `true`, `armed` |
| `DISARM` | Relay off immediately, state DISARMED, refresh watchdog; **servo PWM unchanged** | `true`, `disarmed` |
| `STOP` | Emergency software stop: relay off, disarm, refresh watchdog; **servo PWM unchanged** | `true`, `stopped_disarmed` |
| `FIRE` | If armed, watchdog fresh, relay off and cooldown complete: relay ON for `pulse_ms` (default 600 ms), refresh watchdog; otherwise reject | `true`, `relay_on`; rejects below |
| `PULSE <ms>` | Set pulse width 250–2000 ms on success and refresh watchdog; no effect/refresh if invalid | `true`, `pulse_updated`; or `false`, `range_250_2000` / `missing_ms` |
| `SERVO <pan_deg> <tilt_deg>` | Validate two finite numbers against pan **−70…+70°** and tilt **−12…+20°**; if valid, update both PWM channels and last-commanded fields; refresh watchdog after numeric parse | `true`, `servo_set`; rejects below |
| `HELP` | Refresh watchdog; list commands in `detail` | `true`, `HB ARM DISARM FIRE STOP STATUS PING PULSE<ms> SERVO<pan><tilt>` |
| any other token | No watchdog refresh | `false`, `unknown_command` (`cmd:"UNKNOWN"`) |

`SERVO` rejection details: `missing_pan_tilt` (no arguments), `bad_numbers` (non-numeric/extra tokens or non-finite values), `pan_out_of_range` (outside −70…+70°), `tilt_out_of_range` (outside −12…+20°), `pulse_out_of_range` (computed pulse outside 500–2500 µs, e.g. due to trim). On rejection, **neither PWM channel nor the last-commanded angles/pulse fields change**. A syntactically valid two-number `SERVO` command refreshes the watchdog before the finite/range check; malformed/missing-argument `SERVO` does not.

`FIRE` rejection details: `not_armed` (state was DISARMED), `busy_relay_on` (already in a pulse), `cooldown_or_watchdog` (armed but cooldown not reached or watchdog stale; in the stale-watchdog case `fsm.fire()` runs `update()` first, which cuts the relay and disarms, so state becomes DISARMED). Invalid/unknown commands, missing/malformed `SERVO`, and out-of-range `PULSE` do not refresh the heartbeat; valid `HB/PING/STATUS/ARM/DISARM/STOP/HELP`, accepted `FIRE`, accepted `PULSE` and numerically parsed `SERVO` do.

### 1.2 JSON response schema

Example successful `SERVO` response (pretty-printed here; firmware emits one compact line; `fw` is `1.1.0` in this revision):

```json
{
  "ok": true,
  "cmd": "SERVO",
  "state": "DISARMED",
  "relay": false,
  "cooldown_ms": 0,
  "pulse_left_ms": 0,
  "fire_count": 0,
  "pulse_ms": 600,
  "watchdog_ok": true,
  "uptime_ms": 12450,
  "servo_pan_deg": 12.5,
  "servo_tilt_deg": 3.0,
  "servo_pan_us": 1639,
  "servo_tilt_us": 1533,
  "fw": "1.1.0",
  "detail": "servo_set"
}
```

| Field | Meaning |
|---|---|
| `ok` | Command accepted (`true`) or rejected (`false`) |
| `cmd` | Command name (`BOOT`, `UNKNOWN`, `LINE`, etc.) |
| `state` | `ARMED` or `DISARMED` |
| `relay` | Firmware's commanded relay state (`true` = GPIO asserted active). Does **not** prove contact closed, motor running, or E-stop released. |
| `cooldown_ms` | Remaining cooldown before next `FIRE` may be accepted (0 if ready) |
| `pulse_left_ms` | If relay on, remaining pulse time; else 0 |
| `fire_count` | Accepted `FIRE` pulses since boot (not successful BB launches!) |
| `pulse_ms` | Current configured pulse width |
| `watchdog_ok` | Host heartbeat fresh at response time |
| `uptime_ms` | `millis()` at processing (uint32; wraps after ~49.7 days) |
| `servo_pan_deg`, `servo_tilt_deg` | Last **commanded** logical pan/tilt angles in degrees; not measured positions |
| `servo_pan_us`, `servo_tilt_us` | Last applied PWM high times in microseconds (rounded to nearest µs) |
| `fw` | Firmware version string (`1.1.0`) |
| `detail` | Human/machine-readable result detail |

The startup banner is shorter and has no relay timing/servo pulse fields:

```json
{"ok":true,"cmd":"BOOT","state":"DISARMED","relay":false,"servo_pan_deg":0.0,"servo_tilt_deg":0.0,"fw":"1.1.0"}
```

### 1.3 Timing, watchdog and PWM behaviour

Compile-time defaults (`firmware/include/orion_config.h`):

- `FIRE_PULSE_MS 600` — relay ON duration per accepted `FIRE` (then forced OFF).
- `FIRE_COOLDOWN_MS 700` — cooldown starts when the relay turns OFF, so minimum accepted FIRE period is 1,300 ms with default settings. `RelayFsm::update(now)` runs every main-loop iteration (~5 ms delay) and enforces pulse end, cooldown and watchdog.
- `HOST_WATCHDOG_MS 1500` — while armed, if no valid command/heartbeat arrives for >1500 ms, `update()` turns the relay off, disarms and applies cooldown. `orion` sends `HB` every 250 ms (plus a `SERVO` command every frame, which also refreshes the watchdog).
- Boot state is always `DISARMED`, relay inactive. `setup()` starts 50 Hz LEDC PWM on GPIO18/19 and immediately commands **pan 0° / tilt 0° = 1500 µs** on both channels. GPIO2 LED reflects off/solid/blink as described in `docs/software.md`.
- **Servo output is independent of the relay state machine:** watchdog timeout, `DISARM`, `STOP` and relay pulse end only affect the relay/disarmed state. The LEDC timers continue outputting the last commanded pulses, so analog MG996R servos stay energised and hold their last aim while ESP32/buck power is present. They do not move to a safe angle on watchdog; only power loss, PWM loss or an ESP32 reset (which re-centres to 0°/0°) changes that. Do not treat `STOP` or watchdog as a servo power cut — use the master switch/E-stop/mechanical restraint when the turret must be made safe.
- `PULSE` can change pulse width 250–2000 ms; software still enforces its own 1.5 s firing interval, so shorter firmware pulses do not increase the laptop-side fire rate. Firmware cooldown remains 700 ms.

Timing example with defaults: arm at t=0; `FIRE` accepted at t=100 ms → relay ON until t=700 ms; cooldown ends at t=1400 ms; next `FIRE` accepted at or after t=1400 ms provided watchdog fresh, armed, and relay off. A second `FIRE` during ON gets `busy_relay_on`; between OFF and cooldown end gets `cooldown_or_watchdog`.

### 1.4 Client behaviour (`software/orion/fire.py`)

- `SerialLineTransport` opens pyserial with timeout; `write_line` sends `<cmd>\n`; `read_line` buffers until `\n`, skips blank lines, enforces per-command timeout (default 0.35 s).
- `FireLink.command(cmd, raise_on_reject=True)` writes/reads one JSON object, validates it is a dict with `ok`; sets `last_status`. Rejected commands raise `FireCommandError` carrying `.command` and `.response`; timeout/malformed JSON raises `FireLinkError`.
- Methods: `heartbeat()`, `ping()`, `status()`, `arm()`, `disarm()`, `stop()`, `fire()`, `set_pulse_ms(ms)`, `servo(pan_deg, tilt_deg)` / `servo_command(pan_deg, tilt_deg)`, `close()`. `heartbeat()` passes `raise_on_reject=False`; all others raise on rejection.
- **Raw bench examples** (serial terminal at 115200, or `pio device monitor`):

```
> SERVO 10.0 5.0
< {"ok":true,"cmd":"SERVO","state":"DISARMED","relay":false,...,"servo_pan_deg":10.0,"servo_tilt_deg":5.0,"servo_pan_us":1611,"servo_tilt_us":1556,...,"detail":"servo_set"}
> SERVO 71 0
< {"ok":false,"cmd":"SERVO","state":"DISARMED","relay":false,...,"detail":"pan_out_of_range"}
> STATUS
< {"ok":true,"cmd":"STATUS","state":"DISARMED","relay":false,...}
> ARM
< {"ok":true,"cmd":"ARM","state":"ARMED","relay":false,...}
> FIRE
< {"ok":true,"cmd":"FIRE","state":"ARMED","relay":true,"pulse_left_ms":600,...}
> STOP
< {"ok":true,"cmd":"STOP","state":"DISARMED","relay":false,...}
```

Wait for the 600 ms pulse/700 ms cooldown between manual `FIRE` tests. Check relay contact closure with a meter **before** connecting the 12 V motor path, and verify PWM pulse widths/frequency with a scope or servo tester before fitting the horns/loading the mechanism.

## 2. PWM servo mapping and software API

Source: `software/orion/protocol.py`, `software/orion/servos.py`, `software/orion/calibrate.py`, `software/orion/config.py`; firmware counterpart `firmware/include/servo_pwm.h`.

### 2.1 Physical PWM interface

- Both MG996R servos use standard 3-wire hobby PWM: brown/black = GND, red = VCC from the **5 V 5 A buck** (set/verify 5.0 V), orange/yellow = signal from the ESP32.
- **Pan:** GPIO18; **tilt:** GPIO19. Both driven by ESP32 LEDC at **50 Hz**, 16-bit resolution, nominal **500–2500 µs** pulse range with **1500 µs = 0°**.
- Scaling: **`2000/180 = 11.111… µs/°`** (`SERVO_US_PER_DEG`), i.e. 0° = 1500 µs, +90° = 2500 µs, −90° = 500 µs. Firmware applies optional compile-time `SERVO_PAN_TRIM_US` / `SERVO_TILT_TRIM_US` offsets (default 0) and rejects pulses outside 500–2500 µs.
- Duty formula: `duty = round(pulse_us / 20000 µs × (2^16 − 1))`; examples: 1500 µs → 4915, 2500 µs → 8192 (out of 65535). At 50 Hz the LEDC write resolution is about 0.305 µs/count.
- Software configuration limits (also clamped in `load_config`): **pan −70°…+70°** (pulse endpoints ≈ 722 µs…2278 µs), **tilt −12°…+20°** (≈ 1367 µs…1722 µs). The pan span is 140°, leaving about 10° margin to each end of the assumed ~160° usable MG996R rotation. Both are software limits only; there are no limit switches or mechanical hard stops in the CAD.
- MG996R has **no position feedback**. The firmware's response fields report the last commanded angle and computed pulse, not encoder/tracker measurements.

### 2.2 `ServoRig` and calibration API

- `ServoRig.from_config(link, ServoConfig)` wraps the shared `FireLink`; it owns no serial handle and opens no port. `command(pan_deg, tilt_deg)` clamps finite logical angles to `pan_min_deg/pan_max_deg` and `tilt_min_deg/tilt_max_deg`, applies `pan_sign`/`tilt_sign` (±1) after clamping, formats `SERVO <pan:0.2f> <tilt:0.2f>`, sends it via `link.servo_command()` (or `link.command()`), raises `ServoCommandError` if the ESP32 replies `ok:false`, and stores the last commanded logical angles. Non-finite input raises `ValueError`.
- `enable(True/False)` only records a local software tracking flag — analog servos have no torque-enable register; they hold while PWM is present. `center()` sends `SERVO 0.00 0.00`. `read_angles()` returns `last_angles` (last commanded values, initialized `(0.0, 0.0)`), **not** measured positions. `close()` does not close the shared serial link.
- `software/orion/calibrate.py`: `center_servos(link)` sends `STOP` followed by `SERVO 0.00 0.00` (1500 µs centre on both channels). `run_calibration()` uses the single ESP32 serial port, writes a JSON object with `servos` (`pan_min_deg`, `pan_max_deg`, `tilt_min_deg`, `tilt_max_deg`, `pan_sign`, `tilt_sign`) and a note that horns must be fitted while centred at 0°. There are no servo IDs, bus baud rate, register addresses, torque registers or tick conversions.

Example pulse calculations (trim 0):

| Logical angle | Pulse | Duty (50 Hz, 16-bit) |
|---:|---:|---:|
| 0° | 1500 µs | 4915 |
| +70° pan | 2277.8 → 2278 µs | 7464 |
| −70° pan | 722.2 → 722 µs | 2366 |
| +20° tilt | 1722.2 → 1722 µs | 5643 |
| −12° tilt | 1366.7 → 1367 µs | 4479 |

PWM helpers, formatting, limits, signs and rejection paths are exercised by `software/tests/test_protocol.py`; firmware pulse mapping is covered by assertions in `firmware/test/test_relay_fsm.cpp` (written but not compiled in this environment — see `docs/testing_verification.md`).
