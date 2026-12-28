"""Software-in-the-loop simulator for ORION: virtual clock, camera, servos and ESP32 relay FSM."""
from dataclasses import dataclass
import math
from typing import Any, Dict, List, Optional

from .config import SystemConfig
from .controller import OrionController, StepResult
from .vision import TargetDetection


class VirtualClock:
    def __init__(self, t: float = 0.0):
        self.t = float(t)

    def __call__(self) -> float:
        return self.t

    def advance(self, dt: float) -> None:
        self.t += float(dt)


@dataclass
class SimFrame:
    t: float
    detection: Optional[TargetDetection]


class SimServoRig:
    def __init__(self, cfg):
        self.cfg = cfg
        self.pan_deg = 0.0
        self.tilt_deg = 0.0
        self.enabled = False
        self.commands = 0

    def enable(self, enable: bool = True) -> None:
        self.enabled = bool(enable)

    def command(self, pan_deg: float, tilt_deg: float):
        self.pan_deg = max(self.cfg.pan_min_deg, min(self.cfg.pan_max_deg, float(pan_deg)))
        self.tilt_deg = max(self.cfg.tilt_min_deg, min(self.cfg.tilt_max_deg, float(tilt_deg)))
        self.commands += 1
        return (self.pan_deg, self.tilt_deg)

    def read_angles(self):
        return (self.pan_deg, self.tilt_deg)

    def close(self) -> None:
        self.enabled = False


class SimCamera:
    def __init__(self, cfg: SystemConfig, servos: SimServoRig, clock: VirtualClock,
                 target_pan_deg: float = 38.0, target_tilt_deg: float = 5.0,
                 target_radius_px: float = 55.0, noise_px: float = 0.0):
        self.cfg = cfg
        self.servos = servos
        self.clock = clock
        self.target_pan_deg = target_pan_deg
        self.target_tilt_deg = target_tilt_deg
        self.target_radius_px = target_radius_px
        self.noise_px = noise_px
        self.width = cfg.camera.width
        self.height = cfg.camera.height
        self.frame_width = self.width
        self.frame_height = self.height
        self.frames = 0

    def read(self) -> Optional[SimFrame]:
        self.frames += 1
        t = self.clock()
        half_h = self.cfg.fov_horizontal_deg / 2.0
        half_v = self.cfg.fov_vertical_deg / 2.0
        # target world angles are static unless a subclass/demo moves them
        ex = (self.target_pan_deg - self.servos.pan_deg) / half_h
        ey = (self.servos.tilt_deg - self.target_tilt_deg) / half_v
        det = None
        if abs(ex) <= 1.02 and abs(ey) <= 1.02:
            cx = self.width / 2.0 + ex * (self.width / 2.0)
            cy = self.height / 2.0 + ey * (self.height / 2.0)
            if self.noise_px:
                cx += self.noise_px * math.sin(37.0 * t)
                cy += self.noise_px * math.cos(29.0 * t)
            det = TargetDetection(cx=cx, cy=cy, radius=self.target_radius_px,
                                  area=math.pi * self.target_radius_px ** 2,
                                  confidence=0.95, frame_width=self.width, frame_height=self.height)
        return SimFrame(t=t, detection=det)

    def close(self) -> None:
        pass


def sim_detector(frame: Optional[SimFrame]) -> Optional[TargetDetection]:
    return None if frame is None else frame.detection


class SimFireLink:
    """Python mirror of firmware/include/relay_fsm.h for software-in-the-loop tests."""
    def __init__(self, cfg, clock: VirtualClock):
        self.cfg = cfg
        self.clock = clock
        self.armed = False
        self.relay_on = False
        self.pulse_ms = cfg.relay_pulse_ms
        self.cooldown_ms = 700
        self.watchdog_ms = 1500
        self.last_hb = clock()
        self.off_at = clock()
        self.cooldown_until = clock()
        self.fire_count = 0
        self.shot_times: List[float] = []
        self.rejections: List[Dict[str, Any]] = []

    def _time_reached(self, now: float, deadline: float) -> bool:
        return now >= deadline

    def _update(self, now: float) -> None:
        if self.armed and (now - self.last_hb) > (self.watchdog_ms / 1000.0):
            self.armed = False
            if self.relay_on:
                self.relay_on = False
                self.cooldown_until = now + self.cooldown_ms / 1000.0
            return
        if self.relay_on and self._time_reached(now, self.off_at):
            self.relay_on = False
            # Firmware update() runs every loop, so cooldown starts at the scheduled off time.
            self.cooldown_until = max(self.cooldown_until, self.off_at + self.cooldown_ms / 1000.0)

    def _response(self, ok: bool, cmd: str, detail: str, now: float) -> Dict[str, Any]:
        return {"ok": ok, "cmd": cmd, "state": "ARMED" if self.armed else "DISARMED",
                "relay": self.relay_on, "fire_count": self.fire_count,
                "cooldown_ms": int(max(0.0, self.cooldown_until - now) * 1000),
                "pulse_left_ms": int(max(0.0, self.off_at - now) * 1000) if self.relay_on else 0,
                "watchdog_ok": (now - self.last_hb) <= (self.watchdog_ms / 1000.0),
                "detail": detail}

    def heartbeat(self) -> Dict[str, Any]:
        now = self.clock(); self._update(now); self._refresh(now)
        return self._response(True, "HB", "heartbeat", now)

    def _refresh(self, now: float) -> None:
        self.last_hb = now

    def ping(self) -> Dict[str, Any]:
        return self.heartbeat()

    def status(self) -> Dict[str, Any]:
        now = self.clock(); self._update(now); self._refresh(now)
        return self._response(True, "STATUS", "status", now)

    def arm(self) -> Dict[str, Any]:
        now = self.clock(); self.last_hb = now; self._update(now)
        self.armed = True
        return self._response(True, "ARM", "armed", now)

    def disarm(self) -> Dict[str, Any]:
        now = self.clock(); self._refresh(now); self.armed = False
        if self.relay_on:
            self.relay_on = False
            self.cooldown_until = now + self.cooldown_ms / 1000.0
        return self._response(True, "DISARM", "disarmed", now)

    def stop(self) -> Dict[str, Any]:
        now = self.clock(); self._refresh(now); self.armed = False
        if self.relay_on:
            self.relay_on = False
            self.cooldown_until = now + self.cooldown_ms / 1000.0
        return self._response(True, "STOP", "stopped_disarmed", now)

    def fire(self) -> Dict[str, Any]:
        now = self.clock()
        self._update(now)
        if not self.armed:
            resp = self._response(False, "FIRE", "not_armed", now)
            self.rejections.append(resp)
            return resp
        if self.relay_on:
            resp = self._response(False, "FIRE", "busy_relay_on", now)
            self.rejections.append(resp)
            return resp
        if not self._time_reached(now, self.cooldown_until):
            resp = self._response(False, "FIRE", "cooldown_or_watchdog", now)
            self.rejections.append(resp)
            return resp
        self._refresh(now)
        self.relay_on = True
        self.off_at = now + self.pulse_ms / 1000.0
        self.fire_count += 1
        self.shot_times.append(now)
        return self._response(True, "FIRE", "relay_on", now)

    def set_pulse_ms(self, ms: int) -> Dict[str, Any]:
        self.pulse_ms = max(250, min(2000, int(ms)))
        return self._response(True, "PULSE", "pulse_updated", self.clock())


def run_demo(frames: int = 360, armed: bool = True, config: Optional[SystemConfig] = None,
             target_pan_deg: float = 38.0, target_tilt_deg: float = 5.0,
             verbose: bool = False) -> Dict[str, Any]:
    cfg = config or SystemConfig()
    clock = VirtualClock(0.0)
    servos = SimServoRig(cfg.servos)
    camera = SimCamera(cfg, servos, clock, target_pan_deg=target_pan_deg, target_tilt_deg=target_tilt_deg)
    fire = SimFireLink(cfg.fire, clock)
    logs: List[str] = []
    controller = OrionController(cfg, camera, sim_detector, servos, fire, clock=clock,
                                 log=logs.append if verbose else None)
    if armed:
        controller.arm()
    samples = []

    def on_step(res: StepResult) -> None:
        err = math.hypot(res.state.pan_deg - target_pan_deg, res.state.tilt_deg - target_tilt_deg)
        samples.append({"t": res.now, "pan": res.state.pan_deg, "tilt": res.state.tilt_deg,
                        "err": err, "locked": res.state.locked, "visible": res.state.target_visible,
                        "fired": res.fired, "searching": res.state.searching})

    controller.run(max_frames=frames, fps=cfg.camera.fps, sleep_fn=clock.advance, on_step=on_step)
    tail = samples[-max(1, int(cfg.camera.fps * 0.5)):]
    return {
        "frames": len(samples),
        "duration_s": round(samples[-1]["t"], 2) if samples else 0.0,
        "armed": armed,
        "shots": controller.shots,
        "shot_times_s": [round(t, 2) for t in fire.shot_times],
        "locked_frames": sum(1 for s in samples if s["locked"]),
        "first_lock_time_s": next((round(s["t"], 2) for s in samples if s["locked"]), None),
        "first_fire_time_s": round(fire.shot_times[0], 2) if fire.shot_times else None,
        "target_pan_deg": target_pan_deg,
        "target_tilt_deg": target_tilt_deg,
        "final_pan_deg": round(samples[-1]["pan"], 3) if samples else 0.0,
        "final_tilt_deg": round(samples[-1]["tilt"], 3) if samples else 0.0,
        "final_abs_error_deg": round(samples[-1]["err"], 3) if samples else None,
        "mean_abs_error_last_half_second_deg": round(sum(s["err"] for s in tail) / len(tail), 3) if tail else None,
        "servo_commands": servos.commands,
        "within_limits": (cfg.servos.pan_min_deg <= servos.pan_deg <= cfg.servos.pan_max_deg and
                          cfg.servos.tilt_min_deg <= servos.tilt_deg <= cfg.servos.tilt_max_deg),
        "fire_rejections": len(fire.rejections),
        "log_tail": logs[-8:],
    }
