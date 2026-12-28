import unittest
from orion import protocol as p
from orion.servos import ServoBus, ServoRig
from orion.config import ServoConfig
from orion.fire import FireLink, FireCommandError, FireLinkError


def status_frame(sid, params=b"", error=0):
    body = bytes([sid, len(params) + 2, error]) + params
    return b"\xff\xff" + body + bytes([p.checksum(body)])


class FakeSerialTransport:
    def __init__(self):
        self.written = bytearray()
        self.queue = bytearray()
        self.closed = False

    def write(self, data):
        self.written.extend(data)

    def read(self, n=256):
        if not self.queue:
            return b""
        out = bytes(self.queue[:n]); del self.queue[:n]
        return out

    def close(self):
        self.closed = True


class TestProtocolPackets(unittest.TestCase):
    def test_checksum_and_ping(self):
        self.assertEqual(p.checksum(bytes([1, 2, 1])), 0xFB)
        self.assertEqual(p.build_packet(1, p.INST_PING), b"\xff\xff\x01\x02\x01\xfb")

    def test_build_read_packet(self):
        pkt = p.build_read_packet(2, 56, 2)
        self.assertEqual(pkt[:5], b"\xff\xff\x02\x04\x02")
        self.assertEqual(pkt[5:7], bytes([56, 2]))
        self.assertEqual(pkt[-1], p.checksum(pkt[2:-1]))
        with self.assertRaises(p.ProtocolError):
            p.build_read_packet(1, 56, 0)

    def test_parse_status_buffer_and_scan(self):
        frame = status_frame(1, b"\x34\x12")
        buf = b"\x00\x01" + frame
        st = p.parse_status_from_buffer(buf, expected_id=1)
        self.assertIsNotNone(st)
        self.assertEqual(st.servo_id, 1)
        self.assertEqual(st.error, 0)
        self.assertEqual(st.params, b"\x34\x12")
        self.assertIsNone(p.parse_status_from_buffer(b"\xff\xff\x01\x04\x00\x34"))
        # bad checksum skipped
        bad = bytearray(frame); bad[-1] ^= 0xFF
        self.assertIsNone(p.parse_status_from_buffer(bytes(bad)))
        # wrong ID skipped
        self.assertIsNone(p.parse_status_from_buffer(frame, expected_id=2))

    def test_sync_write_layout(self):
        pkt = p.build_sync_write_packet(42, 2, {1: b"\x00\x08", 2: b"\x00\x07"})
        self.assertEqual(pkt[:7], b"\xff\xff\xfe\x0a\x83\x2a\x02")
        self.assertEqual(pkt[7:10], b"\x01\x00\x08")
        self.assertEqual(pkt[10:13], b"\x02\x00\x07")
        self.assertEqual(pkt[-1], p.checksum(pkt[2:-1]))
        with self.assertRaises(p.ProtocolError):
            p.build_sync_write_packet(42, 2, {1: b"\x00"})

    def test_angle_tick_conversion(self):
        self.assertEqual(p.angle_to_ticks(0), 2048)
        self.assertEqual(p.angle_to_ticks(90), 3072)
        self.assertEqual(p.angle_to_ticks(-90), 1024)
        self.assertEqual(p.angle_to_ticks(180), 0)
        self.assertEqual(p.angle_to_ticks(20, 2048, -1), 1820)
        for a in (-90, -12.5, 0, 20, 120):
            t = p.angle_to_ticks(a, 2048, 1)
            self.assertAlmostEqual(p.ticks_to_angle(t, 2048, 1), a, delta=4096 / 360.0 / 2.0 + 1e-6)
        self.assertEqual(p.decode_position(p.encode_position(3000)), 3000)
        with self.assertRaises(p.ProtocolError):
            p.encode_position(4096)


class TestServoBusAndRig(unittest.TestCase):
    def test_write_register_with_echo_and_ack(self):
        tr = FakeSerialTransport()
        bus = ServoBus(tr, timeout_s=0.02, delay_s=0.0)
        sent = p.build_write_packet(1, 40, b"\x01")
        # Echo sent packet then valid status ack; driver must skip echo and read status.
        tr.queue.extend(sent + status_frame(1))
        st = bus.write_register(1, 40, b"\x01")
        self.assertEqual(st.error, 0)
        self.assertEqual(bytes(tr.written), sent)

    def test_read_register(self):
        tr = FakeSerialTransport()
        bus = ServoBus(tr, timeout_s=0.02)
        tr.queue.extend(status_frame(2, p.encode_position(2048)))
        data = bus.read_register(2, 56, 2)
        self.assertEqual(p.decode_position(data), 2048)
        self.assertEqual(bytes(tr.written), p.build_read_packet(2, 56, 2))

    def test_rig_sync_write_clamp_and_enable(self):
        class RecBus:
            def __init__(self): self.calls = []
            def sync_write(self, address, data_len, writes): self.calls.append((address, data_len, writes))
        bus = RecBus(); cfg = ServoConfig(); rig = ServoRig(bus, cfg)
        rig.enable(True)
        self.assertEqual(bus.calls[-1], (40, 1, {1: b"\x01", 2: b"\x01"}))
        self.assertTrue(rig.enabled)
        pt, tt = rig.command(200.0, 45.0)  # both out of limits -> clamped to 120, 20
        self.assertEqual(pt, p.angle_to_ticks(120.0, cfg.pan_zero_ticks, cfg.pan_sign))
        self.assertEqual(tt, p.angle_to_ticks(20.0, cfg.tilt_zero_ticks, cfg.tilt_sign))
        addr, dlen, writes = bus.calls[-1]
        self.assertEqual((addr, dlen), (42, 2))
        self.assertEqual(p.decode_position(writes[1]), pt)
        self.assertEqual(p.decode_position(writes[2]), tt)
        self.assertAlmostEqual(rig.angles_for(pt, tt)[0], 120.0, delta=4096 / 360.0 / 2.0 + 1e-6)
        rig.enable(False)
        self.assertEqual(bus.calls[-1], (40, 1, {1: b"\x00", 2: b"\x00"}))


class FakeLineTransport:
    def __init__(self, replies): self.replies = list(replies); self.sent = []
    def write_line(self, text): self.sent.append(text)
    def read_line(self, timeout=None):
        r = self.replies.pop(0)
        if isinstance(r, Exception): raise r
        return r
    def close(self): pass


class TestFireLink(unittest.TestCase):
    def test_commands_and_json(self):
        tr = FakeLineTransport([
            '{"ok":true,"cmd":"ARM","state":"ARMED"}',
            '{"ok":true,"cmd":"FIRE","relay":true}',
            '{"ok":false,"cmd":"FIRE","detail":"cooldown_or_watchdog"}',
            '{"ok":true,"cmd":"HB"}',
        ])
        link = FireLink(tr)
        self.assertTrue(link.arm()["ok"])
        self.assertTrue(link.fire()["ok"])
        with self.assertRaises(FireCommandError) as cm:
            link.fire()
        self.assertEqual(cm.exception.response["detail"], "cooldown_or_watchdog")
        self.assertTrue(link.heartbeat()["ok"])
        self.assertEqual(tr.sent, ["ARM", "FIRE", "FIRE", "HB"])

    def test_bad_json_and_transport_error(self):
        link = FireLink(FakeLineTransport(["not json"]))
        with self.assertRaises(FireLinkError):
            link.ping()
        link2 = FireLink(FakeLineTransport([FireLinkError("timeout")]))
        with self.assertRaises(FireLinkError):
            link2.heartbeat()


if __name__ == "__main__":
    unittest.main()
