
from abc import ABC, abstractmethod
from typing import Callable, Optional


class FingerprintReader(ABC):
    @abstractmethod
    def wait_for_match(self, timeout: float = 0.5) -> Optional[int]:
       

    @abstractmethod
    def enroll(self, slot: int, notify: Callable[[str], None]) -> bool:
        


class LockController(ABC):
    @abstractmethod
    def unlock(self, locker: int, ms: int) -> bool: ...

    @abstractmethod
    def lock(self, locker: int) -> bool: ...

    @abstractmethod
    def is_door_closed(self, locker: int) -> bool: ...

    @abstractmethod
    def set_light(self, locker: int, on: bool) -> bool:
        


class Camera(ABC):
    @abstractmethod
    def capture(self, locker: int) -> str: