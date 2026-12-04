import os

USE_MOCK_HARDWARE = os.getenv("USE_MOCK_HARDWARE", "1") == "1"   
DISPLAY_MODE = os.getenv("DISPLAY_MODE", "console")              
DEVICE_ID = os.getenv("DEVICE_ID", "station-1")

INSPECTOR_API = os.getenv("INSPECTOR_API", "http://localhost:8000")

DASHBOARD_HOST = "0.0.0.0"
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "9000"))
ADMIN_KEY = os.getenv("ADMIN_KEY", "change-me")

FINGERPRINT_PORT = os.getenv("FINGERPRINT_PORT", "/dev/ttyUSB0")   
ESP32_PORT = os.getenv("ESP32_PORT", "/dev/ttyUSB1")

LOCKERS = {
    1: {"asset_tag": "BKR-001", "camera_index": 0},
    2: {"asset_tag": "BKR-002", "camera_index": 1},
}

UNLOCK_PULSE_MS = 8000       
DOOR_OPEN_TIMEOUT_S = 30     
DOOR_CLOSE_TIMEOUT_S = 60     
LIGHT_SETTLE_S = 0.6        
PROMPT_TIMEOUT_S = 30


CAPTURE_DIR = os.getenv("CAPTURE_DIR", "captures")
TEST_IMAGE = os.getenv("TEST_IMAGE", "test_beaker.jpg")  