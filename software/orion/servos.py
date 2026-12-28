"""ESP32-driven PWM servo rig for the two MG996R pan/tilt servos.

The rig owns no serial port: servo commands share the ESP32 FireLink serial
transport, which keeps the laptop to one USB serial device.
"""
import math
from typing import Tuple

from .config import ServoConfig
from .protocol import format_servo_command


class ServoCommandError(RuntimeError):
    pass


class ServoRig:
    """Angle-level pan/tilt API over an ESP32 JSON-line link."""

    def __init__(self, link, cfg: ServoConfig):
        self.link = link
        self.cfg = cfg
        self.enabled = False
        self.last_angles: Tuple[float, float] = (0.0, 0.0)
        self.last_response = None

    @classmethod
    def from_config(cls, link, cfg: ServoConfig) -> "ServoRig":
        return cls(link, cfg)

    def _clamp(self, pan_deg: float, tilt_deg: float) -> Tuple[float, float]:
        c = self.cfg
        if not (math.isfinite(float(pan_deg)) and math.isfinite(float(tilt_deg))):
            raise ValueError("servo angles must be finite")
        p = max(c.pan_min_deg, min(c.pan_max_deg, float(pan_deg)))
        t = max(c.tilt_min_deg, min(c.tilt_max_deg, float(tilt_deg)))
        return p, t

    def enable(self, enable: bool = True) -> None:
        """Enable/disable software tracking of the commanded servo state.

        MG996R servos have no torque-enable register; they hold position while
        the ESP32 PWM signal is present. The ESP32 centres them at boot.
        """
        self.enabled = bool(enable)

    def command(self, pan_deg: float, tilt_deg: float) -> Tuple[float, float]:
        """Clamp logical pan/tilt and send one atomic SERVO command to ESP32."""
        p, t = self._clamp(pan_deg, tilt_deg)
        c = self.cfg
        # Apply mechanical sign convention after clamping logical angles.
        sent_pan = p * c.pan_sign
        sent_tilt = t * c.tilt_sign
        command = format_servo_command(sent_pan, sent_tilt)
        servo_fn = getattr(self.link, "servo_command", None)
        if servo_fn is not None:
            resp = servo_fn(sent_pan, sent_tilt)
        else:
            resp = self.link.command(command)
        if isinstance(resp, dict) and not resp.get("ok", True):
            raise ServoCommandError(f"ESP32 rejected {command}: {resp}")
        self.last_response = resp
        self.last_angles = (p, t)
        return p, t

    def center(self) -> Tuple[float, float]:
        return self.command(0.0, 0.0)

    def read_angles(self) -> Tuple[float, float]:
        """Return last commanded logical angles (MG996R has no position feedback)."""
        return self.last_angles

    def close(self) -> None:
        # The FireLink owns and closes the shared serial transport.
        self.enabled = False
