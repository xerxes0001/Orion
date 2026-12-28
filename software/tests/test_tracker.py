import unittest
from orion.config import ControlConfig, ServoConfig
from orion.tracker import PID, TargetTracker
from orion.vision import TargetDetection


def det(cx, cy, confidence=0.95, w=1280, h=720):
    return TargetDetection(cx=cx, cy=cy, radius=40, area=5000, confidence=confidence,
                           frame_width=w, frame_height=h)


class TestPID(unittest.TestCase):
    def test_limits_and_integral(self):
        pid = PID(2.0, 0.0, 0.0, out_limit=5.0)
        self.assertEqual(pid.update(10.0, 0.1), 5.0)
        pid_i = PID(0.0, 1.0, 0.0, out_limit=0.15)
        outs = [pid_i.update(1.0, 0.1) for _ in range(10)]
        self.assertTrue(all(o <= 0.15 for o in outs))
        self.assertAlmostEqual(outs[0], 0.1)
        self.assertLessEqual(pid_i.integral, 0.15)
        self.assertGreaterEqual(pid_i.integral, 0.1)

    def test_disabled_dt(self):
        self.assertEqual(PID(1, 1, 1, 10).update(1.0, 0.0), 0.0)


class TestTargetTracker(unittest.TestCase):
    def setUp(self):
        self.cfg = ControlConfig(pan_kp=30, pan_kd=0, tilt_kp=25, tilt_kd=0, search_rate_deg_s=20)
        self.scfg = ServoConfig()
        self.tr = TargetTracker(self.cfg, self.scfg)

    def test_centered_target_locks_after_dwell(self):
        s = self.tr.update(0.0, det(640, 360), 1280, 720)
        self.assertTrue(s.target_visible); self.assertFalse(s.locked)
        s = self.tr.update(0.3, det(640, 360), 1280, 720)
        self.assertFalse(s.locked)
        s = self.tr.update(0.6, det(640, 360), 1280, 720)
        self.assertTrue(s.locked)
        self.assertTrue(self.tr.fire_ready(0.6))

    def test_off_target_no_lock_and_direction(self):
        self.tr.update(0.0, det(900, 360), 1280, 720)   # target right -> pan increases
        s = self.tr.update(0.2, det(900, 360), 1280, 720)
        self.assertGreater(s.pan_deg, 0.0)
        self.assertFalse(s.locked)
        # target above center (cy < 360) -> tilt increases (up)
        tr2 = TargetTracker(self.cfg, self.scfg)
        tr2.update(0.0, det(640, 100), 1280, 720)
        s2 = tr2.update(0.2, det(640, 100), 1280, 720)
        self.assertGreater(s2.tilt_deg, 0.0)

    def test_deadband_and_limits(self):
        tr = TargetTracker(self.cfg, ServoConfig())
        tr.pan_deg = 119.9; tr.tilt_deg = 19.9
        tr.update(0.0, det(1270, 10), 1280, 720)
        s = tr.update(0.5, det(1270, 10), 1280, 720)
        self.assertLessEqual(s.pan_deg, 120.0); self.assertLessEqual(s.tilt_deg, 20.0)
        # deadband keeps aim still
        tr2 = TargetTracker(self.cfg, ServoConfig())
        tr2.pan_deg = 10.0
        s0 = tr2.update(0.0, det(640 + int(0.005 * 640), 360), 1280, 720)
        s1 = tr2.update(0.1, det(640 + int(0.005 * 640), 360), 1280, 720)
        self.assertAlmostEqual(s1.pan_deg, 10.0, places=6)

    def test_target_loss_resets_lock_and_search_sweeps(self):
        tr = TargetTracker(self.cfg, ServoConfig())
        tr.update(0.0, det(640, 360), 1280, 720)
        self.assertTrue(tr.update(0.7, det(640, 360), 1280, 720).locked)
        s = tr.update(0.8, None, 1280, 720)
        self.assertFalse(s.locked); self.assertFalse(s.searching)
        s = tr.update(1.3, None, 1280, 720)  # beyond 0.4 s lost timeout
        self.assertTrue(s.searching)
        self.assertGreater(s.pan_deg, 0.0)

    def test_search_reverses_at_pan_limit(self):
        tr = TargetTracker(self.cfg, ServoConfig())
        tr.pan_deg = 119.5
        tr.update(0.0, None, 1280, 720)
        tr.update(0.1, None, 1280, 720)
        before = tr.search_dir
        s = tr.update(0.6, None, 1280, 720)
        self.assertTrue(s.searching)
        self.assertEqual(s.pan_deg, 120.0)
        self.assertEqual(tr.search_dir, -before)
        s = tr.update(0.7, None, 1280, 720)
        self.assertLess(s.pan_deg, 120.0)

    def test_search_disabled_holds(self):
        tr = TargetTracker(ControlConfig(search_enabled=False), ServoConfig())
        tr.pan_deg = 12.0
        tr.update(0.0, None, 1280, 720)
        s = tr.update(2.0, None, 1280, 720)
        self.assertFalse(s.searching); self.assertEqual(s.pan_deg, 12.0)

    def test_fire_readiness_spacing_and_reset_after_shot(self):
        tr = TargetTracker(self.cfg, ServoConfig())
        tr.fire_interval_s = 1.5
        tr.update(0.0, det(640, 360), 1280, 720)
        tr.update(0.7, det(640, 360), 1280, 720)
        self.assertTrue(tr.fire_ready(0.7))
        tr.mark_fired(0.7)
        self.assertFalse(tr.fire_ready(0.8))
        s = tr.update(0.8, det(640, 360), 1280, 720)
        self.assertFalse(s.locked)  # fresh dwell required
        s = tr.update(1.4, det(640, 360), 1280, 720)
        self.assertTrue(s.locked)
        self.assertFalse(tr.fire_ready(1.5))  # interval not yet passed
        tr.update(2.0, det(640, 360), 1280, 720)
        s = tr.update(2.2, det(640, 360), 1280, 720)
        self.assertTrue(tr.fire_ready(2.2))


if __name__ == "__main__":
    unittest.main()
