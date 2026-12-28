"""ORION assembly scene, reference hardware envelopes and exported assembly helper."""
import math
import cadquery as cq
import params as P
import parts

_cache = {}


def get_part(name):
    if name not in _cache:
        _cache[name] = parts.BUILDERS[name]().val()
    return _cache[name]


def _place(name, offset=(0, 0, 0)):
    s = get_part(name)
    if any(offset):
        s = s.translate(cq.Vector(*offset))
    return s


def reference_shapes():
    """Non-printed hardware, dimensioned envelopes for collision and STEP assembly."""
    r = {}
    for i, (x, y) in enumerate(P.FOOT_POS):
        r[f"rubber_foot_{i+1}"] = parts.cyl(P.FOOT_D, P.FOOT_H, "Z", x - P.FOOT_D / 2, y - P.FOOT_D / 2, 0)
    r["pan_bearing_ref"] = parts.ring(P.BRG_OD, P.BRG_ID, P.BRG_H, "Z", 0, 0, P.BRG_Z0)
    # pan MG996R servo: case sits on base top at Z=12, ears rest on bracket collar
    pan_body = parts.box(-P.PAN_SERVO_BODY[0] / 2, P.PAN_SERVO_BODY[0] / 2,
                         -P.PAN_SERVO_BODY[1] / 2, P.PAN_SERVO_BODY[1] / 2,
                         P.PAN_SERVO_Z0, P.PAN_SERVO_Z1)
    ear_z0 = P.PAN_SERVO_Z0 + P.PAN_SERVO_EAR_OFFSET
    ear_z1 = ear_z0 + P.PAN_SERVO_EAR_T
    ear_x0 = P.PAN_SERVO_BODY[0] / 2 - 0.5
    ear_x1 = P.PAN_SERVO_EAR_LEN / 2
    pan_ref = pan_body.union(parts.box(-ear_x1, -ear_x0, -10, 10, ear_z0, ear_z1))
    pan_ref = pan_ref.union(parts.box(ear_x0, ear_x1, -10, 10, ear_z0, ear_z1))
    r["pan_servo_ref"] = pan_ref
    # tilt MG996R in right yoke: shaft -X, case X 47..84, ears sit on internal plate
    tilt_body = parts.box(P.TILT_BODY_X0, P.TILT_BODY_X1,
                          -P.TILT_BODY[1] / 2, P.TILT_BODY[1] / 2,
                          P.TILT_AXIS_Z - P.TILT_BODY[2] / 2,
                          P.TILT_AXIS_Z + P.TILT_BODY[2] / 2)
    ear_z0 = P.TILT_AXIS_Z + P.TILT_BODY[2] / 2 - 0.5
    ear_z1 = P.TILT_AXIS_Z + P.TILT_BODY[2] / 2 + 6.65
    tilt_ref = tilt_body.union(parts.box(P.TILT_EAR_X0, P.TILT_EAR_X1, -10, 10, ear_z0, ear_z1))
    tilt_ref = tilt_ref.union(parts.box(P.TILT_EAR_X0, P.TILT_EAR_X1, -10, 10,
                                        2 * P.TILT_AXIS_Z - ear_z1, 2 * P.TILT_AXIS_Z - ear_z0))
    r["tilt_servo_ref"] = tilt_ref
    # 130 motors (top spins about +X, bottom about -X; opposite wiring)
    r["motor_130_top"] = parts.cyl(P.MOTOR_130_D, P.MOTOR_130_L, "X", P.MOTOR_TOP_X0, P.WHEEL_CENTER_Y, P.WHEEL_TOP_Z)
    r["motor_130_bottom"] = parts.cyl(P.MOTOR_130_D, P.MOTOR_130_L, "X", P.MOTOR_BOT_X0, P.WHEEL_CENTER_Y, P.WHEEL_BOT_Z)
    r["motor_shaft_top"] = parts.cyl(P.MOTOR_130_SHAFT_D, P.MOTOR_130_SHAFT_L, "X", P.MOTOR_TOP_X1, P.WHEEL_CENTER_Y, P.WHEEL_TOP_Z)
    r["motor_shaft_bottom"] = parts.cyl(P.MOTOR_130_SHAFT_D, P.MOTOR_130_SHAFT_L, "X", P.MOTOR_BOT_X0 - P.MOTOR_130_SHAFT_L, P.WHEEL_CENTER_Y, P.WHEEL_BOT_Z)
    # 608ZZ tilt pivot bearing (left)
    r["bearing_608_ref"] = parts.ring(P.BEARING_608[1], P.BEARING_608[0], P.BEARING_608[2], "X",
                                      -P.YOKE_X_OUT, 0, P.TILT_AXIS_Z)
    # battery held in rear-left corner outside bearing clamp ring R86
    r["battery_3s_ref"] = parts.box(-118, -83, -98, -28, P.BASE_Z1, P.BASE_Z1 + 22)
    # relay module on rear-right corner
    r["relay_module_ref"] = parts.box(78, 118, -92, -67, P.BASE_Z1, P.BASE_Z1 + 18)
    # ESP32 dev board envelope (front-right; below clamp-top plane)
    r["esp32_ref"] = parts.box(88, 116, 20, 75, P.BASE_Z1, P.BASE_Z1 + 8)
    return {k: (v.val() if isinstance(v, cq.Workplane) else v) for k, v in r.items()}


def build_scene(pan_deg=0.0, tilt_deg=0.0, include_refs=True):
    """Return dict with 'static', 'pan_static', 'tilt' groups of named shapes.
    Angles: pan about +Z at origin; tilt about +X at (0,0,TILT_AXIS_Z)."""
    refs = reference_shapes() if include_refs else {}
    static = {
        "base_left": _place("base_left"),
        "base_right": _place("base_right"),
        "base_splice_front": _place("base_splice", (0, P.SPLICE_Y, P.BASE_Z1)),
        "base_splice_rear": _place("base_splice", (0, -P.SPLICE_Y, P.BASE_Z1)),
        "bearing_clamp": _place("bearing_clamp", (0, 0, P.BRG_Z1)),
        "pan_servo_bracket": _place("pan_servo_bracket", (0, 0, P.BASE_Z1)),
    }
    pan_only = {
        "pan_deck": _place("pan_deck"),
        "yoke_left": _place("yoke_left"),
        "yoke_right": _place("yoke_right"),
        "tilt_servo_cap": _place("tilt_servo_cap"),
    }
    tilt = {
        "cradle_frame": _place("cradle_frame"),
        "launcher_sled": _place("launcher_sled"),
        "barrel": _place("barrel"),
        "flywheel_top": _place("flywheel", (0, P.WHEEL_CENTER_Y, P.WHEEL_TOP_Z)),
        "flywheel_bottom": _place("flywheel", (0, P.WHEEL_CENTER_Y, P.WHEEL_BOT_Z)),
        "hopper_magazine": _place("hopper_magazine"),
        "feed_chute": _place("feed_chute"),
    }
    # printed/static refs
    for k in ("rubber_foot_1", "rubber_foot_2", "rubber_foot_3", "rubber_foot_4",
              "pan_bearing_ref", "pan_servo_ref", "relay_module_ref", "battery_3s_ref", "esp32_ref"):
        if k in refs:
            static[k] = refs[k]
    # pan-rotating refs
    for k in ("tilt_servo_ref",):
        if k in refs:
            pan_only[k] = refs[k]
    pan_only["pan_horn_ref"] = parts.cyl(P.HORN_D, P.HORN_T, "Z", 0, 0, P.HORN_Z0).val()
    # tilt-rotating refs
    for k in ("motor_130_top", "motor_130_bottom", "motor_shaft_top", "motor_shaft_bottom", "bearing_608_ref"):
        if k in refs and k != "bearing_608_ref":
            tilt[k] = refs[k]
    tilt["tilt_horn_ref"] = parts.cyl(P.HORN_D, P.HORN_T, "X", P.TILT_HORN_X0, 0, P.TILT_AXIS_Z).val()
    # Note: 608ZZ bearing is fixed in the left static yoke, NOT tilting.
    if "bearing_608_ref" in refs:
        pan_only["bearing_608_ref"] = refs["bearing_608_ref"]

    if tilt_deg:
        c = cq.Vector(0, 0, P.TILT_AXIS_Z)
        ax_end = cq.Vector(1, 0, P.TILT_AXIS_Z)  # axis line through (0,0,138) along +X
        tilt = {k: s.rotate(c, ax_end, tilt_deg) for k, s in tilt.items()}
    if pan_deg:
        c = cq.Vector(0, 0, 0)
        ax = cq.Vector(0, 0, 1)
        pan_only = {k: s.rotate(c, ax, pan_deg) for k, s in pan_only.items()}
        tilt = {k: s.rotate(c, ax, pan_deg) for k, s in tilt.items()}
    return {"static": static, "pan_static": pan_only, "tilt": tilt}


GROUP_COLORS = {
    "printed": cq.Color(0.24, 0.48, 0.78),
    "ref_metal": cq.Color(0.62, 0.64, 0.68),
    "ref_motor": cq.Color(0.25, 0.25, 0.27),
    "ref_pcb": cq.Color(0.10, 0.45, 0.24),
    "ref_battery": cq.Color(0.80, 0.25, 0.20),
    "ref_rubber": cq.Color(0.12, 0.12, 0.12),
    "ref_horn": cq.Color(0.92, 0.68, 0.10),
}

REF_COLORS = {
    "pan_bearing_ref": "ref_metal", "bearing_608_ref": "ref_metal",
    "motor_130_top": "ref_motor", "motor_130_bottom": "ref_motor",
    "motor_shaft_top": "ref_metal", "motor_shaft_bottom": "ref_metal",
    "relay_module_ref": "ref_pcb", "esp32_ref": "ref_pcb",
    "battery_3s_ref": "ref_battery",
    "pan_horn_ref": "ref_horn", "tilt_horn_ref": "ref_horn",
    "pan_servo_ref": "ref_motor", "tilt_servo_ref": "ref_motor",
}


def build_assembly(pan_deg=0.0, tilt_deg=0.0):
    scene = build_scene(pan_deg, tilt_deg, include_refs=True)
    asm = cq.Assembly(name="ORION_turret")
    printed_names = set(parts.BUILDERS.keys())
    for group_name, group in scene.items():
        for name, shape in group.items():
            base = name
            for prefix in ("flywheel_top", "flywheel_bottom"):
                if name == prefix:
                    base = "flywheel"
            if name in ("base_splice_front", "base_splice_rear"):
                base = "base_splice"
            color_key = REF_COLORS.get(name, "printed" if base in printed_names else "ref_metal")
            if name.startswith("rubber_foot"):
                color_key = "ref_rubber"
            asm.add(shape, name=f"{group_name}/{name}", color=GROUP_COLORS[color_key])
    return asm
