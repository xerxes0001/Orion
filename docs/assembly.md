# ORION — Printing and Assembly Guide

> Read `docs/safety.md` first. Print/assemble with the battery disconnected. Hardware dimensions are assumptions from `cad/params.py`: measure the purchased STS3215, 6-inch turntable bearing, 608ZZ, 130 motors and relay module before final fastening.

## 1. Files and print list

- **Print files:** `cad/exports/stl/orion_<part>.stl` — one STL per unique part; min Z is already on the build plate and XY matches the installed orientation. **Total 17 pieces** (two splices, two flywheels).
- **Native CAD:** `cad/exports/step/parts/orion_<part>.step`, plus `cad/exports/step/orion_assembly.step` (zero pose) and `orion_assembly_articulated.step` (pan 35°, tilt +15°).
- **Manifest:** `cad/exports/manifest.json` (sizes, quantities, masses, materials, printers). Assumed printer bed: **220 × 220 × 250 mm**; check the club printer before slicing. If the bed is smaller, reorient/split parts in the slicer.
- **Source:** `cad/params.py` (dimensions), `cad/parts.py` (generators), `cad/assembly.py`, `cad/build.py`, `cad/checks.py` (verification).

| Part | Qty | Material | Mass each | Bounding box (mm) | Slicing note |
|---|---:|---|---:|---|---|
| `base_left` | 1 | PLA | 177.2 g | 120 × 200 × 6 | Flat as exported; 4–5 walls/30–40% infill |
| `base_right` | 1 | PLA | 178.3 g | 128 × 200 × 6 | Flat; alignment pins already on part |
| `base_splice` | 2 | PLA | 2.8 g | 64 × 12 × 3 | Flat |
| `bearing_clamp` | 1 | PLA | 35.3 g | 172 × 172 × 3 | Flat ring |
| `pan_servo_bracket` | 1 | PETG | 30.9 g | 66 × 66 × 18 | Flange on bed; verify STS3215 body fits pocket |
| `pan_deck` | 1 | PETG | 289.6 g | 150 × 150 × 40.5 | As exported needs supports inside tower; easier: flip in slicer so flat deck face is on bed and tower points up |
| `yoke_left` | 1 | PETG | 46.0 g | 16 × 46 × 104 | Tall; brim recommended; 608ZZ pocket is on outer face |
| `yoke_right` | 1 | PETG | 185.7 g | 42 × 46 × 111 | Tall; supports may be needed inside servo pocket; ream pocket to fit servo |
| `tilt_servo_cap` | 1 | PETG | 12.4 g | 4.6 × 48 × 60 | Flat plate |
| `cradle_frame` | 1 | PETG | 242.7 g | 90 × 118 × 186 | Upright as exported; use brim; tall mast, 4 walls |
| `launcher_sled` | 1 | PETG | 69.2 g | 64 × 80 × 48.5 | As exported; supports under horizontal overhangs if needed |
| `barrel` | 1 | PETG | 7.1 g | 16 × 44 × 16 | Best printed upright on one end with bore vertical; support/clean bore; exit fit |
| `flywheel` | 2 | PETG | 5.6 g | 9 × 26 × 26 | Print flat (axis vertical), **100% infill**, 4+ walls; ream Ø2.1 bore to shaft; inspect balance/cracks |
| `hopper_magazine` | 1 | PLA | 40.9 g | 36 × 30 × 90 | Upright on bottom flange; supports may be needed under rear flange; clear 7×7 channel |
| `feed_chute` | 1 | PETG | 15.0 g | 26 × 54 × 77.5 | Angled tube needs tree supports; sand/clear internal 7×7 channel thoroughly |

Suggested starting profile (tune to your printer): 0.2 mm layers, 0.4 mm nozzle, 4 perimeters, 30–40% infill, PETG 240–250 °C / bed 70–80 °C, PLA 205–215 °C / bed 55–60 °C. Flywheels must be printed solid and checked for concentricity; do not use brittle/infill-sparse wheels at 15,000 rpm. Clean all M3 holes (3.4 mm clearance, 2.8 mm pilot) with a 3 mm drill/reamer by hand; remove strings in the BB channels.

## 2. Tools and hardware

- Soldering iron, heat-shrink, wire strippers, multimeter, small screwdrivers, hex keys, side cutters, 3 mm drill bit, fine sandpaper/reamer, digital calipers.
- From `hardware/BOM.csv`: 2 × STS3215 12 V servos (IDs 1 and 2), USB bus adapter, ESP32 DevKit, 5 V relay module, 2 × 130 motors, 6" turntable bearing, 608ZZ, 3S LiPo + charger + alarm, fuses, switch, E-stop, M3 fasteners, 18/22 AWG wire, XT60, tape/ties, 6 mm BBs.
- Printed parts from section 1. Reference hardware envelopes in the CAD place the battery, relay and ESP32 on the static base; use foam tape/zip ties or simple brackets you make, and keep electronics below the rotating bearing/clamp.

## 3. Mechanical assembly

Follow this order so fasteners and wires stay accessible. Use `cad/exports/step/orion_assembly.step` as the visual reference; the STEP assembly shows reference boxes for servos, motors, bearing, battery, relay and ESP32.

### 3.1 Base and pan bearing

1. Press/insert four rubber feet at the corner foot positions (±100, ±78 mm) under the base halves. The four 20 × 6 mm foot cylinders are reference envelopes; adhesive rubber pads of similar diameter/height work.
2. Join `base_left` and `base_right` on a flat surface so the two Ø6 mm alignment pins on the right half enter the left-half sockets. Fit the two `base_splice` plates at the front and rear splice pockets (Y = ±93 mm) and fasten each with 4 × M3 screws into the underside hex nut traps (M3 × 10–12 mm; check screw length so it does not protrude above the splice).
3. Place the 6-inch turntable bearing centred on the base top (Z = 12 mm in CAD). Fit `bearing_clamp` over it with 6 × M3 screws at R = 79 mm every 60°, through the clamp into the base underside hex traps. Do **not** over-tighten; the clamp should retain the outer race without distorting the bearing. Confirm the bearing rotates freely by hand. Verify the real bearing OD/ID/height matches the CAD before tightening; if it differs, edit `cad/params.py` and re-export first.
4. `pan_servo_bracket` mounts centred on the base (its flange holes are at R = 27 mm on X/Y axes) with 4 × M3 screws into base nut traps. Install **pan servo ID 1** in the bracket pocket with its output shaft upward and its wire exiting through the +X notch. Do not force the servo; ream the PETG pocket if tight. Route its cable down through the base/service loop with enough slack for ±120° pan.

### 3.2 Pan deck, yoke and tilt stage

5. Place `pan_deck` over the pan servo; its tower seats over the bearing inner region and its centre clears the servo horn. Attach the 30 mm pan servo horn to the servo spline, then fasten the pan deck to the horn with 4 × M3 screws through the deck holes at R = 10 mm. Verify washer heads clear the tower/bearing and the deck rotates without rubbing the clamp or base electronics. If the printed tower does not grip the bearing inner race, add thin double-sided tape or a removable adhesive shim between tower bottom and bearing inner ring; the horn remains the drive.
6. Mount `yoke_left` and `yoke_right` on the deck at X = ±46..54 mm, feet at Y = ±14 mm; use 4 × M3 screws per yoke into the deck pilot holes (tap or use nuts under the deck if you prefer). Check both yokes are parallel and the cradle pivot axis is at Z = 138 mm.
7. Press the **608ZZ** bearing into the outer pocket of `yoke_left` (pocket opens outward at X = −54 mm; press from outside; do not crush the shield). Its inner bore will accept the Ø8 mm pivot pin on the left side of `cradle_frame`.
8. Insert **tilt servo ID 2** into the `yoke_right` pocket from the outer (+X) side, spline facing inward (−X), cable exiting toward the rear of the deck. Fit `tilt_servo_cap` over the pocket with 4 × M3 screws into the yoke pilot bosses. Check servo body fits without pinching the wire.
9. Fit the tilt servo horn and offer up `cradle_frame`: its left pivot pin should enter the 608ZZ bore while its right side horn mates the tilt servo spline. Fit the 4 × M3 horn screws through the right cradle side plate at R = 10 mm. The cradle should tilt freely by hand without binding. Software limits (−12°..+20°) are not mechanical stops; verify by hand that the cradle/chute/magazine clear the deck and servo cables through the full range. Add physical stop blocks or marks if you want hard protection against software/mechanical over-travel.

### 3.3 Launcher sled, motors and flywheels

10. Fasten `launcher_sled` to the cradle tray with 4 × M3 screws at (±26, 16 mm) and (±26, 80 mm). The sled holes are clearance 3.4 mm and the tray holes are 2.8 mm pilots; use M3 × 12 mm self-tapping screws or tap the tray pilots, checking that screws do not protrude into the mechanism below. The sled towers leave a central gap for the barrel and flywheels.
11. **Before mounting flywheels**, test each 130 motor with a bench supply/current limit and note which lead makes the shaft spin per your intended direction. Mount the **top 130 motor** in the upper sled cradle with its shaft pointing toward X = 0; mount the **bottom 130 motor** in the lower cradle with its shaft also pointing toward X = 0 (opposite X side). The CAD reference envelopes place the motor bodies at X = −30.1..−5.1 (top) and +5.1..+30.1 (bottom), Y = 42 mm; shafts enter the flywheel bores at X = 0. Secure each motor with small zip ties or tape around the 20 mm body and cradle; do not glue motors before verifying direction and access to wires. Motors run hot; PETG cradles tolerate brief bursts but check for softening after tests.
12. Press each `flywheel` onto its motor shaft. The bore is Ø2.1 mm for the nominal Ø2 mm shaft, with no set screw; achieve a snug press fit and use a tiny amount of removable retaining compound/CA only if needed (do not get glue into the motor bearing). Both wheels must be at the same X plane (X ≈ 0), with the top wheel centered at Z = 140.7 mm and bottom at Z = 109.3 mm; dry gap between rims should be **5.4 mm** with a 6 mm BB squeezed 0.6 mm. Check by hand that the wheels do not rub each other or the sled and spin true; reject and reprint any warped/cracked wheel.
13. Wire the two motors **in parallel with opposite polarity** as shown in `hardware/orion_wiring_schematic.pdf`: top motor red to relay NO and black to battery negative; bottom motor black to relay NO and red to battery negative (or swap both leads on one motor until both wheels turn inward at the nip). Keep motor leads away from the flywheels and leave a service loop; solder/heat-shrink and secure with zip ties. Test direction with the wheels off or motors loose first; never put fingers near the nip while powered.
14. Fit `barrel` into the saddle on the sled at Y = 56..100, Z = 125; its bore must align with the flywheel mid-plane and the chute guide. Secure with a small zip tie or tape around the barrel/saddle if it is not a snug fit. Check a 6 mm BB can pass from muzzle end through the bore without snagging; barrel ID is 6.6 mm nominal.

### 3.4 Gravity feed assembly

15. Bolt `hopper_magazine` to the rear mast of `cradle_frame` using 3 × M3 screws per side (X = ±13 mm, Z = 208/238/266 mm) through the magazine rear flange into the mast pilot holes. The internal 7 × 7 mm channel must be vertical at zero tilt and open downward into the chute.
16. Bolt `feed_chute` to the bottom flange of the magazine with 4 × M3 screws/nuts at X = ±9 mm, Y = MAG_Y ± 10 mm. The 7 × 7 mm channels must line up over the full joint; clean any overhang/support material from the steep segment and elbow. The 16 mm horizontal exit guide ends at Y = 30 mm, Z = 125 mm, aimed at the flywheel nip at Y = 42 mm. With power off, drop a single BB through the magazine and confirm it rolls down the steep chute and sits at the guide/nip without falling out or binding. Check at level and at the tilt limits; the chute and magazine move with the cradle.
17. Keep the magazine empty for electrical tests. There is no gate; any BB in the guide/chute is “chambered” as soon as the wheels spin.

## 4. Electrical and electronics integration

Follow `hardware/wiring.md` and the schematic for exact nodes. Key points before fastening electronics:

- Mount the 3S battery, relay module and ESP32 on the **static base** (reference boxes: battery rear-left, relay rear-right, ESP32 front-right) with foam tape/zip ties and strain relief. Keep all wiring below/away from the rotating pan deck and tilt cradle; verify pan/tilt sweep by hand with wires installed.
- Make the 12 V harness first **without the battery connected**: XT60, 7.5 A main fuse, master switch, E-stop NC, relay COM/NO, motors; 3 A servo branch fuse to bus adapter DC input. Check continuity and that the E-stop opens the motor positive path when pressed.
- Connect ESP32 GPIO26 → relay IN, ESP32 5 V/GND → relay logic VCC/GND, and the bus adapter USB + ESP32 USB to the laptop. Leave the relay trigger jumper at the level you will verify (`RELAY_ACTIVE_LEVEL=1` for active-high default). Never tie 3S positive to the ESP32 5 V/3V3 rail.
- The pan/tilt servo bus is daisy-chained from the adapter; verify connector pin order. Set/confirm IDs 1 (pan) and 2 (tilt) and baud 1 Mbps with vendor tool or via protocol. Confirm the servos are the **12 V variant**; if they are 6–8.4 V units, add a suitable DC-DC converter before the bus adapter power input (not included in the BOM).
- Fit the LiPo low-voltage alarm on the balance lead and route it where visible; do not plug the battery in until the electrical checks in section 5 pass.

## 5. First power-on and calibration sequence

1. **Visual/mechanical check:** no loose screws in moving paths; pan/tilt move freely by hand; flywheels clear sled/chute; magazine empty; battery disconnected.
2. **Continuity check (no power):** E-stop closed only when released; E-stop open breaks motor +; fuse in holder; no short between battery + and −; relay COM/NO wiring correct; ESP32 5 V not shorted to 12 V.
3. **USB-only electronics check:** connect ESP32 USB (no battery). Flash firmware (`docs/software.md`), open 115200 serial, verify boot line shows `DISARMED` and `relay:false`. Send `STATUS`, `ARM`, `FIRE` without battery and measure relay contact closure with a meter; verify trigger polarity and that relay clicks only on `FIRE` while armed. Send `STOP`/`DISARM`. Verify heartbeat timeout drops relay (~1.5 s after last command) by arming, firing, and stopping commands.
4. **Servo check with current-limited supply:** connect the servo branch (battery through fuse/switch or a bench supply set to the servo rating). Verify bus adapter powers up, ping IDs 1 and 2, and run `calibrate` with the turret held at pan=0 (barrel forward) and tilt=0 (level). Save/merge calibration JSON and check directions with small dry tracking commands (`run` without `--arm`). Adjust `pan_sign`/`tilt_sign` if a positive command moves the wrong way; never rotate pan beyond ±120° by hand/command (cable wrap).
5. **Motor check, wheels clear:** connect motor power through E-stop and relay with the turret restrained and **no BBs**. Use short `FIRE` pulses, verify counter-rotation inward at the nip and E-stop cuts both motors. Measure current if possible. Stop if motors overheat, smell, or wheels rub.
6. **Dry tracking with camera:** start `orion run` without `--arm`; verify the orange target is detected, aim converges, lock dwell appears, and target loss triggers search. Tune camera HSV/PID (`docs/software.md`).
7. **Live fire (supervised only):** clear range, eye protection, printed target on a backstop that catches BBs, magazine loaded with a few 6 mm yellow hard BBs, external shield/guard if available. Arm with `--arm`; expect 600 ms spin bursts and possible multi-BB feed. Stop immediately on jam, odd noise, smoke, or flywheel damage; press E-stop and disconnect battery before touching the launch path.

## 6. Maintenance and inspection

- Before every session: inspect PETG flywheels for cracks/white stress marks/chipped rims; replace if damaged. Check motor mount tightness, wheel runout and gap; check M3 fasteners; inspect wires for chafing at pan/tilt joints; test E-stop; check LiPo voltage/cell balance and charger leads.
- Clean feed channel with a dry brush; never lubricate the BB channel or flywheels unless the BB manufacturer recommends it (lubricant can transfer to BBs and attract grit).
- Keep spare flywheels and fuses. Store the LiPo at storage voltage (≈3.8 V/cell) away from the turret and out of reach of children/pets.
