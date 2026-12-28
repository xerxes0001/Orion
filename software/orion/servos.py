"""STS3215 serial-bus servo transport, packets and angle-level pan/tilt rig."""
import time
from typing import Dict, Optional, Tuple

from .config import ServoConfig
from .protocol import (
    ProtocolError, StatusPacket, angle_to_ticks, build_packet, build_read_packet,
    build_sync_write_packet, build_write_packet, decode_position, encode_position,
    parse_status_from_buffer, ticks_to_angle, INST_PING, INST_WRITE,
)


class ServoBusError(RuntimeError):
    pass


class SerialBusTransport:
    """Raw serial transport for a Feetech USB-to-bus servo adapter."""
    def __init__(self, port: str, baudrate: int = 1000000, timeout: float = 0.05):
        try:
            import serial  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise ServoBusError("pyserial is required for hardware use: pip install pyserial") from exc
        self._ser = serial.Serial(port=port, baudrate=baudrate, timeout=timeout)

    def write(self, data: bytes) -> None:
        self._ser.write(data)
        self._ser.flush()

    def read(self, n: int = 256) -> bytes:
        waiting = getattr(self._ser, "in_waiting", 0)
        return self._ser.read(max(n, waiting if waiting else 1))

    def reset_input(self) -> None:
        reset = getattr(self._ser, "reset_input_buffer", None)
        if reset:
            reset()

    def close(self) -> None:
        self._ser.close()


class ServoBus:
    """Low-level Feetech packet bus. Inject a transport in tests to avoid hardware."""
    def __init__(self, transport, timeout_s: float = 0.05, delay_s: float = 0.0005):
        self.transport = transport
        self.timeout_s = timeout_s
        self.delay_s = delay_s

    @classmethod
    def from_config(cls, cfg: ServoConfig) -> "ServoBus":
        return cls(SerialBusTransport(cfg.port, cfg.baudrate, cfg.timeout_s), timeout_s=cfg.timeout_s)

    def _read_status(self, expected_id: int, sent: bytes, timeout_s: Optional[float] = None) -> StatusPacket:
        """Read one status frame, discarding an adapter echo of our own packet if present."""
        timeout = self.timeout_s if timeout_s is None else timeout_s
        deadline = time.monotonic() + timeout
        buf = bytearray()
        while time.monotonic() < deadline:
            # Drop exact echo prefix if the adapter is half-duplex without echo suppression.
            if len(buf) >= len(sent) and bytes(buf[:len(sent)]) == sent:
                del buf[:len(sent)]
            pkt = parse_status_from_buffer(bytes(buf), expected_id=expected_id)
            if pkt is not None:
                return pkt
            chunk = self.transport.read(128)
            if chunk:
                buf.extend(chunk)
                continue
            # allow a tiny wait for slow servo responses
            time.sleep(0.001)
        # one last parse
        if len(buf) >= len(sent) and bytes(buf[:len(sent)]) == sent:
            del buf[:len(sent)]
        pkt = parse_status_from_buffer(bytes(buf), expected_id=expected_id)
        if pkt is None:
            raise ServoBusError(f"timeout/no valid status from servo {expected_id} (buffer={bytes(buf)!r})")
        return pkt

    def ping(self, servo_id: int) -> bool:
        pkt = build_packet(servo_id, INST_PING)
        self.transport.write(pkt)
        try:
            st = self._read_status(servo_id, pkt)
            return st.error == 0
        except ServoBusError:
            return False

    def write_register(self, servo_id: int, address: int, data: bytes, expect_ack: bool = True) -> Optional[StatusPacket]:
        pkt = build_write_packet(servo_id, address, data)
        self.transport.write(pkt)
        if not expect_ack:
            time.sleep(self.delay_s)
            return None
        return self._read_status(servo_id, pkt)

    def sync_write(self, address: int, data_len: int, writes: Dict[int, bytes]) -> None:
        pkt = build_sync_write_packet(address, data_len, writes)
        self.transport.write(pkt)
        time.sleep(self.delay_s)

    def read_register(self, servo_id: int, address: int, length: int) -> bytes:
        pkt = build_read_packet(servo_id, address, length)
        self.transport.write(pkt)
        st = self._read_status(servo_id, pkt)
        if st.error != 0:
            raise ServoBusError(f"servo {servo_id} status error 0x{st.error:02X}")
        if len(st.params) < length:
            raise ServoBusError(f"servo {servo_id} returned {len(st.params)} bytes, expected {length}")
        return st.params[:length]

    def close(self) -> None:
        close = getattr(self.transport, "close", None)
        if close:
            close()


class ServoRig:
    """Pan/tilt angle-level API over a ServoBus using calibrated zero ticks and signs."""
    def __init__(self, bus: ServoBus, cfg: ServoConfig):
        self.bus = bus
        self.cfg = cfg
        self.enabled = False

    @classmethod
    def from_config(cls, cfg: ServoConfig) -> "ServoRig":
        return cls(ServoBus.from_config(cfg), cfg)

    def _clamp(self, pan_deg: float, tilt_deg: float) -> Tuple[float, float]:
        c = self.cfg
        return (max(c.pan_min_deg, min(c.pan_max_deg, float(pan_deg))),
                max(c.tilt_min_deg, min(c.tilt_max_deg, float(tilt_deg))))

    def ticks_for(self, pan_deg: float, tilt_deg: float) -> Tuple[int, int]:
        p, t = self._clamp(pan_deg, tilt_deg)
        c = self.cfg
        return (angle_to_ticks(p, c.pan_zero_ticks, c.pan_sign, c.ticks_per_turn),
                angle_to_ticks(t, c.tilt_zero_ticks, c.tilt_sign, c.ticks_per_turn))

    def angles_for(self, pan_ticks: int, tilt_ticks: int) -> Tuple[float, float]:
        c = self.cfg
        return (ticks_to_angle(pan_ticks, c.pan_zero_ticks, c.pan_sign, c.ticks_per_turn),
                ticks_to_angle(tilt_ticks, c.tilt_zero_ticks, c.tilt_sign, c.ticks_per_turn))

    def enable(self, enable: bool = True) -> None:
        c = self.cfg
        self.bus.sync_write(c.torque_enable_addr, 1, {c.pan_id: bytes([1 if enable else 0]),
                                                       c.tilt_id: bytes([1 if enable else 0])})
        self.enabled = bool(enable)

    def command(self, pan_deg: float, tilt_deg: float) -> Tuple[int, int]:
        """Send synchronized goal positions for pan and tilt; returns clamped angles and ticks."""
        p, t = self._clamp(pan_deg, tilt_deg)
        pt, tt = self.ticks_for(p, t)
        c = self.cfg
        self.bus.sync_write(c.goal_position_addr, 2, {c.pan_id: encode_position(pt),
                                                      c.tilt_id: encode_position(tt)})
        return pt, tt

    def read_raw_positions(self) -> Tuple[int, int]:
        c = self.cfg
        pan_raw = self.bus.read_register(c.pan_id, c.present_position_addr, 2)
        tilt_raw = self.bus.read_register(c.tilt_id, c.present_position_addr, 2)
        return decode_position(pan_raw), decode_position(tilt_raw)

    def read_angles(self) -> Tuple[float, float]:
        p, t = self.read_raw_positions()
        return self.angles_for(p, t)

    def close(self) -> None:
        try:
            if self.enabled:
                self.enable(False)
        finally:
            self.bus.close()
