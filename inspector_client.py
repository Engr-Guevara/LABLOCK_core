"""HTTP client for the lab_inspector service (AI inference + both databases)."""
import requests


class ApiError(Exception):
    pass


class InspectorClient:
    def __init__(self, base_url: str, timeout: int = 60):
        self.base = base_url.rstrip("/")
        self.timeout = timeout

    @staticmethod
    def _check(r):
        if not r.ok:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            raise ApiError(f"{r.status_code}: {detail}")
        return r.json()

    @staticmethod
    def _h(token):
        return {"X-Session-Token": token}

    # --- auth / students ---
    def auth(self, slot_id: int, device_id: str):
        """Returns {"token","student","expires_in"} or None if not allowed."""
        r = requests.post(f"{self.base}/auth/fingerprint", timeout=10,
                          data={"sensor_slot_id": slot_id, "device_id": device_id})
        if r.status_code == 403:
            return None
        return self._check(r)

    def next_slot(self, student_id: int, device_id: str) -> int:
        r = requests.get(f"{self.base}/students/{student_id}/next-slot",
                         params={"device_id": device_id}, timeout=10)
        return self._check(r)["slot"]

    def register_fingerprint(self, student_id, slot, finger, device_id):
        r = requests.post(f"{self.base}/students/{student_id}/fingerprints", timeout=10,
                          data={"sensor_slot_id": slot, "finger": finger,
                                "device_id": device_id})
        return self._check(r)

    # --- inventory ---
    def list_items(self, status=None):
        r = requests.get(f"{self.base}/items", params={"status": status} if status else {},
                         timeout=10)
        return self._check(r)

    def my_loans(self, token):
        return self._check(requests.get(f"{self.base}/my-loans",
                                        headers=self._h(token), timeout=10))

    def _post_image(self, endpoint, token, asset_tag, image_path):
        with open(image_path, "rb") as f:
            r = requests.post(f"{self.base}/{endpoint}", headers=self._h(token),
                              data={"asset_tag": asset_tag}, files={"image": f},
                              timeout=self.timeout)
        return self._check(r)

    def checkout(self, token, asset_tag, image_path):
        return self._post_image("checkout", token, asset_tag, image_path)

    def return_item(self, token, asset_tag, image_path):
        return self._post_image("return", token, asset_tag, image_path)