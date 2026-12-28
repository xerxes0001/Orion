"""Servo zero-position calibration helper (requires STS3215 bus hardware)."""
import json
from typing import Any, Dict

from .config import SystemConfig, load_config
from .servos import ServoRig


def read_current_raw(servo_cfg) -> Dict[str, Any]:
    rig = ServoRig.from_config(servo_cfg)
    try:
        pan_raw, tilt_raw = rig.read_raw_positions()
        return {"pan_id": servo_cfg.pan_id, "tilt_id": servo_cfg.tilt_id,
                "pan_present_raw": int(pan_raw), "tilt_present_raw": int(tilt_raw),
                "pan_angle_deg_at_current_zero": round(rig.angles_for(pan_raw, tilt_raw)[0], 3),
                "tilt_angle_deg_at_current_zero": round(rig.angles_for(pan_raw, tilt_raw)[1], 3)}
    finally:
        rig.close()


def make_calibration_json(servo_cfg, pan_raw: int, tilt_raw: int) -> Dict[str, Any]:
    """Treat the current physical pose as pan=0 (barrel forward) and tilt=0 (level)."""
    return {"servos": {"pan_zero_ticks": int(pan_raw) % servo_cfg.ticks_per_turn,
                       "tilt_zero_ticks": int(tilt_raw) % servo_cfg.ticks_per_turn}}


def run_calibration(config_path: str = None, out_path: str = "orion_calibration.json",
                    servo_port: str = None) -> Dict[str, Any]:
    cfg: SystemConfig = load_config(config_path)
    if servo_port:
        cfg.servos.port = servo_port
    raw = read_current_raw(cfg.servos)
    cal = make_calibration_json(cfg.servos, raw["pan_present_raw"], raw["tilt_present_raw"])
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cal, f, indent=2)
    return {"raw": raw, "calibration": cal, "saved_to": out_path}
