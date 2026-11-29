import hashlib
import threading
import time

from diahub_rgb.devices.base import HSV, RGBDevice

VID, PID, USAGE_PAGE, USAGE, INTERFACE = 0x3434, 0x0D11, 0xFF60, 0x61, 1
MATRIX = [
    [0, 255, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
    [16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32],
    [33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49],
    [50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 255, 62, 255, 255, 255],
    [63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 255, 75, 255, 76, 255],
    [77, 78, 79, 255, 255, 255, 80, 255, 255, 255, 81, 82, 83, 84, 85, 86, 87],
]


def discover(hid_module=None) -> list[dict]:
    if hid_module is None:
        import hid as hid_module
    return [
        d
        for d in hid_module.enumerate(VID, PID)
        if d.get("vendor_id") == VID
        and d.get("product_id") == PID
        and d.get("usage_page") == USAGE_PAGE
        and d.get("usage") == USAGE
        and d.get("interface_number") == INTERFACE
        and d.get("bus_type", 1) in (0, 1)
    ]  # hidapi: USB=1, Bluetooth=2


def device_identity(info: dict) -> dict:
    path = info["path"]
    if isinstance(path, str):
        path = path.encode()
    return {
        "vid": VID,
        "pid": PID,
        "usage_page": USAGE_PAGE,
        "usage": USAGE,
        "interface": INTERFACE,
        "serial": info.get("serial_number") or "",
        "path_sha256": hashlib.sha256(path).hexdigest(),
        "led_count": 88,
    }


class KeychronDevice(RGBDevice):
    led_count = 88

    def __init__(self, info: dict, hid_module=None, timeout: float = 3):
        if hid_module is None:
            import hid as hid_module
        if info not in discover(hid_module):
            raise ValueError("Unsupported USB HID interface")
        self.identity = device_identity(info)
        self._lock = threading.RLock()
        self.timeout = timeout
        self._handle = hid_module.device()
        try:
            self._handle.open_path(info["path"])
            via = self._exchange((1,), rgb=False)
            self.via_version = (via[1] << 8) | via[2]
            self.protocol_version = self.request(0xA8, 1)[3]
            count = self.request(0xA8, 5)[3]
            self.per_key_type = self.request(0xA8, 7)[3]
            if self.via_version != 12 or self.protocol_version != 1 or count != 88:
                raise RuntimeError("Unsupported VIA/RGB protocol or LED count; no RGB writes allowed")
        except Exception:
            self._handle.close()
            raise

    def _exchange(self, args: tuple, rgb: bool = True) -> list[int]:
        if len(args) > 32 or any(type(v) is not int or not 0 <= v <= 255 for v in args):
            raise ValueError("Invalid HID payload")
        with self._lock:
            if self._handle.write([0, *args, *([0] * (32 - len(args)))]) != 33:
                raise OSError("Incomplete HID write")
            deadline = time.monotonic() + self.timeout
            while time.monotonic() < deadline:
                response = list(
                    self._handle.read(32, min(500, max(1, int((deadline - time.monotonic()) * 1000))))
                )
                prefix = 2 if rgb else 1
                if len(response) == 32 and response[:prefix] == list(args[:prefix]):
                    if rgb and response[2] != 0:
                        raise RuntimeError("Keyboard rejected RGB command")
                    return response
            raise TimeoutError("HID response timed out")

    def request(self, *args: int) -> list[int]:
        # Deliberate allowlist: no EEPROM, firmware, keymap, mode or reset commands.
        if len(args) < 2 or args[0] != 0xA8 or args[1] not in (1, 5, 6, 7, 9, 10):
            raise ValueError("HID command is not allowed")
        command = args[1]
        if command in (1, 5, 7) and len(args) != 2:
            raise ValueError("Invalid query")
        if command in (9, 10):
            if len(args) != (4 if command == 9 else 7) or not 0 <= args[2] < 88 or args[3] != 1:
                raise ValueError("Only single-LED access is allowed")
        if command == 6 and (len(args) != 7 or not 0 <= args[2] < 6 or args[3:] != (255, 255, 255, 0)):
            raise ValueError("Invalid matrix query")
        return self._exchange(args)

    def read_led(self, index: int) -> HSV:
        return tuple(self.request(0xA8, 9, index, 1)[3:6])

    def set_led(self, index: int, hsv: HSV) -> None:
        self.request(0xA8, 10, index, 1, *hsv)

    def close(self) -> None:
        with self._lock:
            self._handle.close()
