# ORION — Serial Protocols and API Reference

Two independent serial links exist:

1. **Laptop ↔ ESP32** — ASCII newline commands, one JSON object response per line, USB CDC at **115200 8N1**.
2. **Laptop ↔ STS3215 servos** — Feetech half-duplex TTL packet bus via a USB-to-bus adapter, assumed **1,000,000 bps**, servo IDs 1 (pan) and 2 (tilt).

## 1. ESP32 fire-controller protocol (newline ASCII + JSON)

Source of truth: `firmware/src/main.cpp`, `firmware/include/relay_fsm.h`, client `software/orion/fire.py`.

- Send one command per line (`\n` or `\r` line ending). Leading/trailing spaces/tabs/CR/LF are trimmed; commands are matched case-insensitively after uppercasing.
- Every syntactically valid command produces exactly one JSON line. A boot banner is emitted once on startup (`cmd:"BOOT"`, `state:"DISARMED"`, `relay:false`). Wait for/ignore the banner in raw serial tests; `FireLink` sends a command and reads the next JSON response, so reset the ESP32 **before** starting `orion run` (or open/close a terminal and allow boot to finish).
- Maximum input line buffer: 95 characters (`RX_LINE_MAX 96` including NUL). Overlong lines are discarded and answered with `{"ok":false,"cmd":"LINE","detail":"too_long",...}` without executing anything.

### 1.1 Commands

| Command | Effect | Typical `ok` / `detail` |
|---|---|---|
| `HB` | Refresh host watchdog; relay unchanged | `true`, `heartbeat` |
| `PING` | Refresh watchdog; liveness check | `true`, `pong` (also used by client `ping`) |
| `STATUS` | Refresh watchdog; report state | `true`, `status` |
| `ARM` | Set watchdog fresh, set state ARMED (relay stays off) | `true`, `armed` |
| `DISARM` | Relay off immediately, state DISARMED, refresh watchdog | `true`, `disarmed` |
| `STOP` | Emergency software stop: relay off, disarm, refresh watchdog | `true`, `stopped_disarmed` |
| `FIRE` | If armed, watchdog fresh, relay off and cooldown complete: relay ON for `pulse_ms` (default 600 ms), refresh watchdog; otherwise reject | `true`, `relay_on`; rejects below |
| `PULSE <ms>` | Set pulse width 250–2000 ms on success and refresh watchdog; no effect/refresh if invalid | `true`, `pulse_updated`; or `false`, `range_250_2000` / `missing_ms` |
| `HELP` | Refresh watchdog; list commands in `detail` | `true`, `HB ARM DISARM FIRE STOP STATUS PING PULSE<ms>` |
| any other token | No watchdog refresh | `false`, `unknown_command` (`cmd:"UNKNOWN"`) |

`FIRE` rejection details: `not_armed` (state was DISARMED), `busy_relay_on` (already in a pulse; includes commanded state), `cooldown_or_watchdog` (armed but cooldown not reached or watchdog stale; in the watchdog case `fsm.fire()` first disarms and returns false, so state becomes DISARMED). Invalid/unknown commands and out-of-range `PULSE` do **not** refresh the heartbeat; valid `HB/PING/STATUS/ARM/DISARM/STOP/HELP`, successful `FIRE` and accepted `PULSE` do.

### 1.2 JSON response schema

Example successful `FIRE` response (pretty-printed here; firmware emits one compact line):

```json
{
  "ok": true,
  "cmd": "FIRE",
  "state": "ARMED",
  "relay": true,
  "cooldown_ms": 0,
  "pulse_left_ms": 600,
  "fire_count": 1,
  "pulse_ms": 600,
  "watchdog_ok": true,
  "uptime_ms": 12450,
  "fw": "1.0.0",
  "detail": "relay_on"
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
| `fw` | Firmware version string |
| `detail` | Human/machine-readable result detail |

### 1.3 Timing and state machine

Compile-time defaults (`firmware/include/orion_config.h`):

- `FIRE_PULSE_MS 600` — relay ON duration per accepted `FIRE` (then forced OFF).
- `FIRE_COOLDOWN_MS 700` — cooldown starts when the relay turns OFF, so minimum accepted FIRE period is 1,300 ms with default settings. `RelayFsm::update(now)` runs every main-loop iteration (~5 ms) and enforces pulse end, cooldown, and watchdog.
- `HOST_WATCHDOG_MS 1500` — while armed, if no valid command/heartbeat arrives for >1500 ms, `update()` turns relay off, disarms, and applies cooldown. `orion` sends `HB` every 250 ms.
- Boot state is always `DISARMED`, relay inactive; GPIO2 LED reflects off/solid/blink as described in `docs/software.md`.
- `PULSE` can change pulse width 250–2000 ms; software still enforces its own 1.5 s firing interval, so shorter firmware pulses do not increase the laptop-side fire rate. Firmware cooldown remains 700 ms.

Timing example with defaults: arm at t=0; `FIRE` accepted at t=100 ms → relay ON until t=700 ms; cooldown ends at t=1400 ms; next `FIRE` accepted at or after t=1400 ms provided watchdog fresh, armed, and relay off. A second `FIRE` during ON gets `busy_relay_on`; between OFF and cooldown end gets `cooldown_or_watchdog`.

### 1.4 Client behavior (`software/orion/fire.py`)

- `SerialLineTransport` opens pyserial with timeout; `write_line` sends `<cmd>\n`; `read_line` buffers until `\n`, skips blank lines, enforces per-command timeout (default 0.35 s).
- `FireLink.command(cmd, raise_on_reject=True)` writes/reads one JSON object, validates it is a dict with `ok`; sets `last_status`. Rejected commands raise `FireCommandError` carrying `.command` and `.response`; timeout/malformed JSON raises `FireLinkError`.
- Methods: `heartbeat()`, `ping()`, `status()`, `arm()`, `disarm()`, `stop()`, `fire()`, `set_pulse_ms(ms)`, `close()`. `heartbeat()` passes `raise_on_reject=False`; all others raise on rejection.
- **Raw bench examples** (using a serial terminal at 115200, or `pio device monitor`):

```
> STATUS
< {"ok":true,"cmd":"STATUS","state":"DISARMED","relay":false,...}
> ARM
< {"ok":true,"cmd":"ARM","state":"ARMED","relay":false,...}
> FIRE
< {"ok":true,"cmd":"FIRE","state":"ARMED","relay":true,"pulse_left_ms":600,...}
> STATUS
< {"ok":true,"cmd":"STATUS","state":"ARMED","relay":true,...}
> STOP
< {"ok":true,"cmd":"STOP","state":"DISARMED","relay":false,...}
```

Wait for the 600 ms pulse/700 ms cooldown between manual `FIRE` tests. Check relay contact closure with a meter **before** connecting the 12 V motor path.

## 2. STS3215 serial-bus protocol (assumed register map)

Source: `software/orion/protocol.py`, `software/orion/servos.py`. This implements the common Feetech packet format but the exact STS3215 memory map and baud must be confirmed in your servo's manual/vendor software before enabling torque.

### 2.1 Physical/transport assumptions

- 3-pin half-duplex TTL bus from the USB adapter: VCC, GND, DATA (verify pin order!); daisy-chain adapter → pan ID 1 → tilt ID 2.
- Baud **1,000,000** default (`ServoConfig.baudrate`). Some servos ship at a different baud; change in JSON config or vendor tool.
- Adapter may echo transmitted bytes; `ServoBus._read_status()` discards an exact echo of the sent packet before scanning for a status frame. Read timeout default 50 ms.
- Servo power comes from the fused 12 V branch via the adapter DC terminal (only for 12 V-rated STS3215; verify variant).

### 2.2 Packet format

```
Request: FF FF ID LEN INST PARAM... CHECKSUM
Status:  FF FF ID LEN ERROR PARAM... CHECKSUM
LEN    = number of bytes after LEN, including INST/ERROR, PARAMs and CHECKSUM = len(PARAM or ERROR+PARAM)+2
CHECKSUM = ~(ID + LEN + INST_or_ERROR + sum(PARAM)) & 0xFF   (over bytes from ID through last PARAM)
```

- Header `0xFF 0xFF`; servo IDs 0–253; broadcast ID `0xFE`; LEN min 2.
- Instructions used: `PING=0x01`, `READ=0x02`, `WRITE=0x03`, `SYNC_WRITE=0x83` (also constants for `REG_WRITE=0x04`, `ACTION=0x05`, `SYNC_READ=0x82`).
- Status frames have `ERROR` byte at offset 4 and `PARAM` starting offset 5; parser scans past garbage, validates checksum and expected ID.
- Position data is 2-byte little-endian unsigned 0..4095. Angle conversion: `ticks = round(zero_ticks + sign * angle_deg/360 * 4096) mod 4096`; inverse uses wrapped signed delta from zero. Default zero 2048, sign +1, 4096 ticks/turn.

### 2.3 Assumed memory table

| Register | Address | Size | Use in ORION |
|---|---:|---:|---|
| Torque_Enable | 40 (0x28) | 1 byte | `ServoRig.enable(True/False)` sync-writes 1/0 to IDs 1 and 2 |
| Goal_Position | 42 (0x2A) | 2 bytes LE | `ServoRig.command()` sync-writes clamped pan/tilt ticks |
| Present_Position | 56 (0x38) | 2 bytes LE | `ServoRig.read_raw_positions()` used by `calibrate` |

Do not write torque enable before verifying the register map, mechanical clearance and calibration; a wrong address could write an unrelated parameter.

### 2.4 Example frames

- Ping servo ID 1: `FF FF 01 02 01 FB` (checksum `~(0x01+0x02+0x01) & 0xFF = 0xFB`).
- Read Present_Position (addr 56 = 0x38, 2 bytes) from ID 1: `FF FF 01 04 02 38 02 BE`.
- Sync-write Goal_Position = 2048 (0x0800 → bytes `00 08`) to IDs 1 and 2: `FF FF FE 0A 83 2A 02 01 00 08 02 00 08 35`.
- Expected sync-write acknowledgment: none (broadcast sync write); `ServoBus.sync_write()` writes and waits `delay_s` (0.5 ms default). `write_register`/`read_register` expect a status frame from the addressed ID.

Exact layouts, checksum, echo skipping and clamping are covered by `software/tests/test_protocol.py`. `ServoRig` returns `(pan_ticks, tilt_ticks)` from `command()` after clamping to `pan_min/max` and `tilt_min/max`; `ticks_for`/`angles_for` expose conversion; `read_angles()` reads both present positions and maps through current zero/sign.
