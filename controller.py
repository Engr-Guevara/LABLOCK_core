import logging
import threading
import time

import config
from services.inspector_client import ApiError

log = logging.getLogger("controller")


class Controller:
    def __init__(self, fingerprint, lock, camera, api, broker, bus):
        self.fp, self.lock, self.camera = fingerprint, lock, camera
        self.api, self.broker, self.bus = api, broker, bus
        self.state = "IDLE"
        self.sensor_lock = threading.Lock()        # shared by login polling + enrollment
        self._stop = threading.Event()
        self.tag_to_locker = {v["asset_tag"]: k for k, v in config.LOCKERS.items()}

    def status(self, state, message, **data):
        self.state = state
        self.bus.publish("status", state=state, message=message, **data)

    def _wait_door(self, locker, closed: bool, timeout: float) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            if self.lock.is_door_closed(locker) == closed:
                return True
            time.sleep(0.2)
        return False

    def _capture(self, locker) -> str:
        self.lock.set_light(locker, True)
        time.sleep(config.LIGHT_SETTLE_S)
        try:
            return self.camera.capture(locker)
        finally:
            self.lock.set_light(locker, False)

    def _report(self, locker, tag, kind, report):
        ok = report["result"] == "PASS"
        defects = [d["type"] for d in report.get("defects", [])]
        msg = f"{tag} {kind}: {report['result']}" + (f" ({', '.join(defects)})" if defects else "")
        self.bus.publish("inspection", locker=locker, asset_tag=tag, kind=kind,
                         result=report["result"], defects=report.get("defects", []),
                         notes=report.get("notes"), message=msg)
        if not ok:
            self.bus.publish("alert", message=f"{tag} FAILED return inspection: "
                                              f"{report.get('notes')}")

    def run_forever(self):
        while not self._stop.is_set():
            try:
                self.run_once()
            except Exception as e:                 
                log.exception("controller error")
                self.bus.publish("error", message=str(e))
                time.sleep(2)
                self.status("IDLE", "Place your finger on the scanner")

    def stop(self):
        self._stop.set()

    def run_once(self):
        if self.state != "IDLE":
            self.status("IDLE", "Place your finger on the scanner")
        with self.sensor_lock:
            slot = self.fp.wait_for_match(timeout=0.5)
        if slot is None:
            return

        self.status("AUTH", "Checking fingerprint...")
        session = self.api.auth(slot, config.DEVICE_ID)
        if not session:
            self.status("DENIED", "Fingerprint not registered")
            time.sleep(3)
            return

        token = session["token"]
        self.status("MENU", f"Welcome, {session['student']}")
        action = self.broker.ask_choice("What would you like to do?",
                                        ["borrow", "return", "cancel"],
                                        config.PROMPT_TIMEOUT_S)
        if action == "borrow":
            self._borrow(token)
        elif action == "return":
            self._return(token)
        else:
            self.status("IDLE", "Cancelled")

    def _borrow(self, token):
        available = [i for i in self.api.list_items("available")
                     if i["asset_tag"] in self.tag_to_locker]
        if not available:
            self.status("INFO", "No equipment is available right now")
            time.sleep(3)
            return
        tag = self.broker.ask_choice(
            "Which item?", [i["asset_tag"] for i in available], config.PROMPT_TIMEOUT_S)
        if not tag:
            return
        locker = self.tag_to_locker[tag]

        if not self.lock.is_door_closed(locker):
            self.status("ERROR", f"Locker {locker} door is open. Please close it.")
            time.sleep(3)
            return

        self.status("INSPECTING", "Recording item condition...")
        image = self._capture(locker)
        try:
            report = self.api.checkout(token, tag, image)
        except ApiError as e:
            self.status("ERROR", str(e))
            time.sleep(3)
            return
        self._report(locker, tag, "checkout", report)

        if self._open_and_wait(locker, "Take your item and close the door"):
            self.status("DONE", f"{tag} borrowed. Handle with care!")
            time.sleep(3)

    def _return(self, token):
        loans = [l for l in self.api.my_loans(token) if l["asset_tag"] in self.tag_to_locker]
        if not loans:
            self.status("INFO", "You have nothing to return")
            time.sleep(3)
            return
        tags = [l["asset_tag"] for l in loans]
        tag = tags[0] if len(tags) == 1 else self.broker.ask_choice(
            "Which item are you returning?", tags, config.PROMPT_TIMEOUT_S)
        if not tag:
            return
        locker = self.tag_to_locker[tag]

        if not self._open_and_wait(locker, f"Place {tag} inside and close the door"):
            return

        self.status("INSPECTING", "Inspecting returned item...")
        image = self._capture(locker)
        try:
            report = self.api.return_item(token, tag, image)
        except ApiError as e:
            self.status("ERROR", str(e))
            time.sleep(3)
            return
        self._report(locker, tag, "return", report)
        if report["result"] == "PASS":
            self.status("DONE", "Return accepted. Thank you!")
        else:
            self.status("FAILED", f"Return flagged: {report.get('notes')}. Staff notified.")
        time.sleep(5)

    def _open_and_wait(self, locker, instruction) -> bool:
        if not self.lock.unlock(locker, config.UNLOCK_PULSE_MS):
            self.status("ERROR", "Lock did not respond")
            self.bus.publish("alert", message=f"Locker {locker} lock not responding")
            return False
        self.status("UNLOCKED", instruction, locker=locker)
        if not self._wait_door(locker, closed=False, timeout=config.DOOR_OPEN_TIMEOUT_S):
            self.lock.lock(locker)
            self.status("TIMEOUT", "Door was not opened. Locked again.")
            time.sleep(3)
            return False
        if not self._wait_door(locker, closed=True, timeout=config.DOOR_CLOSE_TIMEOUT_S):
            self.bus.publish("alert", message=f"Locker {locker} door left open!")
            self.status("ALERT", "Please close the locker door")
            if not self._wait_door(locker, closed=True, timeout=config.DOOR_CLOSE_TIMEOUT_S):
                return False
        self.lock.lock(locker)
        return True

    def admin_unlock(self, locker: int) -> bool:
        self.bus.publish("alert", message=f"Admin unlocked locker {locker}")
        return self.lock.unlock(locker, config.UNLOCK_PULSE_MS)

    def enroll_student(self, student_id: int, finger: str = "right_index") -> bool:
        with self.sensor_lock:                      # pause login polling
            slot = self.api.next_slot(student_id, config.DEVICE_ID)
            ok = self.fp.enroll(slot, lambda m: self.status("ENROLLING", m))
            if ok:
                self.api.register_fingerprint(student_id, slot, finger, config.DEVICE_ID)
            self.status("IDLE", "Enrollment " + ("complete" if ok else "failed"))
        return ok