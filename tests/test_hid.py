from types import SimpleNamespace

import pytest

from diahub_rgb.devices.keychron import KeychronDevice, discover

INFO = {
    "vendor_id": 0x3434,
    "product_id": 0x0D11,
    "usage_page": 0xFF60,
    "usage": 0x61,
    "interface_number": 1,
    "path": b"mock-usb",
    "serial_number": "fake",
    "bus_type": 1,
}


class FakeHID:
    def __init__(self):
        self.colors = [(i, 255, 120) for i in range(88)]
        self.sent = []
        self.incoming = []
        self.closed = False
        self.drop = False
        self.error = False

    def open_path(self, path):
        assert path == INFO["path"]

    def write(self, packet):
        self.sent.append(packet)
        args = packet[1:]
        response = args.copy()
        if args[0] == 1:
            response[:3] = [1, 0, 12]
        else:
            response[2] = int(self.error)
            if args[1] == 1:
                response[3] = 1
            elif args[1] == 5:
                response[3] = 88
            elif args[1] == 9:
                response[3:6] = self.colors[args[2]]
            elif args[1] == 10:
                self.colors[args[2]] = tuple(args[4:7])
        if not self.drop:
            self.incoming.append(response)
        return 33

    def read(self, length, timeout):
        return self.incoming.pop(0) if self.incoming else []

    def close(self):
        self.closed = True


def make_device():
    fake = FakeHID()
    module = SimpleNamespace(enumerate=lambda vid, pid: [INFO], device=lambda: fake)
    return KeychronDevice(INFO, module, timeout=0.01), fake


def test_discovery_filters():
    records = [
        INFO,
        {**INFO, "usage_page": 1},
        {**INFO, "interface_number": 0},
        {**INFO, "bus_type": 2},
        {**INFO, "product_id": 1},
    ]
    assert discover(SimpleNamespace(enumerate=lambda *args: records)) == [INFO]


def test_report_structure_and_async_packets():
    device, fake = make_device()
    fake.incoming.extend([[163, 2, 255] + [0] * 29, [168, 9, 0]])
    assert device.read_led(0) == (0, 255, 120)
    assert fake.sent[-1] == [0, 168, 9, 0, 1] + [0] * 28
    assert all(len(p) == 33 and p[0] == 0 for p in fake.sent)
    assert device.via_version == 12


def test_hsv_snapshot_and_verified_restore():
    device, fake = make_device()
    original = device.snapshot()
    device.paint((85, 255, 255))
    assert fake.colors == [(85, 255, 255)] * 88
    device.restore(original)
    assert fake.colors == original
    assert all(p[2] != 2 for p in fake.sent if p[1] == 168)


def test_timeout_and_error():
    device, fake = make_device()
    fake.drop = True
    with pytest.raises(TimeoutError):
        device.read_led(0)
    fake.drop = False
    fake.error = True
    with pytest.raises(RuntimeError, match="rejected"):
        device.read_led(0)


@pytest.mark.parametrize(
    "args",
    [
        (168, 2),
        (168, 8, 0),
        (168, 10, 88, 1, 0, 0, 0),
        (168, 10, 0, 2, 0, 0, 0),
        (168, 10, 0, 1, 0, 0, 256),
        (11,),
    ],
)
def test_unsafe_commands_never_written(args):
    device, fake = make_device()
    count = len(fake.sent)
    with pytest.raises(ValueError):
        device.request(*args)
    assert len(fake.sent) == count
