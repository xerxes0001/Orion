"""ORION printed parts (CadQuery). All dimensions mm, installed orientation."""
import math
import cadquery as cq
import params as P


def box(x0, x1, y0, y1, z0, z1):
    return (cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0)
            .translate(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))


def cyl(d, length, axis="Z", x=0.0, y=0.0, z=0.0):
    """Solid cylinder starting at (x,y,z), extending +length along axis."""
    r = d / 2.0
    if axis == "Z":
        wp = cq.Workplane("XY").workplane(offset=z).center(x, y)
    elif axis == "X":
        wp = cq.Workplane("YZ").workplane(offset=x).center(y, z)
    else:
        # XZ plane normal points -Y; place start plane at y+length and extrude back to y.
        wp = cq.Workplane("XZ").workplane(offset=-(y + length)).center(x, z)
    return wp.circle(r).extrude(length)


def cut_cyl(shape, d, length, axis, x, y, z):
    return shape.cut(cyl(d, length, axis, x, y, z))


def ring(d_out, d_in, h, axis="Z", x=0.0, y=0.0, z=0.0):
    c = cyl(d_out, h, axis, x, y, z)
    if axis == "Z":
        return c.cut(cyl(d_in, h + 1, axis, x, y, z - 0.5))
    if axis == "X":
        return c.cut(cyl(d_in, h + 1, axis, x - 0.5, y, z))
    return c.cut(cyl(d_in, h + 1, axis, x, y - 0.5, z))


def holes_z(shape, pts, d=3.4, z0=-1, z1=300):
    for x, y in pts:
        shape = cut_cyl(shape, d, z1 - z0, "Z", x, y, z0)
    return shape


def base_half(side):
    """side -1 = left (X<0), +1 = right. Right carries two 6 mm alignment pins."""
    if side < 0:
        s = box(-P.BASE_HX, 0, -P.BASE_HY, P.BASE_HY, P.BASE_Z0, P.BASE_Z1)
        for y in (-40.0, 40.0):
            s = cut_cyl(s, 6.2, 9.0, "X", -9.0, y, 9.0)
    else:
        s = box(0, P.BASE_HX, -P.BASE_HY, P.BASE_HY, P.BASE_Z0, P.BASE_Z1)
        for y in (-40.0, 40.0):
            s = s.union(cyl(6.0, 8.0, "X", -8.0, y, 9.0))
    # bearing clamp screw holes (R=79, every 60 deg) + nut traps underneath
    for k in range(P.CLAMP_SCREW_N):
        a = math.radians(60 * k)
        hx, hy = P.CLAMP_SCREW_R * math.cos(a), P.CLAMP_SCREW_R * math.sin(a)
        if (hx < 0 and side < 0) or (hx >= 0 and side > 0):
            s = cut_cyl(s, 3.4, P.BASE_Z1 - P.BASE_Z0 + 2, "Z", hx, hy, P.BASE_Z0 - 1)
            # hex nut trap, 5.6 A/F, 2.6 deep in underside
            hexw = cq.Workplane("XY").workplane(offset=P.BASE_Z0).center(hx, hy).polygon(6, 6.3).extrude(2.6)
            s = s.cut(hexw)
    # pan servo bracket holes at 45 deg pattern, R=29
    for hx, hy in P.PAN_MOUNT_POS:
        if (hx < 0 and side < 0) or (hx >= 0 and side > 0):
            s = cut_cyl(s, 3.4, P.BASE_Z1 - P.BASE_Z0 + 2, "Z", hx, hy, P.BASE_Z0 - 1)
            hexw = cq.Workplane("XY").workplane(offset=P.BASE_Z0).center(hx, hy).polygon(6, 6.3).extrude(2.6)
            s = s.cut(hexw)
    # splice plate screw holes at X=+-20, Y=+-93
    for sy in (-P.SPLICE_Y, P.SPLICE_Y):
        for sx in (-20.0, 20.0):
            if (sx < 0 and side < 0) or (sx >= 0 and side > 0):
                s = cut_cyl(s, 3.4, P.BASE_Z1 - P.BASE_Z0 + 2, "Z", sx, sy, P.BASE_Z0 - 1)
                hexw = cq.Workplane("XY").workplane(offset=P.BASE_Z0).center(sx, sy).polygon(6, 6.3).extrude(2.6)
                s = s.cut(hexw)
    return s


def base_splice():
    s = box(-32, 32, -P.SPLICE_SIZE[1] / 2, P.SPLICE_SIZE[1] / 2, 0, P.SPLICE_SIZE[2])
    for sx in (-20.0, 20.0):
        s = cut_cyl(s, 3.4, 10, "Z", sx, 0, -1)
    # chamfer top edges visually via fillet optional; keep simple
    return s


def bearing_clamp():
    s = ring(P.CLAMP_OD, P.CLAMP_ID, P.CLAMP_H, "Z", 0, 0, 0)
    for k in range(P.CLAMP_SCREW_N):
        a = math.radians(60 * k)
        s = cut_cyl(s, 3.4, 10, "Z", P.CLAMP_SCREW_R * math.cos(a), P.CLAMP_SCREW_R * math.sin(a), -1)
    return s


def pan_servo_bracket():
    s = cyl(P.PAN_BRACKET_FLANGE_D, P.PAN_BRACKET_FLANGE_H, "Z", 0, 0, 0)
    for hx, hy in P.PAN_MOUNT_POS:
        s = cut_cyl(s, 3.4, 10, "Z", hx, hy, -1)
    ox, oy = P.PAN_BRACKET_OUTER
    px, py = P.PAN_BRACKET_POCKET
    z_top = P.PAN_BRACKET_FLANGE_H + P.PAN_BRACKET_COLLAR_H
    collar = box(-ox / 2, ox / 2, -oy / 2, oy / 2, P.PAN_BRACKET_FLANGE_H, z_top)
    s = s.union(collar)
    # through-pocket for MG996R case; servo bottom rests on base top at Z=12
    s = s.cut(box(-px / 2, px / 2, -py / 2, py / 2, -1, z_top + 1))
    # wire exit notch on +X wall, open to the bottom of the collar
    s = s.cut(box(18, 31, -4, 4, P.PAN_BRACKET_FLANGE_H - 0.5, P.PAN_BRACKET_FLANGE_H + 10))
    # M3 self-tapping pilots in collar top for servo mounting ears (49.5 mm pitch)
    for hx in (-P.PAN_BRACKET_EAR_PILOT_X, P.PAN_BRACKET_EAR_PILOT_X):
        s = cut_cyl(s, 2.8, 9.0, "Z", hx, 0, z_top - 8.0)
    return s


def pan_deck():
    disc = cyl(P.PAN_DECK_D, P.PAN_DECK_Z1 - P.PAN_DECK_Z0, "Z", 0, 0, P.PAN_DECK_Z0)
    tower = ring(P.PAN_TOWER_OD, P.PAN_TOWER_ID, P.PAN_DECK_Z0 - P.BRG_Z1, "Z", 0, 0, P.BRG_Z1)
    s = disc.union(tower)
    # horn mounting screws 4 x M3 at R=10 through deck
    for k in range(4):
        a = math.radians(45 + 90 * k)
        s = cut_cyl(s, 3.4, 10, "Z", 10 * math.cos(a), 10 * math.sin(a), P.PAN_DECK_Z0 - 2)
    # foot mounting holes (pilot/clearance)
    for hx, hy in [(-53, -14), (-53, 14), (53, -14), (53, 14), (67, -14), (67, 14)]:
        s = cut_cyl(s, 3.4, 10, "Z", hx, hy, P.PAN_DECK_Z0 - 2)
    return s


def yoke_left():
    foot = box(-58, -42, -20, 20, P.YOKE_FOOT_Z0, P.YOKE_FOOT_Z1)
    plate = box(-P.YOKE_X_OUT, -P.YOKE_X_IN, -23, 23, P.YOKE_FOOT_Z1, 165)
    s = foot.union(plate)
    for hx, hy in [(-53, -14), (-53, 14)]:
        s = cut_cyl(s, 3.4, 10, "Z", hx, hy, P.YOKE_FOOT_Z0 - 1)
    # 608ZZ pocket from outer face -54 depth 7 -> to -47
    s = cut_cyl(s, 22.1, 7.05, "X", -P.YOKE_X_OUT, 0, P.TILT_AXIS_Z)
    # inner wall clearance through remaining 1 mm
    s = cut_cyl(s, 9.2, 3.0, "X", -P.YOKE_X_OUT + 6.0, 0, P.TILT_AXIS_Z)
    # lightening window
    s = s.cut(box(-56, -44, 6, 18, 148, 156))
    return s


def yoke_right():
    foot = box(42, 74, -20, 20, P.YOKE_FOOT_Z0, P.YOKE_FOOT_Z1)
    tower = box(P.RTWR_X0, P.RTWR_X1, -P.RTWR_Y, P.RTWR_Y, P.YOKE_FOOT_Z1, P.YOKE_TOP_Z)
    s = foot.union(tower)
    for hx, hy in [(53, -14), (53, 14), (67, -14), (67, 14)]:
        s = cut_cyl(s, 3.4, 10, "Z", hx, hy, P.YOKE_FOOT_Z0 - 1)
    # output boss/spline clearance through front wall
    s = cut_cyl(s, 18.0, 4.0, "X", P.RTWR_X0 - 1, 0, P.TILT_AXIS_Z)
    # MG996R case front pocket up to ear mounting plane
    s = s.cut(box(P.TILT_BODY_X0, P.TILT_EAR_X0 + 0.1,
                  -P.TILT_BODY_POCKET_Y, P.TILT_BODY_POCKET_Y,
                  P.TILT_AXIS_Z - P.TILT_BODY_POCKET_Z, P.TILT_AXIS_Z + P.TILT_BODY_POCKET_Z))
    # outer insertion/ear/access pocket open at +X face
    s = s.cut(box(P.TILT_EAR_X0, P.RTWR_X1 + 1, -11.0, 11.0,
                  P.TILT_AXIS_Z - P.TILT_EAR_POCKET_Z, P.TILT_AXIS_Z + P.TILT_EAR_POCKET_Z))
    # ear screw pilots (M3 self-tapping) into the 7.7 mm front plate
    for sz in (-P.TILT_EAR_PILOT_Z, P.TILT_EAR_PILOT_Z):
        s = cut_cyl(s, 2.8, 6.2, "X", P.TILT_EAR_X0 - 6.0, 0, P.TILT_AXIS_Z + sz)
    # cap pilot holes along X from outer face
    for hy, hz in [(19, 118), (-19, 118), (19, 158), (-19, 158)]:
        s = cut_cyl(s, 2.8, 10, "X", P.RTWR_X1 - 10, hy, hz)
    return s


def tilt_servo_cap():
    plate = box(P.TILT_CAP_X0, P.TILT_CAP_X1, -24, 24, 108, 168)
    s = plate
    for hy, hz in [(19, 118), (-19, 118), (19, 158), (-19, 158)]:
        s = cut_cyl(s, 3.4, 6, "X", P.TILT_CAP_X0 - 1, hy, hz)
    return s


def cradle_frame():
    ty0, ty1 = P.CRADLE_Y0, P.CRADLE_Y1
    left = box(-P.CRADLE_HALF_W, -P.CRADLE_SIDE_IN, ty0, ty1, P.TRAY_Z0, P.CRADLE_SIDE_TOP)
    right = box(P.CRADLE_SIDE_IN, P.CRADLE_HALF_W, ty0, ty1, P.TRAY_Z0, P.CRADLE_SIDE_TOP)
    tray = box(-P.CRADLE_HALF_W, P.CRADLE_HALF_W, ty0, ty1, P.TRAY_Z0, P.TRAY_Z1)
    mast = box(-20, 20, P.REAR_MAST_Y0, P.REAR_MAST_Y1, P.TRAY_Z1, P.REAR_MAST_TOP)
    s = left.union(right).union(tray).union(mast)
    # side windows
    for x0, x1 in [(-P.CRADLE_HALF_W - 1, -P.CRADLE_SIDE_IN + 1), (P.CRADLE_SIDE_IN - 1, P.CRADLE_HALF_W + 1)]:
        s = s.cut(box(x0, x1, 14, 72, 104, 164))
    # pivot pin on left side plate
    s = s.union(cyl(P.PIVOT_PIN_D, 10.0, "X", -(P.CRADLE_HALF_W + 10.0), 0, P.TILT_AXIS_Z))
    # horn mounting holes right side at R=10, 4 x M3
    for k in range(4):
        a = math.radians(45 + 90 * k)
        s = cut_cyl(s, 3.4, 8, "X", P.CRADLE_SIDE_IN - 1, 10 * math.cos(a), P.TILT_AXIS_Z + 10 * math.sin(a))
    # sled mounting holes in tray: (+-26, 16) and (+-26, 80), pilot
    for hx in (-26, 26):
        for hy in (16, 80):
            s = cut_cyl(s, 2.8, 8, "Z", hx, hy, P.TRAY_Z0 - 1)
    # mast pilot holes for magazine flange: X=+-13, Z=180,220,260, from Y=-24 inward
    for hx in (-13, 13):
        for hz in (208, 238, 266):
            s = cut_cyl(s, 2.8, 8, "Y", hx, P.REAR_MAST_Y1 - 8, hz)
    return s


def launcher_sled():
    s = box(-P.SLED_X, P.SLED_X, P.SLED_Y0, P.SLED_Y1, P.SLED_Z0, P.SLED_Z1)
    top = box(-30, -6, 32, 52, P.SLED_Z1, P.WHEEL_TOP_Z)
    bot = box(6, 30, 32, 52, P.SLED_Z1, P.WHEEL_BOT_Z)
    sup = box(-10, 10, 72, 80, P.SLED_Z1, P.BARREL_AXIS_Z)
    s = s.union(top).union(bot).union(sup)
    # motor cradles (half-cylinder grooves open upward)
    s = cut_cyl(s, 20.5, 32, "X", -32, P.WHEEL_CENTER_Y, P.WHEEL_TOP_Z)
    s = cut_cyl(s, 20.5, 32, "X", 2, P.WHEEL_CENTER_Y, P.WHEEL_BOT_Z)
    # barrel saddle
    s = cut_cyl(s, 14.3, 12, "Y", 0, 70, P.BARREL_AXIS_Z)
    # mounting holes
    for hx in (-26, 26):
        for hy in (16, 80):
            s = cut_cyl(s, 3.4, 8, "Z", hx, hy, P.SLED_Z0 - 1)
    # zip-tie slots around towers (2 per motor tower)
    for xc in (-24, -10, 10, 24):
        pass
    return s


def barrel():
    s = cyl(P.BARREL_OD, P.BARREL_Y1 - P.BARREL_Y0, "Y", 0, P.BARREL_Y0, P.BARREL_AXIS_Z)
    s = s.union(cyl(16.0, 8.0, "Y", 0, P.BARREL_Y1 - 8, P.BARREL_AXIS_Z))
    s = cut_cyl(s, P.BARREL_ID, P.BARREL_Y1 - P.BARREL_Y0 + 4, "Y", 0, P.BARREL_Y0 - 2, P.BARREL_AXIS_Z)
    # rear lead-in counterbore
    s = cut_cyl(s, 8.4, 4.0, "Y", 0, P.BARREL_Y0 - 0.5, P.BARREL_AXIS_Z)
    return s


def flywheel():
    """Local origin at wheel centre; axis along X; wheel lies in YZ plane."""
    s = cyl(P.WHEEL_D, P.WHEEL_T, "X", -P.WHEEL_T / 2, 0, 0)
    s = cut_cyl(s, 2.1, P.WHEEL_T + 2, "X", -P.WHEEL_T / 2 - 1, 0, 0)
    for dy, dz in [(8, 0), (-8, 0), (0, 8), (0, -8)]:
        s = cut_cyl(s, 3.0, P.WHEEL_T + 2, "X", -P.WHEEL_T / 2 - 1, dy, dz)
    # shallow rim grooves (2) on outer circumference for BB traction
    for dx in (-2.2, 2.2):
        groove = ring(P.WHEEL_D + 0.01, P.WHEEL_D - 1.2, 1.2, "X", dx - 0.6, 0, 0)
        s = s.cut(groove)
    return s


def hopper_magazine():
    # tube
    t0, t1 = P.MAG_Z0, P.MAG_Z1
    s = box(-8, 8, P.MAG_Y - 8, P.MAG_Y + 8, t0, t1)
    # funnel outer (loft 16x16 -> 30x30) and inner (7x7 -> 24x24)
    try:
        outer = (cq.Workplane("XY").workplane(offset=t1).center(0, P.MAG_Y).rect(16, 16)
                 .workplane(offset=P.FUNNEL_TOP_Z - t1).rect(P.FUNNEL_TOP, P.FUNNEL_TOP).loft(combine=True))
        inner = (cq.Workplane("XY").workplane(offset=t1 - 0.01).center(0, P.MAG_Y).rect(7, 7)
                 .workplane(offset=P.FUNNEL_TOP_Z - t1 + 0.02).rect(P.FUNNEL_TOP - 6, P.FUNNEL_TOP - 6).loft(combine=True))
        s = s.union(outer)
    except Exception:
        outer = box(-P.FUNNEL_TOP / 2, P.FUNNEL_TOP / 2, P.MAG_Y - P.FUNNEL_TOP / 2, P.MAG_Y + P.FUNNEL_TOP / 2, t1, P.FUNNEL_TOP_Z)
        inner = None
        s = s.union(outer)
        s = s.cut(box(-12, 12, P.MAG_Y - 12, P.MAG_Y + 12, t1, P.FUNNEL_TOP_Z + 1))
    # bottom flange 26x26x4
    fl = box(-13, 13, P.MAG_Y - 13, P.MAG_Y + 13, P.CHUTE_TOP_Z, t0)
    s = s.union(fl)
    # rear mounting flange (starts above the two horizontal joint flanges)
    rf = box(-18, 18, P.REAR_MAST_Y1, P.REAR_MAST_Y1 + 4.5, 204, 282)
    s = s.union(rf)
    # internal vertical channel 7x7 from bottom through funnel
    s = s.cut(box(-P.MAG_IN / 2, P.MAG_IN / 2, P.MAG_Y - P.MAG_IN / 2, P.MAG_Y + P.MAG_IN / 2, P.CHUTE_TOP_Z - 1, P.FUNNEL_TOP_Z + 1))
    if inner is not None:
        s = s.cut(inner)
    # bottom flange holes 4 x M3
    for hx in (-9, 9):
        for hy in (P.MAG_Y - 10, P.MAG_Y + 10):
            s = cut_cyl(s, 3.4, 8, "Z", hx, hy, P.CHUTE_TOP_Z - 2)
    # rear flange screw clearance along Y (3 each side)
    for hx in (-13, 13):
        for hz in (208, 238, 266):
            s = cut_cyl(s, 3.4, 5.0, "Y", hx, P.REAR_MAST_Y1 - 0.5, hz)
    return s


def feed_chute():
    """Gravity feed chute: top flange -> vertical stub -> steep drop -> elbow -> horizontal exit.
    The horizontal last 16 mm guides each BB into the flywheel nip at Z=125."""
    # top flange (mates under the magazine bottom flange)
    s = box(-13, 13, P.MAG_Y - 13, P.MAG_Y + 13, P.CHUTE_TOP_Z - 4.0, P.CHUTE_TOP_Z)
    # vertical stub
    s = s.union(box(-P.CHUTE_OUT / 2, P.CHUTE_OUT / 2, P.MAG_Y - P.CHUTE_OUT / 2, P.MAG_Y + P.CHUTE_OUT / 2,
                    P.CHUTE_STUB_Z0, P.CHUTE_TOP_Z))
    p0 = cq.Vector(0, P.MAG_Y, 186.0)
    pe = cq.Vector(*P.CHUTE_ELBOW)
    p1 = cq.Vector(*P.CHUTE_EXIT)
    v = pe - p0
    L = v.Length
    n = v.normalized()
    # steep outer tube
    plane = cq.Plane(origin=p0, xDir=cq.Vector(1, 0, 0), normal=n)
    angled = cq.Workplane(plane).rect(P.CHUTE_OUT, P.CHUTE_OUT).extrude(L)
    s = s.union(angled)
    # horizontal exit tube
    horiz = box(-P.CHUTE_OUT / 2, P.CHUTE_OUT / 2, pe.y, p1.y, P.BARREL_AXIS_Z - P.CHUTE_OUT / 2,
                P.BARREL_AXIS_Z + P.CHUTE_OUT / 2)
    s = s.union(horiz)
    # internal vertical channel through flange & stub
    s = s.cut(box(-P.CHUTE_IN / 2, P.CHUTE_IN / 2, P.MAG_Y - P.CHUTE_IN / 2, P.MAG_Y + P.CHUTE_IN / 2,
                  P.CHUTE_STUB_Z0 - 0.5, P.CHUTE_TOP_Z + 5))
    # internal steep channel
    start = p0 - n * 2.0
    plane2 = cq.Plane(origin=start, xDir=cq.Vector(1, 0, 0), normal=n)
    chan = cq.Workplane(plane2).rect(P.CHUTE_IN, P.CHUTE_IN).extrude(L + 4.0)
    s = s.cut(chan)
    # internal horizontal channel, open at exit
    s = s.cut(box(-P.CHUTE_IN / 2, P.CHUTE_IN / 2, pe.y - 3.0, p1.y + 1.0,
                  P.BARREL_AXIS_Z - P.CHUTE_IN / 2, P.BARREL_AXIS_Z + P.CHUTE_IN / 2))
    # rounded relief at top bend and elbow (cylinders along X; a sphere breaks OCC booleans here)
    for yy, zz in ((P.MAG_Y, 186.0), (pe.y, pe.z)):
        s = s.cut(cyl(P.CHUTE_SPHERE_R * 2.0, P.CHUTE_OUT + 2.0, "X", -(P.CHUTE_OUT / 2 + 1), yy, zz))
    # flange holes 4 x M3
    for hx in (-9, 9):
        for hy in (P.MAG_Y - 10, P.MAG_Y + 10):
            s = cut_cyl(s, 3.4, 8, "Z", hx, hy, P.CHUTE_TOP_Z - 6)
    return s


BUILDERS = {
    "base_left": lambda: base_half(-1),
    "base_right": lambda: base_half(+1),
    "base_splice": base_splice,
    "bearing_clamp": bearing_clamp,
    "pan_servo_bracket": pan_servo_bracket,
    "pan_deck": pan_deck,
    "yoke_left": yoke_left,
    "yoke_right": yoke_right,
    "tilt_servo_cap": tilt_servo_cap,
    "cradle_frame": cradle_frame,
    "launcher_sled": launcher_sled,
    "barrel": barrel,
    "flywheel": flywheel,
    "hopper_magazine": hopper_magazine,
    "feed_chute": feed_chute,
}


def build_all():
    return {name: fn() for name, fn in BUILDERS.items()}
