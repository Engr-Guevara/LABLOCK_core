import logging
import threading
import time

from .base import LockController

log = logging.getLogger("lock")


class MockLock(LockController):

    def __init__(self):
        self._closed = {}
        self._lights = {}

    def unlock(self, locker, ms=8000) -> bool:
        log.info("[mock] unlock locker %s", locker)

        def simulate_person():
            time.sleep(2); self._closed[locker] = False
            time.sleep(3); self._closed[locker] = True
        threading.Thread(target=simulate_person, daemon=True).start()
        return True

    def lock(self, locker) -> bool:
        return True

    def is_door_closed(self, locker) -> bool:
        return self._closed.get(locker, True)

    def set_light(self, locker, on) -> bool:
        self._lights[locker] = on
        return True


class Esp32SerialLock(LockController):
    """Talks to the ESP32 over USB serial. Protocol (one line per command):
        UNLOCK <n> [ms]  -> OK UNLOCK <n>
        LOCK <n>         -> OK LOCK <n>
        LIGHT <n> <0|1>  -> OK LIGHT <n>
        STATUS <n>       -> DOOR <n> OPEN|CLOSED
    To use WiFi/HTTP instead, subclass LockController and keep the same 4 methods."""

    def __init__(self, port: str, baud: int = 115200):
        import serial
        self.ser = serial.Serial(port, baud, timeout=2)
        self._mutex = threading.Lock()
        time.sleep(2)   # ESP32 resets when the port opens

    def _cmd(self, line: str) -> str:
        with self._mutex:
            self.ser.reset_input_buffer()
            self.ser.write((line + "\n").encode())
            resp = self.ser.readline().decode(errors="ignore").strip()
        log.debug("%s -> %s", line, resp)
        return resp

    def unlock(self, locker, ms=8000) -> bool:
        return self._cmd(f"UNLOCK {locker} {ms}").startswith("OK")

    def lock(self, locker) -> bool:
        return self._cmd(f"LOCK {locker}").startswith("OK")

    def set_light(self, locker, on) -> bool:
        return self._cmd(f"LIGHT {locker} {1 if on else 0}").startswith("OK")

    def is_door_closed(self, locker) -> bool:
        return self._cmd(f"STATUS {locker}").endswith("CLOSED")