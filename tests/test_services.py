import json
import time
from copy import deepcopy
from unittest.mock import Mock

import pytest

from diahub_rgb.core.config import Config
from diahub_rgb.core.models import Event, default_rules
from diahub_rgb.core.monitor import Monitor
from diahub_rgb.devices.base import RGBDevice
from diahub_rgb.providers.nightscout import NightscoutError
from diahub_rgb.services.credentials import Credentials
from diahub_rgb.services.recovery import RecoveryStore
from diahub_rgb.services.rgb import RGBJob, RGBService


class FakeDevice(RGBDevice):
    led_count = 88
    protocol_version = 1
    via_version = 12

    def __init__(self, info=None):
        self.identity = {"device": "mock-only", "path": "fake-usb"}
        self.colors = [(80, 120, i) for i in range(88)]
        self.closed = False
        self.fail_writes = False
        self.write_count = 0

    def read_led(self, index):
        return self.colors[index]

    def set_led(self, index, hsv):
        if self.fail_writes:
            raise OSError("USB disconnected")
        self.colors[index] = tuple(hsv)
        self.write_count += 1

    def close(self):
        self.closed = True


def wait_until(predicate, qapp, timeout=3):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        qapp.processEvents()
        if predicate():
            return
        time.sleep(0.01)
    raise AssertionError("Worker condition was not reached")


def test_recovery_identity_and_validation(tmp_path):
    device = FakeDevice()
    store = RecoveryStore(tmp_path / "recovery.json")
    original = device.snapshot()
    store.save(device, original)
    with pytest.raises(RuntimeError):
        store.save(device, original)
    other = FakeDevice()
    other.identity = {"device": "different"}
    with pytest.raises(ValueError):
        store.load(other)
    device.paint((0, 255, 255))
    store.restore(device)
    assert device.colors == original
    assert not store.path.exists()


def test_failed_restore_retains_snapshot(tmp_path):
    device = FakeDevice()
    store = RecoveryStore(tmp_path / "recovery.json")
    store.save(device, device.snapshot())
    device.fail_writes = True
    with pytest.raises(OSError):
        store.restore(device)
    assert store.path.exists()


def test_rgb_lifecycle_and_preemption(tmp_path, qapp):
    device = FakeDevice()
    original = device.snapshot()
    service = RGBService(tmp_path, factory=lambda info: device, discovery=lambda: [])
    results = []
    service.signals.event.connect(lambda *args: results.append(args))
    try:
        service.send("connect", {"path": b"fake"})
        wait_until(lambda: service.device is not None, qapp)
        rules = default_rules()
        service.send("play", RGBJob(Event.HIGH, rules[Event.HIGH], "high"))
        wait_until(lambda: any(r[0] == "high" and r[2] == "Started" for r in results), qapp)
        snapshot = json.loads(service.recovery.path.read_text())
        service.send("play", RGBJob(Event.URGENT, rules[Event.URGENT], "urgent"))
        wait_until(lambda: any(r[0] == "urgent" and r[2] == "Started" for r in results), qapp)
        assert json.loads(service.recovery.path.read_text()) == snapshot
        service.send("play", RGBJob(Event.LOW, rules[Event.LOW], "test", test=True))
        wait_until(lambda: any(r[0] == "test" and "Skipped" in r[2] for r in results), qapp)
        service.send("stop")
        wait_until(lambda: not service.recovery.path.exists(), qapp)
        assert device.colors == original
    finally:
        service.shutdown()
        service.thread.join(3)
    assert device.closed and not service.thread.is_alive()


def test_rgb_disconnect_and_explicit_recovery(tmp_path, qapp):
    device = FakeDevice()
    original = device.snapshot()
    service = RGBService(tmp_path, factory=lambda info: device, discovery=lambda: [])
    try:
        service.send("connect", {"path": b"fake"})
        wait_until(lambda: service.device is not None, qapp)
        rule = deepcopy(default_rules()[Event.LOW])
        service.send("play", RGBJob(Event.LOW, rule, "low"))
        wait_until(lambda: service.active is not None, qapp)
        device.fail_writes = True
        service.send("stop")
        wait_until(lambda: service.device is None, qapp)
        assert service.recovery.path.exists()
        device.fail_writes = False
        service.send("connect", {"path": b"fake"})
        wait_until(lambda: service.device is not None, qapp)
        assert service.recovery.path.exists()  # reconnect never automatically writes old colors
        writes = device.write_count
        service.send("play", RGBJob(Event.URGENT, rule, "blocked"))
        wait_until(lambda: service.device is None, qapp)
        assert device.write_count == writes
        service.send("connect", {"path": b"fake"})
        wait_until(lambda: service.device is not None, qapp)
        service.send("recover")
        wait_until(lambda: not service.recovery.path.exists(), qapp)
        assert device.colors == original
    finally:
        service.shutdown()
        service.thread.join(3)


def test_snapshot_write_failure_prevents_rgb(tmp_path, qapp):
    device = FakeDevice()
    service = RGBService(tmp_path, factory=lambda info: device, discovery=lambda: [])
    service.recovery.save = Mock(side_effect=OSError("disk full"))
    results = []
    service.signals.event.connect(lambda *args: results.append(args))
    try:
        service.send("connect", {"path": b"fake"})
        wait_until(lambda: service.device is not None, qapp)
        service.send("play", RGBJob(Event.LOW, default_rules()[Event.LOW], "failed"))
        wait_until(lambda: bool(results), qapp)
        assert device.write_count == 0
    finally:
        service.shutdown()
        service.thread.join(3)


def test_config_and_credentials_do_not_persist_token(tmp_path):
    config = Config()
    path = tmp_path / "config.local.json"
    config.save(path)
    assert Config.load(path) == config
    backend = Mock()
    credentials = Credentials(backend)
    credentials.save("https://example.invalid", "fake-secret")
    args = backend.set_password.call_args.args
    assert args[2] == "fake-secret" and "https" not in args[1]
    assert "fake-secret" not in path.read_text()
    backend.get_password.return_value = "fake-secret"
    assert credentials.get("https://example.invalid/") == "fake-secret"
    credentials.remove("https://example.invalid")
    backend.delete_password.assert_called_once()


def test_monitor_backoff_and_interruptible_stop(qapp):
    client = Mock()
    client.fetch.side_effect = NightscoutError("Unavailable")
    monitor = Monitor("unused", "unused", 30, client_factory=lambda *args: client)
    statuses = []
    monitor.signals.status.connect(statuses.append)
    monitor.start()
    wait_until(lambda: bool(statuses), qapp)
    assert "retry in 60s" in statuses[0]
    start = time.monotonic()
    monitor.stop()
    monitor.thread.join(1)
    assert not monitor.thread.is_alive() and time.monotonic() - start < 1
    client.close.assert_called_once()
