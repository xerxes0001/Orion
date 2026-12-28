# ORION — Safety Guide

> **ORION is a powered projectile launcher and rotating machine. It is not a toy and is not safety-certified.** Use only under adult/club supervision, with eye protection, a controlled range, and a hardware E-stop within reach. Read this entire file and `docs/design.md` before connecting a battery or loading BBs.

## 1. Projectile hazards

- **6 mm “hard” BBs can injure eyes, face, teeth and skin, and can ricochet.** Mandatory eye protection (impact-rated ANSI Z87.1 / EN 166 or better) for the operator and anyone in the area. Consider a face shield; bystanders should stay behind the firing line.
- **Never aim at people, pets or property.** Fire only at the printed target mounted on a rigid backstop/box that catches ricochets and spent BBs (cardboard box with towel/foam backing or a commercial BB trap). Ensure the full range and background are safe; BBs can travel well over 20 m/s and bounce unpredictably. Do not fire upward at the sky.
- **No physical trigger/gate:** the launcher can fire whenever the wheels spin with BBs in the gravity feed. Treat the muzzle as loaded after the magazine is filled. Keep hands, face and loose clothing/hair clear of the magazine, chute, barrel and flywheel nip whenever a battery is connected.
- **Use only 6 mm yellow hard plastic BBs** (as specified) in good condition; never metal, glass, steel, damaged/undersized BBs. Do not reuse deformed or dirty BBs.
- **Printed flywheels spin at high speed** (assumed 12k–18k RPM; unmeasured). Burst/fragment hazard exists, especially with cold, wet, brittle, under-filled or cracked PETG. Print flywheels 100% infill, inspect every session for cracks/white stress marks/chips, replace damaged wheels, and consider a **clear polycarbonate/acrylic guard** around the launcher (not modelled/included in BOM). Start with short 600 ms pulses and check vibration/noise; stop immediately if a wheel rubs, wobbles or cracks.
- **Pinch/crush points:** tilt yoke, pan bearing, motor shafts, flywheel nip. Keep fingers out; disconnect the battery before clearing jams, adjusting anything, changing BBs or reaching near moving parts. Motors can coast/heating; wait for them to stop.

## 2. Electrical and battery hazards

- **3S LiPo battery** stores high energy and can ignite/smoke if shorted, overcharged, over-discharged, punctured or overheated.
  - Use a compatible 3S balance charger (B3-type or better) on a non-flammable surface, never unattended, never in the turret; use a LiPo-safe bag/container where practical.
  - Check cell voltages/balance and pack swelling before use; dispose of damaged packs properly (do not puncture/trash).
  - Mount the low-voltage alarm (3.5 V/cell warning); stop and recharge/land when it alarms. Do not store the pack fully charged; storage ≈ 3.8 V/cell.
  - The 2200 mAh 25C pack can deliver far more current than the wiring/switch/relay can handle: **the 7.5 A main fuse is mandatory**, as is the 3 A servo branch fuse. Never bypass fuses or use a higher-rated fuse without checking wire/contact ratings. Keep battery + and − from shorting; XT60 connectors are polarised — do not force.
- **Motor 12 V and laptop/USB 5 V logistics are isolated.** Never connect 3S battery positive to the ESP32 5 V/3V3/GPIO or relay logic header. Keep the relay dry contacts (COM/NO) on the motor side only; relay module coil/logic from ESP32 5 V + GND.
- **Relay ratings and polarity:** use a relay module whose DC contact rating is ≥10 A at the motor voltage/current (planning minimum), and verify active-high/active-low trigger with a meter before connecting motors. A welded/stuck relay contact or shorted switch can leave motors running; the hardware E-stop and master switch are the ultimate means to remove motor power. Keep the battery accessible to pull/disconnect in an emergency. Consider a flyback diode/snubber and motor suppression capacitors if you observe relay arcing or resets (not included/tested).
- **E-stop limitations:** E-stop is a latching **normally closed** contact in series with the motor positive path. It cuts motor power independent of software/firmware, but the ESP32 cannot sense it (relay status = commanded only). Wire/solder it properly, strain-relieve wiring, test it before each session, and mount it where it can be reached instantly. It does not cut servo power or power to the ESP32/laptop.
- **Servos:** discharge/verify 12 V variant; if using 6–8.4 V STS3215 variants, add an appropriately rated DC-DC converter (not in BOM) before the adapter DC input. Never force stalled servos; software limits are not a certified safety function. Route servo cables with slack through pan/tilt range; no slip ring means ±120° pan software limit — exceeding it can tear cables. Verify signs and limits disarmed first.
- **Laptop/webcam:** keep liquids away; use a powered USB hub if needed; USB ports can reset under motor noise/EMI. Keep 12 V wiring twisted/short and away from camera/serial cables. Do not power motors from the laptop USB.

## 3. Firmware/software safeguards (defense in depth, not certification)

- Firmware boots **DISARMED** with relay OFF; only `FIRE` while ARMED, not busy, cooldown elapsed, and watchdog fresh asserts relay. 600 ms pulse, 700 ms cooldown, 1500 ms host watchdog; `STOP`/`DISARM` cut relay and disarm immediately. `PULSE` is hard-limited 250–2000 ms, but software still uses 1.5 s fire interval.
- Laptop software starts disarmed; `run` requires explicit `--arm`; fires only after 0.6 s lock dwell inside tolerances and enforces 1.5 s spacing plus a fresh dwell per shot. Loss of vision clears lock and searches; serial/heartbeat/servo-command errors call `STOP`/disarm and raise a stop error. On exit it calls `STOP`.
- **Known gaps / limits:** ESP32 firmware is **uncompiled/untested on hardware** in this delivery; host tests and simulation are not proof of hardware behavior. No current sensing, motor tachometer, jam sensor, E-stop feedback, thermal sensor, hardware limit switches or relay-contact feedback. A firmware hang/brown-out or floating relay input before `setup()` may leave relay state briefly undefined; test startup fail-safe with a meter (add a pull-down/relay module with defined inactive state if needed). Software limits/timing can be bypassed by bugs, serial noise or manual serial commands. Never rely on software alone.
- **Startup check before every armed session:** physical E-stop works, master switch works, relay off at reset, GPIO26 trigger polarity verified, wheels clear/undamaged, magazine empty during electrical checks, battery secure, all fasteners tight, camera target visible, pid tracking disarmed.

## 4. Operating procedure

**Pre-run**

1. Clear the firing line and secure downrange. Put on eye protection. Mount a BB-catching target/backstop; check no people/animals in the firing direction or ricochet path.
2. Inspect turret: flywheels for cracks/wobble, barrel/chute clear, wiring clear of pan/tilt/flywheel, E-stop released (closed) and testable, master switch OFF, battery charged/balanced and alarm connected.
3. Connect laptop USB (ESP32 + servo bus adapter + webcam) with battery OFF; verify firmware boot banner `DISARMED` and relay off; check servo/camera ports.
4. Run disarmed tracking (`orion run` without `--arm`) and confirm aim/search/lock. Verify the target is correctly detected and the muzzle points in a safe direction.
5. Only then connect the battery through the master switch, with the turret restrained/clear, magazine empty, and E-stop within reach. Test one pulse/hardware stop without BBs before loading.

**During**

- Keep hands/face away from the turret and muzzle. Do not touch the turret when armed or while wheels spin. Keep spectators behind the operator with eye protection.
- Watch for smoke, smell, unusual noise, flywheel vibration, chute jam, servo binding, LiPo alarm, hot motors/servos, loose wires. On any anomaly: hit **E-stop**, switch **master OFF**, disarm via `STOP`/Ctrl-C if possible, disconnect battery, wait for motion to stop before inspecting.
- Do not leave the armed turret unattended or powered while loading/adjusting targets. Re-run disarmed tests after any mechanical/software change. Avoid sustained firing; pulse/cooldown limits are short-duty assumptions — check motor/servo temperatures.

**After**

- Switch master OFF, disconnect battery, run `STOP`/exit software, unload BBs from magazine/chute/barrel, inspect flywheels/wiring/mounts, charge LiPo to storage voltage if needed, store battery safely away from children/pets.

## 5. Emergency and first aid

- **Unexpected firing / runaway:** press E-stop first (hardware NC breaks motor +), switch master OFF, disconnect battery. Do not grab the flywheels; wait for them to spin down.
- **Eye injury:** do not rub; flush with clean water/eye wash for at least 15 minutes if exposed to debris, seek medical attention immediately.
- **LiPo smoke/fire:** evacuate, raise alarm, use a LiPo-safe/extinguisher or sand if trained; do not handle a swelling/venting pack; move away and call emergency services if fire spreads. Do not use water on burning battery cells unless trained/appropriate for the situation.
- **Electrical burn/short:** disconnect power source; do not touch energised wiring; seek medical help for burns.
- **Jam or mechanical failure:** E-stop, master OFF, disconnect battery before clearing; never reach into the magazine/chute/nip while powered.

## 6. Legal, supervision and intended use

- Use only where legal and with permission of the venue/club; follow local laws and rules on projectile devices, public spaces and age restrictions. This is a supervised educational/robotics prototype, not a weapon or a certified safety device.
- Keep out of reach of children; do not let untrained users arm or operate. Do not modify it to launch metal, rigid or larger projectiles, or to increase energy beyond the design. The builder/operator is responsible for range safety, electrical safety and battery handling.
- If you add a flywheel guard, mechanical stops, current limiting, E-stop feedback or a physical safety disconnect, re-verify clearances and re-run the checks in `docs/testing_verification.md` before relying on them.
