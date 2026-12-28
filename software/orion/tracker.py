"""PID aim controller, target lock state, search sweep and firing readiness (stdlib only)."""
from dataclasses import dataclass
import math
from typing import Optional

from .config import ControlConfig, ServoConfig
from .vision import TargetDetection


class PID:
    def __init__(self, kp: float, ki: float, kd: float, out_limit: float):
        self.kp, self.ki, self.kd, self.out_limit = kp, ki, kd, out_limit
        self.integral = 0.0
        self.prev_error = None

    def reset(self) -> None:
        self.integral = 0.0
        self.prev_error = None

    def update(self, error: float, dt: float) -> float:
        if dt <= 0:
            return 0.0
        # clamp differential spike and integrate with conditional anti-windup
        derivative = 0.0 if self.prev_error is None else (error - self.prev_error) / dt
        self.prev_error = error
        candidate_integral = self.integral + error * dt
        unsat = self.kp * error + self.ki * candidate_integral + self.kd * derivative
        out = max(-self.out_limit, min(self.out_limit, unsat))
        if abs(unsat) <= self.out_limit or (unsat > 0) != (error > 0):
            self.integral = candidate_integral
            if self.ki:
                out = max(-self.out_limit, min(self.out_limit,
                          self.kp * error + self.ki * self.integral + self.kd * derivative))
        return out


@dataclass
class ControlState:
    pan_deg: float
    tilt_deg: float
    pan_rate_deg_s: float
    tilt_rate_deg_s: float
    target_visible: bool
    ex: float
    ey: float
    locked: bool
    lock_progress_s: float
    searching: bool


class TargetTracker:
    def __init__(self, control: ControlConfig, servos: ServoConfig):
        self.cfg = control
        self.sc = servos
        self.pan_deg = 0.0
        self.tilt_deg = 0.0
        self._pan_pid = PID(control.pan_kp, control.pan_ki, control.pan_kd, control.max_pan_rate_deg_s)
        self._tilt_pid = PID(control.tilt_kp, control.tilt_ki, control.tilt_kd, control.max_tilt_rate_deg_s)
        self.last_time: Optional[float] = None
        self.started_at: Optional[float] = None
        self.last_seen: Optional[float] = None
        self.lock_since: Optional[float] = None
        self.locked = False
        self.search_dir = 1.0
        self.searching = False
        self.last_shot: Optional[float] = None
        self.fire_interval_s = 1.5

    def _clamp(self) -> None:
        s = self.sc
        self.pan_deg = max(s.pan_min_deg, min(s.pan_max_deg, self.pan_deg))
        self.tilt_deg = max(s.tilt_min_deg, min(s.tilt_max_deg, self.tilt_deg))

    def reset(self) -> None:
        self.pan_deg = 0.0
        self.tilt_deg = 0.0
        self._pan_pid.reset()
        self._tilt_pid.reset()
        self.last_time = None
        self.started_at = None
        self.last_seen = None
        self.lock_since = None
        self.locked = False
        self.searching = False

    def update(self, now: float, detection: Optional[TargetDetection],
               frame_width: int, frame_height: int) -> ControlState:
        dt = 0.0 if self.last_time is None else max(0.0, min(0.25, now - self.last_time))
        self.last_time = now
        if self.started_at is None:
            self.started_at = now
        cfg = self.cfg
        visible = bool(detection is not None and
                       getattr(detection, "confidence", 1.0) >= cfg.min_detection_confidence)
        ex = ey = 0.0
        pan_rate = tilt_rate = 0.0
        if visible:
            self.searching = False
            self.last_seen = now
            ex = (detection.cx - frame_width / 2.0) / (frame_width / 2.0)
            ey = (detection.cy - frame_height / 2.0) / (frame_height / 2.0)
            ex = max(-1.5, min(1.5, ex))
            ey = max(-1.5, min(1.5, ey))
            if dt > 0:
                ctrl_ex = 0.0 if abs(ex) < cfg.deadband_x else ex
                ctrl_ey = 0.0 if abs(ey) < cfg.deadband_y else ey
                pan_rate = self._pan_pid.update(ctrl_ex, dt)
                # Image y increases downward: positive ey (target below) needs negative tilt.
                tilt_rate = -self._tilt_pid.update(ctrl_ey, dt)
                self.pan_deg += pan_rate * dt
                self.tilt_deg += tilt_rate * dt
                self._clamp()
            on_target = abs(ex) <= cfg.lock_tolerance_x and abs(ey) <= cfg.lock_tolerance_y
            if on_target:
                if self.lock_since is None:
                    self.lock_since = now
                self.locked = (now - self.lock_since) >= cfg.lock_dwell_s
            else:
                self.lock_since = None
                self.locked = False
        else:
            self._pan_pid.reset()
            self._tilt_pid.reset()
            self.locked = False
            self.lock_since = None
            reference = self.last_seen if self.last_seen is not None else self.started_at
            lost_for = 0.0 if reference is None else (now - reference)
            if cfg.search_enabled and dt > 0 and lost_for >= cfg.lost_timeout_s:
                self.searching = True
                pan_rate = self.search_dir * cfg.search_rate_deg_s
                self.pan_deg += pan_rate * dt
                if self.pan_deg >= self.sc.pan_max_deg:
                    self.pan_deg = self.sc.pan_max_deg
                    self.search_dir = -1.0
                elif self.pan_deg <= self.sc.pan_min_deg:
                    self.pan_deg = self.sc.pan_min_deg
                    self.search_dir = 1.0
                # gently return tilt toward search level
                delta_t = cfg.search_tilt_target_deg - self.tilt_deg
                max_step = cfg.max_tilt_rate_deg_s * 0.35 * dt
                step = max(-max_step, min(max_step, delta_t))
                self.tilt_deg += step
                tilt_rate = step / dt if dt > 0 else 0.0
                self._clamp()
        progress = 0.0 if self.lock_since is None else max(0.0, now - self.lock_since)
        return ControlState(self.pan_deg, self.tilt_deg, pan_rate, tilt_rate, visible, ex, ey,
                            self.locked, progress, self.searching)

    def fire_ready(self, now: float) -> bool:
        if not self.locked:
            return False
        if self.last_shot is not None and (now - self.last_shot) < self.fire_interval_s:
            return False
        return True

    def mark_fired(self, now: float) -> None:
        self.last_shot = now
        # Require a fresh lock dwell after each shot even if the target stayed centered.
        self.lock_since = now
        self.locked = False
