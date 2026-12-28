import unittest
from orion import protocol as p
from orion.calibrate import center_servos, make_calibration_json
from orion.config import ServoConfig, load_config
from orion.fire import FireLink, FireCommandError, FireLinkError
from orion.servos import ServoRig


class FakeLineTransport:
    def __init__(self, replies): self.replies = list(replies); self.sent = []
    def write_line(self, text): self.sent.append(text)
    def read_line(self, timeout=None):
        r = self.replies.pop(0)
        if isinstance(r, Exception): raise r
        return r
    def close(self): pass


class TestPwmHelpers(unittest.TestCase):
    def test_angle_to_pulse_and_duty(self):
        self.assertAlmostEqual(p.angle_to_pulse_us(0), 1500.0)
        self.assertAlmostEqual(p.angle_to_pulse_us(90), 2500.0)
        self.assertAlmostEqual(p.angle_to_pulse_us(-90), 500.0)
        self.assertAlmostEqual(p.angle_to_pulse_us(70), 1500.0 + 70 * 2000 / 180)
        self.assertAlmostEqual(p.angle_to_pulse_us(-70), 1500.0 - 70 * 2000 / 180)
        self.assertAlmostEqual(p.angle_to_pulse_us(0, 25.0), 1525.0)
        full = (1 << 16) - 1
        self.assertAlmostEqual(p.pulse_us_to_duty(1500) / full, 0.075, delta=1e-4)
        self.assertAlmostEqual(p.pulse_us_to_duty(2500) / full, 0.125, delta=1e-4)
        with self.assertRaises(p.ProtocolError):
            p.angle_to_pulse_us(91.0)
        with self.assertRaises(p.ProtocolError):
            p.angle_to_pulse_us(float("nan"))
        with self.assertRaises(p.ProtocolError):
            p.pulse_us_to_duty(300.0)
        with self.assertRaises(p.ProtocolError):
            p.pulse_us_to_duty(1500.0, freq_hz=0)
        with self.assertRaises(p.ProtocolError):
            p.pulse_us_to_duty(1500.0, res_bits=21)

    def test_clamp_and_format(self):
        self.assertEqual(p.clamp(130, -70, 70), 70.0)
        self.assertEqual(p.clamp(-130, -70, 70), -70.0)
        self.assertEqual(p.format_servo_command(-12.345, 4.2), "SERVO -12.35 4.20")
        with self.assertRaises(p.ProtocolError):
            p.format_servo_command(float("inf"), 0)
        with self.assertRaises(p.ProtocolError):
            p.clamp(float("nan"), -1, 1)


class TestServoRig(unittest.TestCase):
    class RecLink:
        def __init__(self): self.sent = []
        def command(self, cmd): self.sent.append(cmd); return {"ok": True, "cmd": "SERVO"}

    def test_command_clamps_and_applies_sign(self):
        link = self.RecLink()
        cfg = ServoConfig(pan_sign=-1, tilt_sign=1)
        rig = ServoRig.from_config(link, cfg)
        self.assertEqual(rig.command(200.0, 45.0), (70.0, 20.0))
        self.assertEqual(link.sent[-1], "SERVO -70.00 20.00")
        self.assertEqual(rig.read_angles(), (70.0, 20.0))
        self.assertEqual(rig.command(-90.0, -50.0), (-70.0, -12.0))
        self.assertEqual(link.sent[-1], "SERVO 70.00 -12.00")
        rig.enable(True); self.assertTrue(rig.enabled)
        rig.close(); self.assertFalse(rig.enabled)

    def test_rig_rejects_non_finite(self):
        link = self.RecLink(); rig = ServoRig(link, ServoConfig())
        with self.assertRaises(ValueError):
            rig.command(float("nan"), 0.0)

    def test_center_and_calibration_json(self):
        link = self.RecLink()
        res = center_servos(link)
        self.assertTrue(res["ok"])
        self.assertEqual(link.sent, ["STOP", "SERVO 0.00 0.00"])
        cfg = ServoConfig()
        cal = make_calibration_json(cfg)
        self.assertEqual(cal["servos"]["pan_min_deg"], -70.0)
        self.assertEqual(cal["servos"]["pan_max_deg"], 70.0)
        self.assertEqual(cal["servos"]["tilt_min_deg"], -12.0)
        self.assertEqual(cal["servos"]["tilt_max_deg"], 20.0)

    def test_config_clamps_geometry_and_rejects_bad_range(self):
        cfg = load_config()
        self.assertEqual((cfg.servos.pan_min_deg, cfg.servos.pan_max_deg), (-70.0, 70.0))
        cfg.servos.pan_min_deg = -999
        cfg.servos.pan_max_deg = 999
        cfg.servos.pan_sign = -3
        cfg.servos.tilt_sign = 0
        # _apply/clamp paths are exercised through a temporary JSON file
        import json, os, tempfile
        fd, path = tempfile.mkstemp(suffix=".json")
        os.close(fd)
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"servos": {"pan_min_deg": -999, "pan_max_deg": 999,
                                      "tilt_min_deg": -99, "tilt_max_deg": 99,
                                      "pan_sign": -3, "tilt_sign": 0}}, f)
            loaded = load_config(path)
            self.assertEqual((loaded.servos.pan_min_deg, loaded.servos.pan_max_deg), (-70.0, 70.0))
            self.assertEqual((loaded.servos.tilt_min_deg, loaded.servos.tilt_max_deg), (-12.0, 20.0))
            self.assertEqual((loaded.servos.pan_sign, loaded.servos.tilt_sign), (-1, 1))
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"servos": {"pan_min_deg": 50, "pan_max_deg": 10}}, f)
            with self.assertRaises(ValueError):
                load_config(path)
        finally:
            os.remove(path)


class TestFireLink(unittest.TestCase):
    def test_commands_and_json(self):
        tr = FakeLineTransport([
            '{"ok":true,"cmd":"ARM","state":"ARMED"}',
            '{"ok":true,"cmd":"FIRE","relay":true}',
            '{"ok":false,"cmd":"FIRE","detail":"cooldown_or_watchdog"}',
            '{"ok":true,"cmd":"HB"}',
            '{"ok":true,"cmd":"SERVO","servo_pan_deg":12.5,"servo_tilt_deg":3.0}',
        ])
        link = FireLink(tr)
        self.assertTrue(link.arm()["ok"])
        self.assertTrue(link.fire()["ok"])
        with self.assertRaises(FireCommandError) as cm:
            link.fire()
        self.assertEqual(cm.exception.response["detail"], "cooldown_or_watchdog")
        self.assertTrue(link.heartbeat()["ok"])
        self.assertTrue(link.servo(12.5, 3.0)["ok"])
        self.assertEqual(tr.sent, ["ARM", "FIRE", "FIRE", "HB", "SERVO 12.50 3.00"])

    def test_bad_json_and_transport_error(self):
        link = FireLink(FakeLineTransport(["not json"]))
        with self.assertRaises(FireLinkError):
            link.ping()
        link2 = FireLink(FakeLineTransport([FireLinkError("timeout")]))
        with self.assertRaises(FireLinkError):
            link2.heartbeat()


if __name__ == "__main__":
    unittest.main()
