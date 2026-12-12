from dataclasses import dataclass
from enum import Enum


class DeviceMode(Enum):
    UNKNOWN = "Unknown"
    ADB = "ADB"
    FASTBOOT = "Fastboot"
    USB = "USB"


@dataclass(frozen=True)
class Device:
    identifier: str
    mode: DeviceMode
    state: str
    product: str = ""
    model: str = ""
    device_name: str = ""


@dataclass(frozen=True)
class CommandResult:
    command: tuple[str, ...]
    return_code: int
    stdout: str
    stderr: str
    duration_ms: int

    @property
    def succeeded(self) -> bool:
        return self.return_code == 0
