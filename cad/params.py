"""ORION automated BB turret - all dimensions in millimetres.
Original design (2026-12-28), built from scratch for repo Orion.
Coordinate system: +X right, +Y forward (barrel), +Z up; floor Z=0.
"""
# overall limits
MAX_ENVELOPE = (300.0, 300.0, 300.0)
PRINTER_BED = (220.0, 220.0, 250.0)

# base
BASE_HX, BASE_HY = 120.0, 100.0
BASE_Z0, BASE_Z1 = 6.0, 12.0
FOOT_D, FOOT_H = 20.0, 6.0
FOOT_POS = [(-100.0, -78.0), (-100.0, 78.0), (100.0, -78.0), (100.0, 78.0)]
SPLICE_SIZE = (64.0, 12.0, 3.0)
SPLICE_Y = 93.0
BASE_PIN_POS = [(0.0, -40.0), (0.0, 40.0)]
BASE_PIN_D, BASE_PIN_L = 6.0, 8.0

# pan bearing (6-inch turntable, video reference)
BRG_OD, BRG_ID, BRG_H = 144.0, 89.0, 8.5
BRG_Z0 = BASE_Z1
BRG_Z1 = BRG_Z0 + BRG_H
CLAMP_ID, CLAMP_OD, CLAMP_H = 132.0, 172.0, 3.0
CLAMP_SCREW_R = 79.0
CLAMP_SCREW_N = 6

# pan axis (MG996R 180-class PWM servo; case 40.7 x 19.7 x 37 mm, 42.9 mm incl. spline)
PAN_SERVO_BODY = (40.7, 19.7, 37.0)   # X length, Y width, Z case height
PAN_SERVO_OVERALL_H = 42.9
PAN_SERVO_EAR_OFFSET = 26.8             # case bottom to mounting-ear underside
PAN_SERVO_EAR_T = 2.5
PAN_SERVO_EAR_LEN = 54.0                # across mounting ears
PAN_SERVO_Z0 = BASE_Z1                  # sits through bracket on base top (Z=12)
PAN_SERVO_Z1 = PAN_SERVO_Z0 + PAN_SERVO_BODY[2]
HORN_D, HORN_T = 30.0, 3.0
HORN_Z0 = 52.0                          # underside of pan deck
HORN_Z1 = HORN_Z0 + HORN_T
PAN_DECK_Z0, PAN_DECK_Z1 = 55.0, 61.0
PAN_DECK_D = 150.0
PAN_TOWER_OD, PAN_TOWER_ID = 100.0, 74.0
PAN_BRACKET_FLANGE_D, PAN_BRACKET_FLANGE_H = 66.0, 4.0
PAN_BRACKET_OUTER = (58.0, 31.0)
PAN_BRACKET_POCKET = (41.8, 20.8)
PAN_BRACKET_COLLAR_H = PAN_SERVO_EAR_OFFSET - PAN_BRACKET_FLANGE_H  # 22.8
PAN_BRACKET_EAR_PILOT_X = 24.75        # 49.5 mm mounting-hole pitch
PAN_MOUNT_R = 29.0
PAN_MOUNT_POS = [(20.506, 20.506), (-20.506, 20.506),
                 (-20.506, -20.506), (20.506, -20.506)]   # 45 deg pattern

# tilt axis (same MG996R servo, shaft along -X, ears near output side)
TILT_AXIS_Y, TILT_AXIS_Z = 0.0, 138.0
TILT_MIN_DEG, TILT_MAX_DEG = -12.0, 20.0
YOKE_X_IN, YOKE_X_OUT = 46.0, 54.0
YOKE_FOOT_Z0, YOKE_FOOT_Z1 = PAN_DECK_Z1, PAN_DECK_Z1 + 6.0
YOKE_TOP_Z = 172.0
RTWR_X0, RTWR_X1 = 46.0, 84.0
RTWR_Y = 23.0
TILT_BODY = (37.0, 19.7, 40.7)          # X depth (shaft), Y width, Z length
TILT_BODY_X0 = 47.0                     # front case face; back at X=84
TILT_BODY_X1 = TILT_BODY_X0 + TILT_BODY[0]
TILT_EAR_X0 = TILT_BODY_X1 - (PAN_SERVO_EAR_OFFSET + PAN_SERVO_EAR_T)  # 54.7
TILT_EAR_X1 = TILT_EAR_X0 + PAN_SERVO_EAR_T          # 57.2
TILT_EAR_POCKET_Z = 29.0
TILT_BODY_POCKET_Y = 10.4
TILT_BODY_POCKET_Z = 20.7
TILT_EAR_PILOT_Z = 24.75
TILT_CAP_X0, TILT_CAP_X1 = 84.0, 87.0
TILT_HORN_X0, TILT_HORN_X1 = 40.0, 44.0
BEARING_608 = (8.0, 22.0, 7.0)          # bore, OD, width
PIVOT_PIN_D = 8.0

# cradle
CRADLE_HALF_W = 40.0
CRADLE_WALL = 6.0
CRADLE_SIDE_IN = CRADLE_HALF_W - CRADLE_WALL   # 34
CRADLE_Y0, CRADLE_Y1 = -30.0, 88.0
TRAY_Z0, TRAY_Z1 = 84.0, 90.0
CRADLE_SIDE_TOP = 184.0
REAR_MAST_TOP = 270.0
REAR_MAST_Y0, REAR_MAST_Y1 = -30.0, -24.0

# launcher
BARREL_AXIS_Z = 125.0
BB_D = 6.0
WHEEL_D, WHEEL_R, WHEEL_T = 26.0, 13.0, 9.0
WHEEL_GAP = 5.4                     # dry gap between wheel rims (BB 6.0 -> 0.6 diametral squeeze)
WHEEL_CENTER_Y = 42.0
WHEEL_TOP_Z = BARREL_AXIS_Z + WHEEL_GAP / 2 + WHEEL_R     # 140.7
WHEEL_BOT_Z = BARREL_AXIS_Z - WHEEL_GAP / 2 - WHEEL_R     # 109.3
MOTOR_130_D, MOTOR_130_L, MOTOR_130_SHAFT_D, MOTOR_130_SHAFT_L = 20.0, 25.0, 2.0, 8.0
MOTOR_TOP_X0, MOTOR_TOP_X1 = -30.1, -5.1
MOTOR_BOT_X0, MOTOR_BOT_X1 = 5.1, 30.1
BARREL_ID, BARREL_OD = 6.6, 14.0
BARREL_Y0, BARREL_Y1 = 56.0, 100.0
SLED_X = 32.0
SLED_Z0, SLED_Z1 = TRAY_Z1, TRAY_Z1 + 6.0
SLED_Y0, SLED_Y1 = 8.0, 88.0

# gravity feeder
MAG_Y = -11.0
MAG_OUT, MAG_IN = 16.0, 7.0
MAG_Z0, MAG_Z1 = 200.0, 280.0
FUNNEL_TOP_Z = 286.0
FUNNEL_TOP = 30.0
MAG_FLANGE_T = 4.0
CHUTE_TOP_Z = 196.0
CHUTE_STUB_Z0 = 180.0
CHUTE_OUT = 13.0
CHUTE_IN = 7.0
CHUTE_EXIT = (0.0, 30.0, BARREL_AXIS_Z)
CHUTE_ELBOW = (0.0, 14.0, BARREL_AXIS_Z)
CHUTE_TOP_CENTER = (0.0, MAG_Y, 186.0)
CHUTE_SPHERE_R = 4.6

# colors / masses
DENSITY = {"PLA": 1.24e-3, "PETG": 1.27e-3, "TPU": 1.21e-3}  # g/mm^3
PART_MATERIAL = {
    "base_left": "PLA", "base_right": "PLA", "base_splice": "PLA",
    "bearing_clamp": "PLA", "pan_servo_bracket": "PETG", "pan_deck": "PETG",
    "yoke_left": "PETG", "yoke_right": "PETG", "tilt_servo_cap": "PETG",
    "cradle_frame": "PETG", "launcher_sled": "PETG", "barrel": "PETG",
    "flywheel": "PETG", "hopper_magazine": "PLA", "feed_chute": "PETG",
}

# software pan limits (MG996R ~180 deg class; ±70 leaves margin from endpoints, no slip ring)
PAN_MIN_DEG, PAN_MAX_DEG = -70.0, 70.0
# nominal 130 motor speed assumptions for feed/launch estimates (not measured)
MOTOR_130_RPM_MIN, MOTOR_130_RPM_MAX = 12000.0, 18000.0
MOTOR_130_RPM_NOMINAL = 15000.0
