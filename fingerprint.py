import logging
import queue
import time
from typing import Callable, Optional

from .base import FingerprintReader

log = logging.getLogger("fingerprint")


class MockFingerprint(FingerprintReader):

    def __init__(self):
        self._q: "queue.Queue[int]" = queue.Queue()

    def inject(self, slot: int):
        self._q.put(slot)

    def wait_for_match(self, timeout=0.5) -> Optional[int]:
        try:
            return self._q.get(timeout=timeout)
        except queue.Empty:
            return None

    def enroll(self, slot, notify) -> bool:
        notify(f"[mock] enrolled fingerprint into slot {slot}")
        return True


class AdafruitFingerprint(FingerprintReader):

    def __init__(self, port: str, baud: int = 57600):
        import adafruit_fingerprint
        import serial
        self._af = adafruit_fingerprint
        self.finger = adafruit_fingerprint.Adafruit_Fingerprint(
            serial.Serial(port, baudrate=baud, timeout=1))

    def wait_for_match(self, timeout=0.5) -> Optional[int]:
        end = time.time() + timeout
        while time.time() < end:
            if self.finger.get_image() == self._af.OK:
                if self.finger.image_2_tz(1) != self._af.OK:
                    return -1
                if self.finger.finger_search() == self._af.OK:
                    return self.finger.finger_id
                return -1
            time.sleep(0.05)
        return None

    def _wait_image(self, limit=15) -> bool:
        end = time.time() + limit
        while time.time() < end:
            if self.finger.get_image() == self._af.OK:
                return True
            time.sleep(0.1)
        return False

    def enroll(self, slot: int, notify: Callable[[str], None]) -> bool:
        for step in (1, 2):
            notify("Place your finger on the sensor" if step == 1
                   else "Place the SAME finger again")
            if not self._wait_image() or self.finger.image_2_tz(step) != self._af.OK:
                return False
            if step == 1:
                notify("Remove your finger")
                time.sleep(1)
                while self.finger.get_image() != self._af.NOFINGER:
                    time.sleep(0.1)
        return (self.finger.create_model() == self._af.OK
                and self.finger.store_model(slot) == self._af.OK)