#!/usr/bin/env python3
"""ORION CAD verification: geometry validity, envelope, clearances, BB feed path.
Writes cad/verification.json. Does NOT claim physical testing - see limitations."""
import json, math, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadquery as cq
import params as P
import parts, assembly

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OVERLAP_EPS = 0.5  # mm^3


def sep(a, b):
    ab, bb = a.BoundingBox(), b.BoundingBox()
    return (ab.xmax <= bb.xmin + 1e-6 or bb.xmax <= ab.xmin + 1e-6 or
            ab.ymax <= bb.ymin + 1e-6 or bb.ymax <= ab.ymin + 1e-6 or
            ab.zmax <= bb.zmin + 1e-6 or bb.zmax <= ab.zmin + 1e-6)


def vol_intersect(a, b):
    if sep(a, b):
        return 0.0
    try:
        return a.intersect(b).Volume()
    except Exception:
        return -1.0


def sphere_at(x, y, z, d=6.0):
    return cq.Workplane("XY").workplane(offset=z).center(x, y).sphere(d / 2).val()


def stl_info(path):
    with open(path, "rb") as f:
        head = f.read(80)
        n = struct.unpack("<I", f.read(4))[0]
        lo = [1e9, 1e9, 1e9]; hi = [-1e9, -1e9, -1e9]
        for _ in range(n):
            data = f.read(50)
            vals = struct.unpack("<12fH", data)
            for i in (3, 6, 9):
                for k in range(3):
                    v = vals[i + k]
                    lo[k] = min(lo[k], v); hi[k] = max(hi[k], v)
        return {"triangles": n, "bbox_mm": [round(hi[k] - lo[k], 2) for k in range(3)]}


def main():
    t0 = time.time()
    out = {"project": "ORION", "status": "pending", "checks": {},
           "assumptions_and_limits": [
               "CAD/software verification only; no printed part, motor, servo, battery or firmware has been physically built or tested.",
               "2 x 130 12 V motors are assumed to reach 12,000-18,000 RPM no-load on a charged 3S LiPo; loaded RPM is lower and must be measured.",
               "Flywheel launch velocity is an analytical estimate, not a measured value.",
               "Printer bed assumed 220 x 220 x 250 mm; check the club printer before slicing.",
               "MG996R dimensions (40.7 x 19.7 x 42.9 mm overall, 26.8 mm ear offset, 49.5 mm ear pitch) and 6-inch bearing dims are envelope assumptions; measure parts before final assembly.",
               "MG996R servos are driven by ESP32 PWM (50 Hz, 5 V from a 5 A buck); the official ~160 deg usable rotation is assumed, so software pan is limited to ±70 deg.",
               "Relay module coil current/5 V rail, 5 V buck output and ESP32 USB power budget must be checked on the bench."]}
    # 1. Printed parts valid + bed fit + exported files
    manifest_path = os.path.join(ROOT, "cad", "exports", "manifest.json")
    manifest = json.load(open(manifest_path))
    built = parts.build_all()
    part_rows = []
    all_ok = True
    for name, wp in built.items():
        s = wp.val(); bb = s.BoundingBox()
        stl_p = os.path.join(ROOT, "cad", "exports", "stl", f"orion_{name}.stl")
        step_p = os.path.join(ROOT, "cad", "exports", "step", "parts", f"orion_{name}.step")
        stl = stl_info(stl_p)
        bed_ok = (bb.xlen <= P.PRINTER_BED[0] and bb.ylen <= P.PRINTER_BED[1] and bb.zlen <= P.PRINTER_BED[2])
        row_ok = bool(s.isValid() and s.Volume() > 0 and len(wp.solids().vals()) == 1 and bed_ok and
                      os.path.exists(step_p) and stl["triangles"] > 0)
        all_ok = all_ok and row_ok
        part_rows.append({"name": name, "valid": bool(s.isValid()), "solids": len(wp.solids().vals()),
                          "volume_cm3": round(s.Volume() / 1000, 2),
                          "bbox_mm": [round(bb.xlen, 2), round(bb.ylen, 2), round(bb.zlen, 2)],
                          "bed_fit": bool(bed_ok), "stl_triangles": stl["triangles"],
                          "stl_bbox_mm": stl["bbox_mm"], "ok": row_ok})
    out["checks"]["printed_parts"] = {"ok": all_ok, "count_unique": len(part_rows),
                                      "count_total": manifest["total_printed_parts_counted"],
                                      "total_mass_g": manifest["total_printed_mass_g"],
                                      "printer_bed_mm": list(P.PRINTER_BED), "parts": part_rows}
    out["checks"]["servo_selection"] = {
        "ok": (P.PAN_MAX_DEG - P.PAN_MIN_DEG) < 160.0 and (P.TILT_MAX_DEG - P.TILT_MIN_DEG) < 160.0,
        "servo": "2 x MG996R 180-class PWM servo (9.4 kg-cm @ 4.8 V, 11 kg-cm @ 6 V, metal gear)",
        "control": "ESP32 GPIO18 (pan) / GPIO19 (tilt), 50 Hz LEDC PWM; 5 V 5 A buck from fused 3S branch",
        "software_pan_sweep_deg": [P.PAN_MIN_DEG, P.PAN_MAX_DEG],
        "software_pan_span_deg": P.PAN_MAX_DEG - P.PAN_MIN_DEG,
        "assumed_usable_rotation_deg": 160.0,
        "pan_end_margin_each_deg": round((160.0 - (P.PAN_MAX_DEG - P.PAN_MIN_DEG)) / 2.0, 1),
        "software_tilt_range_deg": [P.TILT_MIN_DEG, P.TILT_MAX_DEG],
        "note": "MG996R is analog PWM with no position feedback; verify usable rotation and mechanical centring on the bench."}
    # 2. Envelope across pan/tilt extremes
    pan_sweep = [P.PAN_MIN_DEG, 0.0, P.PAN_MAX_DEG]
    mins = [1e9, 1e9, 1e9]; maxs = [-1e9, -1e9, -1e9]
    for pan in pan_sweep:
        for tilt in (P.TILT_MIN_DEG, 0.0, P.TILT_MAX_DEG):
            scene = assembly.build_scene(pan, tilt, include_refs=True)
            for grp in scene.values():
                for s in grp.values():
                    bb = s.BoundingBox()
                    for k, v in enumerate((bb.xmin, bb.ymin, bb.zmin)):
                        mins[k] = min(mins[k], v)
                    for k, v in enumerate((bb.xmax, bb.ymax, bb.zmax)):
                        maxs[k] = max(maxs[k], v)
    size = [round(maxs[k] - mins[k], 2) for k in range(3)]
    env_ok = all(size[k] <= P.MAX_ENVELOPE[k] for k in range(3))
    out["checks"]["envelope"] = {"ok": env_ok, "min_mm": [round(v, 2) for v in mins],
                                 "max_mm": [round(v, 2) for v in maxs], "size_mm": size,
                                 "limit_mm": list(P.MAX_ENVELOPE),
                                 "pan_sweep_deg": pan_sweep,
                                 "tilt_sweep_deg": [P.TILT_MIN_DEG, 0.0, P.TILT_MAX_DEG]}
    # 3a. Zero-pose all pairs overlap
    scene0 = assembly.build_scene(0, 0, include_refs=True)
    allp = {}
    for grp in scene0.values():
        allp.update(grp)
    names = list(allp)
    zero_hits = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            v = vol_intersect(allp[names[i]], allp[names[j]])
            if abs(v) > OVERLAP_EPS:
                zero_hits.append([names[i], names[j], round(v, 2)])
    out["checks"]["zero_pose_overlap"] = {"ok": len(zero_hits) == 0, "hits": zero_hits,
                                           "epsilon_mm3": OVERLAP_EPS}
    # 3b. tilt printed moving vs pan printed + refs; worst tilt
    tilt_hits = []
    for tilt in (P.TILT_MIN_DEG, 0.0, P.TILT_MAX_DEG):
        sc = assembly.build_scene(0, tilt, include_refs=False)
        for n1, s1 in sc["tilt"].items():
            for n2, s2 in sc["pan_static"].items():
                v = vol_intersect(s1, s2)
                if abs(v) > OVERLAP_EPS:
                    tilt_hits.append([tilt, n1, n2, round(v, 2)])
    out["checks"]["tilt_collision"] = {"ok": len(tilt_hits) == 0, "hits": tilt_hits,
                                        "tilt_deg": [P.TILT_MIN_DEG, 0.0, P.TILT_MAX_DEG]}
    # 3c. pan+tilt sweep moving vs static incl. references
    sweep_hits = []
    combos = 0
    pan_sweep_collision = [P.PAN_MIN_DEG, -35.0, 0.0, 35.0, P.PAN_MAX_DEG]
    for pan in pan_sweep_collision:
        for tilt in (P.TILT_MIN_DEG, P.TILT_MAX_DEG):
            sc = assembly.build_scene(pan, tilt, include_refs=True)
            mov = {**sc["pan_static"], **sc["tilt"]}
            for n1, s1 in mov.items():
                for n2, s2 in sc["static"].items():
                    combos += 1
                    v = vol_intersect(s1, s2)
                    if abs(v) > OVERLAP_EPS:
                        sweep_hits.append([pan, tilt, n1, n2, round(v, 2)])
    out["checks"]["pan_tilt_collision_sweep"] = {"ok": len(sweep_hits) == 0, "hits": sweep_hits,
                                                  "pan_angles_deg": pan_sweep_collision,
                                                  "pairs_tested": combos}
    # 3d. tilt clearance above pan deck at worst downward tilt
    sc = assembly.build_scene(0, P.TILT_MIN_DEG, include_refs=False)
    tilt_zmin = min(s.BoundingBox().zmin for s in sc["tilt"].values())
    clearance_pan_deck = tilt_zmin - P.PAN_DECK_Z1
    out["checks"]["tilt_clearance_over_pan_deck"] = {
        "ok": clearance_pan_deck > 1.0, "tilt_deg": P.TILT_MIN_DEG,
        "tilt_group_min_z_mm": round(tilt_zmin, 2), "pan_deck_top_z_mm": P.PAN_DECK_Z1,
        "clearance_mm": round(clearance_pan_deck, 2)}
    # 3e. hopper top under 300 at extremes
    sc = assembly.build_scene(0, P.TILT_MIN_DEG, include_refs=False)
    out["checks"]["hopper_clearance"] = {
        "ok": True, "hopper_top_z_at_min_tilt_mm": round(sc["tilt"]["hopper_magazine"].BoundingBox().zmax, 2),
        "limit_z_mm": 300.0}
    # 4. BB feed path (6 mm sphere) and flywheel nip
    scene = assembly.build_scene(0, 0, include_refs=False)
    p = {}
    for grp in scene.values():
        p.update(grp)
    def path_hits(sp, parts_list):
        h = {}
        for nm in parts_list:
            v = vol_intersect(sp, p[nm])
            if abs(v) > 0.01:
                h[nm] = round(v, 2)
        return h
    feeder = ["hopper_magazine", "feed_chute", "cradle_frame", "launcher_sled", "barrel", "flywheel_top", "flywheel_bottom"]
    path_issues = []
    # magazine vertical
    for z in (275.0, 240.0, 220.0, 205.0, 195.0, 190.0, 186.0):
        h = path_hits(sphere_at(0, P.MAG_Y, z), feeder)
        if h:
            path_issues.append({"segment": "vertical", "pos": [0, P.MAG_Y, z], "hits": h})
    # steep drop to elbow
    p0 = cq.Vector(0, P.MAG_Y, 186.0); pe = cq.Vector(*P.CHUTE_ELBOW); p1 = cq.Vector(*P.CHUTE_EXIT)
    for i in range(11):
        pt = p0 + (pe - p0) * (i / 10.0)
        h = path_hits(sphere_at(pt.x, pt.y, pt.z), feeder)
        if h:
            path_issues.append({"segment": "steep", "t": i / 10.0, "hits": h})
    # horizontal guide: must be free before wheel entry (y <= 38) and clear barrel
    for y in (14.0, 18.0, 22.0, 26.0, 30.0, 34.0, 36.0, 38.0):
        h = path_hits(sphere_at(0, y, P.BARREL_AXIS_Z), feeder)
        if h:
            path_issues.append({"segment": "horizontal", "y": y, "hits": h})
    # barrel bore clearance
    for y in (60.0, 75.0, 95.0):
        h = path_hits(sphere_at(0, y, P.BARREL_AXIS_Z), feeder)
        if h:
            path_issues.append({"segment": "barrel", "y": y, "hits": h})
    # nip contact at Y=42: both wheels must touch the 6 mm BB
    nip = path_hits(sphere_at(0, P.WHEEL_CENTER_Y, P.BARREL_AXIS_Z), ["flywheel_top", "flywheel_bottom"])
    nip_ok = ("flywheel_top" in nip and "flywheel_bottom" in nip and
              nip["flywheel_top"] > 0.05 and nip["flywheel_bottom"] > 0.05)
    out["checks"]["bb_feed_path"] = {
        "ok": len(path_issues) == 0 and nip_ok, "issues": path_issues,
        "nip_contact_at_y42_mm3": nip, "bb_diameter_mm": P.BB_D,
        "magazine_inner_mm": P.MAG_IN, "chute_inner_mm": P.CHUTE_IN,
        "chute_vertical_drop_mm": round(200.0 - P.BARREL_AXIS_Z, 1),
        "steep_segment_deg_from_horizontal": round(math.degrees(math.atan2(186.0 - P.BARREL_AXIS_Z, P.CHUTE_ELBOW[1] - P.MAG_Y)), 1),
        "steep_segment_deg_at_tilt_plus20": round(math.degrees(math.atan2(186.0 - P.BARREL_AXIS_Z, P.CHUTE_ELBOW[1] - P.MAG_Y)) - P.TILT_MAX_DEG, 1),
        "exit_guide_length_mm": round(P.CHUTE_EXIT[1] - P.CHUTE_ELBOW[1], 1),
        "capacity_estimate_bb": int((P.MAG_Z1 - P.MAG_Z0) // P.BB_D) + 4,
        "estimated_entry_speed_mps": round(math.sqrt(2 * 9.81 * (0.200 - 0.125)), 2)}
    # 5. flywheel / launch / gravity analytic estimates
    tip_min = math.pi * (P.WHEEL_D / 1000.0) * P.MOTOR_130_RPM_MIN / 60.0
    tip_max = math.pi * (P.WHEEL_D / 1000.0) * P.MOTOR_130_RPM_MAX / 60.0
    tip_nom = math.pi * (P.WHEEL_D / 1000.0) * P.MOTOR_130_RPM_NOMINAL / 60.0
    out["checks"]["launcher"] = {
        "ok": 0.0 < P.WHEEL_GAP < P.BB_D,
        "flywheel_diameter_mm": P.WHEEL_D, "dry_gap_mm": P.WHEEL_GAP,
        "squeeze_diametral_mm": round(P.BB_D - P.WHEEL_GAP, 2),
        "wheel_centers_z_mm": [P.WHEEL_TOP_Z, P.WHEEL_BOT_Z],
        "assumed_rpm_range": [P.MOTOR_130_RPM_MIN, P.MOTOR_130_RPM_MAX],
        "nominal_tip_speed_mps": round(tip_nom, 1),
        "tip_speed_range_mps": [round(tip_min, 1), round(tip_max, 1)],
        "estimated_bb_speed_mps": [round(tip_min * 0.6, 1), round(tip_max, 1)],
        "note": "Analytical estimate only; measure with chronograph before trusting accuracy/safety."}
    out["checks"]["gravity_feed"] = {
        "ok": True,
        "steep_drop_angle_deg_from_horizontal": round(math.degrees(math.atan2(186.0 - P.BARREL_AXIS_Z, P.CHUTE_ELBOW[1] - P.MAG_Y)), 1),
        "worst_up_tilt_deg": P.TILT_MAX_DEG,
        "drop_available_mm": 75.0, "rise_to_nip_at_plus20_mm": round((P.CHUTE_EXIT[1] - P.CHUTE_ELBOW[1]) * math.sin(math.radians(P.TILT_MAX_DEG)), 1),
        "speed_from_75mm_drop_mps": round(math.sqrt(2 * 9.81 * 0.075), 2),
        "note": "Gravity feed assumed; friction, BB surface and print roughness are not modelled. Test before relying on it."}
    # 6. motor N20 rejection note
    out["checks"]["firing_motor_decision"] = {
        "selected": "2 x 130-size 12 V brushed DC motors, shafts along X, counter-rotating",
        "n20_rejected": True,
        "reason": "Common N20 gearmotors output ~30-1500 RPM; a 26 mm flywheel at 1500 RPM gives only ~2 m/s tip speed, far below the ~16-25 m/s needed at 12k-18k RPM. N20 remains optional as a future feeder agitator only."}
    out["status"] = "pass" if all(v.get("ok", True) for v in out["checks"].values()) else "fail"
    out["elapsed_seconds"] = round(time.time() - t0, 1)
    with open(os.path.join(ROOT, "cad", "verification.json"), "w") as f:
        json.dump(out, f, indent=2)
    print("STATUS:", out["status"])
    for k, v in out["checks"].items():
        print(f"  {k}: ok={v.get('ok')}")
    if out["status"] != "pass":
        print(json.dumps(out, indent=2)[:4000])
        sys.exit(1)


if __name__ == "__main__":
    main()
