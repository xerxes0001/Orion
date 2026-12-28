"""Top-level closed-loop controller: vision -> tracker -> servos -> ESP32 fire link."""
from dataclasses import dataclass
import time
from typing import Any, Callable, Dict, Optional

from .config import SystemConfig
from .fire import FireCommandError, FireLinkError
from .tracker import ControlState, TargetTracker


class ControllerError(RuntimeError):
    pass


@dataclass
class StepResult:
    now: float
    frame_index: int
    state: ControlState
    fired: bool
    fire_response: Optional[Dict[str, Any]]
    heartbeat_sent: bool
    armed: bool


class OrionController:
    def __init__(self, config: SystemConfig, camera, detector: Callable,
                 servos, fire, clock=time.monotonic, log: Optional[Callable[[str], None]] = None):
        self.cfg = config
        self.camera = camera
        self.detector = detector
        self.servos = servos
        self.fire = fire
        self.clock = clock
        self.log = log or (lambda msg: None)
        self.tracker = TargetTracker(config.control, config.servos)
        self.tracker.fire_interval_s = config.fire.fire_interval_s
        self.armed = False
        self.last_heartbeat: Optional[float] = None
        self.shots = 0
        self.frame_index = 0
        self.last_step: Optional[StepResult] = None

    def _fire_stop_quiet(self) -> None:
        try:
            self.fire.stop()
        except Exception as exc:  # hardware serial failure must not hide root cause
            self.log(f"STOP command failed: {exc}")

    def arm(self) -> Dict[str, Any]:
        try:
            resp = self.fire.arm()
        except Exception as exc:
            self.armed = False
            raise ControllerError(f"ARM failed: {exc}") from exc
        if not resp.get("ok", False):
            self.armed = False
            raise ControllerError(f"ARM rejected: {resp}")
        self.armed = True
        now = self.clock()
        self.last_heartbeat = now
        self.log("ARMED: automatic firing enabled")
        return resp

    def disarm(self) -> None:
        self.armed = False
        try:
            self.fire.disarm()
        except Exception as exc:
            self.log(f"DISARM error: {exc}")

    def stop(self) -> None:
        """Emergency software stop: hardware relay off + local disarmed state."""
        self.armed = False
        try:
            self.fire.stop()
        except Exception as exc:
            self.log(f"STOP error: {exc}")

    def _heartbeat_if_due(self, now: float) -> bool:
        interval = self.cfg.fire.heartbeat_interval_s
        if self.last_heartbeat is not None and (now - self.last_heartbeat) < interval:
            return False
        try:
            self.fire.heartbeat()
        except Exception as exc:
            self.armed = False
            self._fire_stop_quiet()
            raise ControllerError(f"ESP32 heartbeat failed: {exc}") from exc
        self.last_heartbeat = now
        return True

    def step(self, now: Optional[float] = None) -> StepResult:
        now = self.clock() if now is None else float(now)
        frame = self.camera.read()
        detection = self.detector(frame) if frame is not None else None
        fw = getattr(self.camera, "frame_width", getattr(self.camera, "width", self.cfg.camera.width))
        fh = getattr(self.camera, "frame_height", getattr(self.camera, "height", self.cfg.camera.height))
        state = self.tracker.update(now, detection, fw, fh)
        try:
            self.servos.command(state.pan_deg, state.tilt_deg)
        except Exception as exc:
            self.armed = False
            self._fire_stop_quiet()
            raise ControllerError(f"servo command failed: {exc}") from exc
        heartbeat_sent = self._heartbeat_if_due(now)
        fired = False
        fire_response = None
        if self.armed and self.tracker.fire_ready(now):
            try:
                fire_response = self.fire.fire()
            except FireCommandError as exc:
                fire_response = exc.response
                self.log(f"FIRE rejected: {exc.response.get('detail', exc)}")
            except Exception as exc:
                self.armed = False
                self._fire_stop_quiet()
                raise ControllerError(f"FIRE link failure: {exc}") from exc
            if fire_response is not None:
                if fire_response.get("ok", False):
                    fired = True
                    self.tracker.mark_fired(now)
                    self.shots += 1
                    self.log(f"FIRE -> ESP32 relay ON (shot {self.shots})")
                else:
                    detail = fire_response.get("detail", "unknown")
                    self.log(f"FIRE rejected: {detail}")
                    if detail in ("not_armed", "watchdog_timeout"):
                        self.armed = False
        self.frame_index += 1
        result = StepResult(now=now, frame_index=self.frame_index, state=state, fired=fired,
                            fire_response=fire_response, heartbeat_sent=heartbeat_sent,
                            armed=self.armed)
        self.last_step = result
        return result

    def run(self, max_frames: Optional[int] = None, fps: Optional[float] = None,
            sleep_fn: Callable[[float], None] = time.sleep,
            on_step: Optional[Callable[[StepResult], None]] = None) -> None:
        fps = float(fps or self.cfg.camera.fps)
        period = 1.0 / fps
        next_time = self.clock()
        try:
            while max_frames is None or self.frame_index < max_frames:
                now = self.clock()
                res = self.step(now)
                if on_step is not None:
                    on_step(res)
                next_time += period
                delay = next_time - self.clock()
                if delay > 0:
                    sleep_fn(delay)
        except KeyboardInterrupt:
            self.log("Interrupted by user")
        finally:
            self.stop()
