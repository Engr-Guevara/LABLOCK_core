
import logging
import sys
import threading

import uvicorn

import config
from controller import Controller
from display import ChoiceBroker, attach_console_printer
from events import EventBus
from hardware.camera import MockCamera, OpenCVCamera
from hardware.fingerprint import AdafruitFingerprint, MockFingerprint
from hardware.lock import Esp32SerialLock, MockLock
from services.dashboard_server import create_app
from services.inspector_client import InspectorClient


def build():
    bus = EventBus()
    broker = ChoiceBroker(bus)
    if config.USE_MOCK_HARDWARE:
        fp, lock, cam = MockFingerprint(), MockLock(), MockCamera()
    else:
        fp = AdafruitFingerprint(config.FINGERPRINT_PORT)
        lock = Esp32SerialLock(config.ESP32_PORT)
        cam = OpenCVCamera()
    api = InspectorClient(config.INSPECTOR_API)
    return Controller(fp, lock, cam, api, broker, bus), broker, bus


def console_input_loop(controller, broker):
    for line in sys.stdin:
        line = line.strip()
        if broker.pending:
            broker.submit_choice(line)
        elif line.isdigit() and hasattr(controller.fp, "inject"):
            controller.fp.inject(int(line))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s")
    controller, broker, bus = build()

    app = create_app(controller, broker, bus)
    threading.Thread(target=uvicorn.run, daemon=True, kwargs=dict(
        app=app, host=config.DASHBOARD_HOST, port=config.DASHBOARD_PORT,
        log_level="warning")).start()

    if config.DISPLAY_MODE == "console":
        attach_console_printer(bus)
        threading.Thread(target=console_input_loop, args=(controller, broker),
                         daemon=True).start()
        print(f"Station running (mock={config.USE_MOCK_HARDWARE}). "
              f"Type a fingerprint slot number to simulate a scan. "
              f"Dashboard: http://localhost:{config.DASHBOARD_PORT}")
    try:
        controller.run_forever()
    except KeyboardInterrupt:
        controller.stop()


if __name__ == "__main__":
    main()