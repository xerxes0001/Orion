import unittest
from orion.config import ControlConfig, FireConfig, SystemConfig
from orion.controller import ControllerError, OrionController
from orion.sim import SimFireLink, VirtualClock, run_demo
from orion.vision import TargetDetection


class ManualClock:
    def __init__(self, t=0.0): self.t = t
    def __call__(self): return self.t
    def set(self, t): self.t = t


class StubCamera:
    frame_width = 1280
    frame_height = 720
    def __init__(self): self.closed = False
    def read(self): return object()
    def close(self): self.closed = True


class StubServos:
    def __init__(self): self.cmds = []
    def command(self, p, t):
        self.cmds.append((p, t)); return (p, t)


class StubFire:
    def __init__(self, response=None):
        self.calls = []
        self.response = response or {"ok": True}
        self.armed = False
    def heartbeat(self): self.calls.append("HB"); return {"ok": True}
    def arm(self): self.calls.append("ARM"); self.armed = True; return {"ok": True, "state": "ARMED"}
    def disarm(self): self.calls.append("DISARM"); self.armed = False; return {"ok": True}
    def stop(self): self.calls.append("STOP"); self.armed = False; return {"ok": True}
    def fire(self):
        self.calls.append("FIRE")
        return dict(self.response, cmd="FIRE")


def centered():
    return TargetDetection(cx=640, cy=360, radius=40, area=5000, confidence=0.95,
                           frame_width=1280, frame_height=720)


class TestClosedLoopDemo(unittest.TestCase):
    def test_armed_demo_tracks_search_fires_within_limits(self):
        s = run_demo(frames=300, armed=True)
        self.assertEqual(s["frames"], 300)
        self.assertGreaterEqual(s["shots"], 2)
        self.assertTrue(s["within_limits"])
        self.assertLess(s["final_abs_error_deg"], 1.0)
        self.assertEqual(s["fire_rejections"], 0)
        self.assertIsNotNone(s["first_lock_time_s"])
        times = s["shot_times_s"]
        self.assertTrue(all(b - a >= 1.5 - 1e-6 for a, b in zip(times, times[1:])))

    def test_disarmed_demo_never_fires(self):
        s = run_demo(frames=180, armed=False)
        self.assertEqual(s["shots"], 0)
        self.assertLess(s["final_abs_error_deg"], 1.0)
        self.assertTrue(s["within_limits"])

    def test_demo_no_target_search_no_fire(self):
        s = run_demo(frames=150, armed=True, target_pan_deg=260.0)
        self.assertEqual(s["shots"], 0)
        self.assertTrue(s["within_limits"])


class TestControllerSafetyGating(unittest.TestCase):
    def make(self, fire_response=None):
        cfg = SystemConfig()
        cfg.control.pan_kp = 0; cfg.control.pan_kd = 0
        cfg.control.tilt_kp = 0; cfg.control.tilt_kd = 0
        clock = ManualClock(0.0)
        cam = StubCamera(); servos = StubServos(); fire = StubFire(fire_response)
        ctrl = OrionController(cfg, cam, lambda f: centered(), servos, fire, clock=clock)
        return cfg, clock, ctrl, fire, servos

    def test_fire_only_when_armed_and_locked_with_heartbeat(self):
        cfg, clock, ctrl, fire, servos = self.make()
        clock.set(0.0); ctrl.step()
        self.assertNotIn("FIRE", fire.calls)
        ctrl.arm()
        clock.set(0.3); ctrl.step()          # lock dwell not yet complete
        self.assertNotIn("FIRE", fire.calls)
        clock.set(0.62); ctrl.step()         # dwell 0.6 s reached; fires
        self.assertEqual(fire.calls.count("FIRE"), 1)
        self.assertEqual(ctrl.shots, 1)
        # heartbeat at 0.25 s interval
        self.assertGreaterEqual(fire.calls.count("HB"), 2)
        # Next shot requires lock dwell + fire interval
        clock.set(0.9); ctrl.step(); self.assertEqual(ctrl.shots, 1)
        clock.set(1.3); ctrl.step(); self.assertEqual(ctrl.shots, 1)  # relocked at 0.62+0.6=1.22, interval needs +1.5
        clock.set(2.13); ctrl.step(); self.assertEqual(ctrl.shots, 2)

    def test_blocking_detection_prevents_fire(self):
        cfg, clock, ctrl, fire, servos = self.make()
        ctrl.detector = lambda f: TargetDetection(cx=1100, cy=360, radius=40, area=5000,
                                                  confidence=0.95, frame_width=1280, frame_height=720)
        ctrl.arm()
        for t in (0.0, 0.2, 0.4, 0.8, 1.2, 2.0):
            clock.set(t); ctrl.step()
        self.assertNotIn("FIRE", fire.calls)

    def test_low_confidence_detection_is_ignored(self):
        cfg, clock, ctrl, fire, servos = self.make()
        ctrl.detector = lambda f: TargetDetection(cx=640, cy=360, radius=40, area=5000,
                                                  confidence=0.1, frame_width=1280, frame_height=720)
        ctrl.arm()
        for t in (0.0, 0.3, 0.7, 1.2):
            clock.set(t); ctrl.step()
        self.assertNotIn("FIRE", fire.calls)

    def test_disarm_and_stop_cut_fire(self):
        cfg, clock, ctrl, fire, servos = self.make()
        clock.set(0.0); ctrl.step()
        ctrl.arm(); clock.set(0.7); ctrl.step(); self.assertEqual(ctrl.shots, 1)
        ctrl.disarm()
        self.assertIn("DISARM", fire.calls)
        clock.set(2.5); ctrl.step()
        self.assertEqual(ctrl.shots, 1)
        ctrl.arm(); clock.set(4.2); ctrl.step(); self.assertEqual(ctrl.shots, 2)
        ctrl.stop()
        self.assertIn("STOP", fire.calls)
        self.assertFalse(ctrl.armed)

    def test_rejected_fire_not_counted_and_can_recover(self):
        cfg, clock, ctrl, fire, servos = self.make({"ok": False, "detail": "cooldown_or_watchdog"})
        clock.set(0.0); ctrl.step()
        ctrl.arm(); clock.set(0.7); ctrl.step()
        self.assertEqual(ctrl.shots, 0)
        self.assertEqual(fire.calls.count("FIRE"), 1)
        self.assertTrue(ctrl.armed)
        fire.response = {"ok": True}
        clock.set(0.8); ctrl.step()
        self.assertEqual(ctrl.shots, 1)

    def test_not_armed_response_forces_local_disarm(self):
        cfg, clock, ctrl, fire, servos = self.make({"ok": False, "detail": "not_armed"})
        clock.set(0.0); ctrl.step()
        ctrl.arm(); clock.set(0.7); ctrl.step()
        self.assertFalse(ctrl.armed)
        fire.response = {"ok": True}
        clock.set(2.5); ctrl.step()
        self.assertEqual(ctrl.shots, 0)

    def test_heartbeat_failure_stops_and_disarms(self):
        cfg, clock, ctrl, fire, servos = self.make()
        def fail_hb(): fire.calls.append("HB"); raise RuntimeError("serial lost")
        fire.heartbeat = fail_hb
        ctrl.arm(); clock.set(0.3)
        with self.assertRaises(ControllerError):
            ctrl.step()
        self.assertFalse(ctrl.armed)
        self.assertIn("STOP", fire.calls)

    def test_servo_failure_stops_and_disarms(self):
        cfg, clock, ctrl, fire, servos = self.make()
        def bad_cmd(p, t): raise RuntimeError("servo link lost")
        servos.command = bad_cmd
        ctrl.arm()
        with self.assertRaises(ControllerError):
            ctrl.step()
        self.assertFalse(ctrl.armed)
        self.assertIn("STOP", fire.calls)


class TestSimFireLinkMirrorsFirmware(unittest.TestCase):
    def test_pulse_cooldown_watchdog(self):
        clock = VirtualClock(0.0)
        fire = SimFireLink(FireConfig(), clock)
        self.assertFalse(fire.fire()["ok"])          # disarmed at boot
        self.assertTrue(fire.arm()["ok"])
        clock.advance(0.1)
        self.assertTrue(fire.fire()["ok"])           # fires at 0.1; relay off at 0.7
        self.assertTrue(fire.status()["relay"])
        clock.advance(0.7)                           # t=0.8: pulse over, cooldown until 1.4
        st = fire.status()
        self.assertFalse(st["relay"]); self.assertEqual(st["state"], "ARMED")
        self.assertFalse(fire.fire()["ok"])          # still cooling down
        clock.advance(0.7)                           # t=1.5: cooldown done
        self.assertTrue(fire.fire()["ok"])           # second shot; pulse off at 2.1, cd until 2.8
        self.assertEqual(fire.fire_count, 2)
        clock.advance(0.7)                           # t=2.2
        self.assertFalse(fire.status()["relay"])
        clock.advance(1.6)                           # t=3.8: >1.5 s since last command
        st = fire.status()
        self.assertEqual(st["state"], "DISARMED")
        self.assertFalse(st["relay"])
        self.assertFalse(fire.fire()["ok"])
        # STOP cuts relay immediately and disarms
        fire.heartbeat(); self.assertTrue(fire.arm()["ok"])
        clock.advance(0.1)
        self.assertTrue(fire.fire()["ok"])
        fire.stop()
        st = fire.status()
        self.assertFalse(st["relay"]); self.assertEqual(st["state"], "DISARMED")


if __name__ == "__main__":
    unittest.main()
