import os
import shutil
import time

import config
from .base import Camera


def _out_path(locker):
    os.makedirs(config.CAPTURE_DIR, exist_ok=True)
    return os.path.join(config.CAPTURE_DIR, f"locker{locker}_{int(time.time())}.jpg")


class MockCamera(Camera):
    

    def capture(self, locker) -> str:
        path = _out_path(locker)
        if os.path.exists(config.TEST_IMAGE):
            shutil.copy(config.TEST_IMAGE, path)
        else:
            with open(path, "wb") as f:      
                f.write(b"")
        return path


class OpenCVCamera(Camera):
    

    def capture(self, locker) -> str:
        import cv2
        cap = cv2.VideoCapture(config.LOCKERS[locker]["camera_index"])
        try:
            for _ in range(5):               
                cap.read()
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError(f"Camera for locker {locker} gave no frame")
            path = _out_path(locker)
            cv2.imwrite(path, frame)
            return path
        finally:
            cap.release()