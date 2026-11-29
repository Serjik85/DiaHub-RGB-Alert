import json
import time
from pathlib import Path

from diahub_rgb.core.config import atomic_json
from diahub_rgb.devices.base import HSV, RGBDevice


class RecoveryStore:
    def __init__(self, path: Path):
        self.path = path

    def save(self, device: RGBDevice, colors: list[HSV]) -> None:
        if self.path.exists():
            raise RuntimeError("Unfinished RGB session: restore or discard it before changing colors")
        atomic_json(
            self.path, {"version": 1, "created": time.time(), "device": device.identity, "colors": colors}
        )

    def load(self, device: RGBDevice) -> list[HSV]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if data.get("version") != 1 or data.get("device") != device.identity:
            raise ValueError("Snapshot does not match this device and USB path")
        colors = data.get("colors")
        if (
            not isinstance(colors, list)
            or len(colors) != device.led_count
            or any(
                not isinstance(c, list)
                or len(c) != 3
                or any(type(v) is not int or not 0 <= v <= 255 for v in c)
                for c in colors
            )
        ):
            raise ValueError("Invalid RGB recovery snapshot")
        return [tuple(c) for c in colors]

    def restore(self, device: RGBDevice) -> None:
        device.restore(self.load(device))
        self.discard()

    def discard(self) -> None:
        self.path.unlink(missing_ok=True)
