"""Serial JSON-line client for the ESP32 ORION fire controller firmware."""
import json
import time
from typing import Any, Dict, Optional


class FireLinkError(RuntimeError):
    pass


class FireCommandError(RuntimeError):
    def __init__(self, command: str, response: Dict[str, Any]):
        self.command = command
        self.response = response
        super().__init__(f"{command} rejected: {response.get('detail', response)}")


class SerialLineTransport:
    """Thin pyserial wrapper: newline-framed ASCII. Requires pyserial on the laptop."""
    def __init__(self, port: str, baudrate: int = 115200, timeout: float = 0.35):
        try:
            import serial  # type: ignore
        except Exception as exc:  # pragma: no cover - hardware path
            raise FireLinkError("pyserial is required for hardware use: pip install pyserial") from exc
        self._ser = serial.Serial(port=port, baudrate=baudrate, timeout=timeout)
        self._buf = bytearray()

    def write_line(self, text: str) -> None:
        self._ser.write((text.strip() + "\n").encode("ascii"))
        self._ser.flush()

    def read_line(self, timeout: Optional[float] = None) -> str:
        deadline = time.monotonic() + (timeout if timeout is not None else 0.35)
        while True:
            idx = self._buf.find(b"\n")
            if idx >= 0:
                line = bytes(self._buf[:idx]).decode("ascii", errors="replace").strip()
                del self._buf[:idx + 1]
                if line:
                    return line
                continue
            if time.monotonic() >= deadline:
                raise FireLinkError("timeout waiting for ESP32 response")
            chunk = self._ser.readline()
            if chunk:
                self._buf.extend(chunk)
            else:
                # no data yet; avoid busy loop
                time.sleep(0.005)

    def close(self) -> None:
        self._ser.close()


class FireLink:
    """Synchronous request/response wrapper. One JSON response per command."""
    def __init__(self, transport, timeout_s: float = 0.35):
        self.transport = transport
        self.timeout_s = timeout_s
        self.last_status: Optional[Dict[str, Any]] = None

    def command(self, cmd: str, raise_on_reject: bool = True) -> Dict[str, Any]:
        self.transport.write_line(cmd)
        raw = self.transport.read_line(timeout=self.timeout_s)
        try:
            response = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise FireLinkError(f"bad JSON from ESP32: {raw!r}") from exc
        if not isinstance(response, dict) or "ok" not in response:
            raise FireLinkError(f"malformed response: {response!r}")
        self.last_status = response
        if raise_on_reject and not response.get("ok", False):
            raise FireCommandError(cmd, response)
        return response

    def heartbeat(self) -> Dict[str, Any]:
        return self.command("HB", raise_on_reject=False)

    def ping(self) -> Dict[str, Any]:
        return self.command("PING")

    def status(self) -> Dict[str, Any]:
        return self.command("STATUS")

    def arm(self) -> Dict[str, Any]:
        return self.command("ARM")

    def disarm(self) -> Dict[str, Any]:
        return self.command("DISARM")

    def stop(self) -> Dict[str, Any]:
        return self.command("STOP")

    def fire(self) -> Dict[str, Any]:
        return self.command("FIRE")

    def set_pulse_ms(self, ms: int) -> Dict[str, Any]:
        return self.command(f"PULSE {int(ms)}")

    def servo(self, pan_deg: float, tilt_deg: float) -> Dict[str, Any]:
        from .protocol import format_servo_command
        return self.command(format_servo_command(pan_deg, tilt_deg))

    def servo_command(self, pan_deg: float, tilt_deg: float) -> Dict[str, Any]:
        return self.servo(pan_deg, tilt_deg)

    def close(self) -> None:
        close = getattr(self.transport, "close", None)
        if close:
            close()
