"""Feetech STS3215 serial-bus packet helpers and ESP32 JSON-line framing.

STS3215 register addresses used here (verify against your servo manual):
  Torque_Enable = 40 (0x28, 1 byte)
  Goal_Position = 42 (0x2A, 2 bytes little-endian, 0..4095)
  Present_Position = 56 (0x38, 2 bytes little-endian, 0..4095)
Packet: FF FF ID LEN INST PARAMS... CHECKSUM ; LEN = len(params)+2 ;
CHECKSUM = ~(ID + LEN + INST + sum(PARAMS)) & 0xFF.
Status: FF FF ID LEN ERROR PARAMS... CHECKSUM ; LEN = len(params)+2.
"""
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict

INST_PING = 0x01
INST_READ = 0x02
INST_WRITE = 0x03
INST_REG_WRITE = 0x04
INST_ACTION = 0x05
INST_SYNC_READ = 0x82
INST_SYNC_WRITE = 0x83
BROADCAST_ID = 0xFE


class ProtocolError(ValueError):
    pass


def checksum(body: bytes) -> int:
    """body = ID,LEN,INST/PARAMS bytes after the two 0xFF header bytes (excludes checksum)."""
    return (~sum(body)) & 0xFF


def build_packet(servo_id: int, instruction: int, params: bytes = b"") -> bytes:
    if not 0 <= servo_id <= 0xFE:
        raise ProtocolError("servo_id out of range")
    if not 0 <= instruction <= 0xFF:
        raise ProtocolError("instruction out of range")
    params = bytes(params)
    length = len(params) + 2
    if length > 0xFE:
        raise ProtocolError("packet too long")
    body = bytes([servo_id & 0xFF, length, instruction & 0xFF]) + params
    return bytes([0xFF, 0xFF]) + body + bytes([checksum(body)])


def build_read_packet(servo_id: int, address: int, length: int) -> bytes:
    if not 0 <= address <= 0xFF or not 1 <= length <= 0xFF:
        raise ProtocolError("invalid read address/length")
    return build_packet(servo_id, INST_READ, bytes([address & 0xFF, length & 0xFF]))


def build_write_packet(servo_id: int, address: int, data: bytes) -> bytes:
    data = bytes(data)
    if not 0 <= address <= 0xFF or not data:
        raise ProtocolError("invalid write address/data")
    return build_packet(servo_id, INST_WRITE, bytes([address & 0xFF]) + data)


def build_sync_write_packet(address: int, data_len: int, writes: Dict[int, bytes]) -> bytes:
    if not writes:
        raise ProtocolError("sync write needs at least one servo")
    params = bytearray([address & 0xFF, data_len & 0xFF])
    for sid, data in writes.items():
        data = bytes(data)
        if len(data) != data_len:
            raise ProtocolError(f"servo {sid}: expected {data_len} data bytes")
        if not 0 <= sid <= 0xFD:
            raise ProtocolError("invalid sync write servo id")
        params.append(sid & 0xFF)
        params.extend(data)
    return build_packet(BROADCAST_ID, INST_SYNC_WRITE, bytes(params))


@dataclass
class StatusPacket:
    servo_id: int
    error: int
    params: bytes
    consumed: int


def parse_status_from_buffer(buffer: bytes, expected_id: Optional[int] = None) -> Optional[StatusPacket]:
    """Scan buffer for the first valid status packet. Returns None if incomplete/invalid."""
    i = 0
    n = len(buffer)
    while i + 4 <= n:
        if buffer[i] != 0xFF or buffer[i + 1] != 0xFF:
            i += 1
            continue
        sid = buffer[i + 2]
        length = buffer[i + 3]
        if length < 2:
            i += 2
            continue
        total = 4 + length
        if i + total > n:
            return None
        frame = buffer[i:i + total]
        calc = checksum(frame[2:-1])
        if calc != frame[-1]:
            i += 2
            continue
        error = frame[4]
        params = frame[5:-1]
        if expected_id is not None and sid != expected_id:
            i += total
            continue
        return StatusPacket(servo_id=sid, error=error, params=params, consumed=i + total)
    return None


def angle_to_ticks(angle_deg: float, zero_ticks: int = 2048, sign: int = 1,
                   ticks_per_turn: int = 4096) -> int:
    ticks = int(round(zero_ticks + sign * (angle_deg / 360.0) * ticks_per_turn))
    return ticks % ticks_per_turn


def ticks_to_angle(ticks: int, zero_ticks: int = 2048, sign: int = 1,
                   ticks_per_turn: int = 4096) -> float:
    delta = (ticks - zero_ticks + ticks_per_turn / 2.0) % ticks_per_turn - ticks_per_turn / 2.0
    return sign * delta / ticks_per_turn * 360.0


def encode_position(ticks: int) -> bytes:
    if not 0 <= ticks <= 4095:
        raise ProtocolError("position ticks must be 0..4095")
    return bytes([ticks & 0xFF, (ticks >> 8) & 0xFF])


def decode_position(data: bytes) -> int:
    if len(data) < 2:
        raise ProtocolError("position needs 2 bytes")
    return data[0] | (data[1] << 8)
