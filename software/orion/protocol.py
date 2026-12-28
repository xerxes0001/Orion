"""ORION PWM-servo helpers and ESP32 JSON-line command framing.

The MG996R servos are standard 50 Hz hobby PWM servos driven directly by the
ESP32 (GPIO18 pan, GPIO19 tilt). Angle commands are sent over the same USB
serial line as the firing commands; there is no separate servo bus.
"""
import math


class ProtocolError(ValueError):
    pass


SERVO_PWM_FREQ_HZ = 50
SERVO_PWM_RES_BITS = 16
SERVO_PULSE_MIN_US = 500.0
SERVO_PULSE_MAX_US = 2500.0
SERVO_PULSE_CENTER_US = 1500.0
SERVO_US_PER_DEG = 2000.0 / 180.0   # 500..2500 us maps to a 180 deg class servo
SERVO_PAN_MIN_DEG = -70.0
SERVO_PAN_MAX_DEG = 70.0
SERVO_TILT_MIN_DEG = -12.0
SERVO_TILT_MAX_DEG = 20.0


def clamp(value: float, lo: float, hi: float) -> float:
    if not math.isfinite(float(value)):
        raise ProtocolError("angle must be finite")
    return max(float(lo), min(float(hi), float(value)))


def angle_to_pulse_us(angle_deg: float, trim_us: float = 0.0) -> float:
    """Convert logical servo angle (0 = centred) to PWM high time."""
    if not math.isfinite(float(angle_deg)):
        raise ProtocolError("angle must be finite")
    pulse = SERVO_PULSE_CENTER_US + float(angle_deg) * SERVO_US_PER_DEG + float(trim_us)
    if not SERVO_PULSE_MIN_US <= pulse <= SERVO_PULSE_MAX_US:
        raise ProtocolError(f"pulse {pulse:.1f} us outside {SERVO_PULSE_MIN_US:.0f}..{SERVO_PULSE_MAX_US:.0f} us")
    return pulse


def pulse_us_to_duty(pulse_us: float, freq_hz: float = SERVO_PWM_FREQ_HZ,
                     res_bits: int = SERVO_PWM_RES_BITS) -> int:
    if not SERVO_PULSE_MIN_US <= float(pulse_us) <= SERVO_PULSE_MAX_US:
        raise ProtocolError("pulse out of servo range")
    if freq_hz <= 0 or not 1 <= res_bits <= 20:
        raise ProtocolError("invalid PWM frequency/resolution")
    period_us = 1_000_000.0 / float(freq_hz)
    duty = int(round((float(pulse_us) / period_us) * ((1 << int(res_bits)) - 1)))
    return max(0, min((1 << int(res_bits)) - 1, duty))


def format_servo_command(pan_deg: float, tilt_deg: float) -> str:
    """Format the ESP32 SERVO command; inputs must already be clamped."""
    if not (math.isfinite(float(pan_deg)) and math.isfinite(float(tilt_deg))):
        raise ProtocolError("servo angles must be finite")
    return f"SERVO {float(pan_deg):.2f} {float(tilt_deg):.2f}"
