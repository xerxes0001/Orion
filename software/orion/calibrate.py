"""Mechanical neutral-centering helper for the PWM MG996R servos.

MG996R servos have no position feedback, so calibration is mechanical:
command both servos to 0 degrees (ESP32 1500 us centre pulse), then install
the horns with the barrel pointing forward and the cradle level.
"""
import json
from typing import Any, Dict

from .config import SystemConfig, load_config
from .fire import FireLink, SerialLineTransport
from .protocol import format_servo_command


def make_calibration_json(servo_cfg) -> Dict[str, Any]:
    return {
        "servos": {
            "pan_min_deg": float(servo_cfg.pan_min_deg),
            "pan_max_deg": float(servo_cfg.pan_max_deg),
            "tilt_min_deg": float(servo_cfg.tilt_min_deg),
            "tilt_max_deg": float(servo_cfg.tilt_max_deg),
            "pan_sign": int(servo_cfg.pan_sign),
            "tilt_sign": int(servo_cfg.tilt_sign),
        },
        "note": "MG996R PWM servos have no position feedback; horns must be fitted while centred at 0 deg.",
    }


def center_servos(link, servo_cfg=None) -> Dict[str, Any]:
    """Disarm the relay and command pan=0, tilt=0 for mechanical horn fitting."""
    link.command("STOP")
    servo_fn = getattr(link, "servo_command", None)
    if servo_fn is not None:
        resp = servo_fn(0.0, 0.0)
    else:
        resp = link.command(format_servo_command(0.0, 0.0))
    return {"pan_deg": 0.0, "tilt_deg": 0.0, "ok": bool(resp.get("ok", False)), "response": resp}


def run_calibration(config_path: str = None, out_path: str = "orion_calibration.json",
                    fire_port: str = None) -> Dict[str, Any]:
    cfg: SystemConfig = load_config(config_path)
    if fire_port:
        cfg.fire.port = fire_port
    transport = SerialLineTransport(cfg.fire.port, cfg.fire.baudrate, cfg.fire.command_timeout_s)
    link = FireLink(transport, timeout_s=cfg.fire.command_timeout_s)
    try:
        centered = center_servos(link, cfg.servos)
    finally:
        link.close()
    cal = make_calibration_json(cfg.servos)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cal, f, indent=2)
    return {
        "centered": centered,
        "calibration": cal,
        "saved_to": out_path,
        "instructions": "With servos powered and centred at 1500 us, fit both horns at pan=0 (barrel forward) and tilt=0 (cradle level), then verify small disarmed moves.",
    }
