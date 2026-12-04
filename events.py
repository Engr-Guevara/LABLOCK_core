
import logging
import time

log = logging.getLogger("events")


class EventBus:
    def __init__(self):
        self._subs = []

    def subscribe(self, fn):
        self._subs.append(fn)

    def publish(self, type_: str, **data) -> dict:
        ev = {"type": type_, "ts": time.time(), **data}
        for fn in list(self._subs):
            try:
                fn(ev)
            except Exception:
                log.exception("event subscriber failed")
        return ev