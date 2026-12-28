"""Configuration dataclasses and JSON loading for ORION."""
from dataclasses import dataclass, field, asdict
import json
from typing import Any, Dict


@dataclass
class ServoConfig:
    # Analog PWM MG996R servos driven by ESP32 GPIO18 (pan) / GPIO19 (tilt).
    # No servo serial port is needed: servo commands share the ESP32 USB link.
    pan_min_deg: float = -70.0
    pan_max_deg: float = 70.0
    tilt_min_deg: float = -12.0
    tilt_max_deg: float = 20.0
    pan_sign: int = 1
    tilt_sign: int = 1


@dataclass
class FireConfig:
    port: str = "/dev/ttyUSB0"
    baudrate: int = 115200
    heartbeat_interval_s: float = 0.25
    command_timeout_s: float = 0.35
    relay_pulse_ms: int = 600
    fire_interval_s: float = 1.5  # software-side spacing; firmware also enforces pulse+cooldown


@dataclass
class CameraConfig:
    index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30
    # HSV bounds for the orange printed target (OpenCV H 0-179, S/V 0-255)
    hsv_lower: tuple = (5, 110, 110)
    hsv_upper: tuple = (25, 255, 255)
    min_area_px: int = 400
    max_area_fraction: float = 0.25


@dataclass
class ControlConfig:
    pan_kp: float = 55.0
    pan_ki: float = 0.0
    pan_kd: float = 2.5
    tilt_kp: float = 40.0
    tilt_ki: float = 0.0
    tilt_kd: float = 2.0
    max_pan_rate_deg_s: float = 100.0
    max_tilt_rate_deg_s: float = 70.0
    deadband_x: float = 0.015
    deadband_y: float = 0.02
    lock_tolerance_x: float = 0.06
    lock_tolerance_y: float = 0.08
    lock_dwell_s: float = 0.6
    lost_timeout_s: float = 0.4
    search_enabled: bool = True
    search_rate_deg_s: float = 18.0
    search_tilt_target_deg: float = 3.0
    min_detection_confidence: float = 0.35


@dataclass
class SystemConfig:
    servos: ServoConfig = field(default_factory=ServoConfig)
    fire: FireConfig = field(default_factory=FireConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    control: ControlConfig = field(default_factory=ControlConfig)
    fov_horizontal_deg: float = 60.0   # only for simulation and rough angle mapping
    fov_vertical_deg: float = 36.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _apply_dataclass(obj: Any, values: Dict[str, Any]) -> Any:
    for k, v in (values or {}).items():
        if not hasattr(obj, k):
            raise ValueError(f"unknown config key: {k}")
        current = getattr(obj, k)
        if hasattr(current, "__dataclass_fields__") and isinstance(v, dict):
            _apply_dataclass(current, v)
        elif isinstance(current, tuple) and isinstance(v, list):
            setattr(obj, k, tuple(v))
        else:
            setattr(obj, k, v)
    return obj


def load_config(path: str = None) -> SystemConfig:
    cfg = SystemConfig()
    if path:
        with open(path, "r", encoding="utf-8") as f:
            _apply_dataclass(cfg, json.load(f))
    # Always enforce geometry limits that match cad/params.py.
    cfg.servos.tilt_min_deg = max(-12.0, cfg.servos.tilt_min_deg)
    cfg.servos.tilt_max_deg = min(20.0, cfg.servos.tilt_max_deg)
    cfg.servos.pan_min_deg = max(-70.0, cfg.servos.pan_min_deg)
    cfg.servos.pan_max_deg = min(70.0, cfg.servos.pan_max_deg)
    if cfg.servos.pan_min_deg >= cfg.servos.pan_max_deg:
        raise ValueError("servos.pan_min_deg must be less than pan_max_deg")
    if cfg.servos.tilt_min_deg >= cfg.servos.tilt_max_deg:
        raise ValueError("servos.tilt_min_deg must be less than tilt_max_deg")
    cfg.servos.pan_sign = -1 if cfg.servos.pan_sign < 0 else 1
    cfg.servos.tilt_sign = -1 if cfg.servos.tilt_sign < 0 else 1
    return cfg
