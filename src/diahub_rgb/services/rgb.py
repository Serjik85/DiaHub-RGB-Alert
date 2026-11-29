"""One owner thread for all HID operations, including connection and recovery."""

import logging
import math
import threading
import time
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue

from PySide6.QtCore import QObject, Signal

from diahub_rgb.core.models import PRIORITY, AlertRule, Event
from diahub_rgb.devices.keychron import KeychronDevice, discover
from diahub_rgb.services.recovery import RecoveryStore

log = logging.getLogger(__name__)


class RGBSignals(QObject):
    status = Signal(str)
    devices = Signal(object)
    connected = Signal(object)
    recovery = Signal()
    event = Signal(str, str, str)  # request id, event label, result
    preview = Signal(object)


@dataclass
class RGBJob:
    event: Event
    rule: AlertRule
    request_id: str
    test: bool = False


class RGBService:
    def __init__(self, directory: Path, factory=KeychronDevice, discovery=discover):
        self.signals = RGBSignals()
        self.recovery = RecoveryStore(directory / "recovery.json")
        self.backup = RecoveryStore(directory / "rgb_backup.json")
        self.factory, self.discovery = factory, discovery
        self.queue: Queue = Queue()
        self.device = None
        self.selected = None
        self.original = None
        self.active: RGBJob | None = None
        self.deadline = 0.0
        self.next_frame = 0.0
        self.next_connect = 0.0
        self.connect_delay = 2.0
        self.halt = threading.Event()
        self.cancel = threading.Event()
        self.thread = threading.Thread(target=self._run, name="RGB HID worker", daemon=False)
        self.thread.start()

    def send(self, action: str, data=None) -> None:
        if action in ("restore", "stop", "connect"):
            self.cancel.set()
        self.queue.put((action, deepcopy(data)))

    def shutdown(self) -> None:
        self.halt.set()
        self.cancel.set()
        self.queue.put(("wake", None))

    def _restore(self) -> None:
        if self.original is not None:
            if self.device is None:
                raise RuntimeError("Device disconnected; recovery snapshot retained")
            self.device.restore(self.original)
            self.recovery.discard()
            self.original = None
            self.signals.status.emit("Original RGB restored and verified")
        self.signals.preview.emit(None)

    def _finish(self, result: str) -> None:
        job, self.active = self.active, None
        if job:
            self.signals.event.emit(job.request_id, job.event.value, result)

    def _connect(self, info: dict) -> None:
        self.cancel.clear()
        if self.device:
            self._restore()
            self._finish("Interrupted: device selection changed")
            self.device.close()
            self.device = None
        self.selected = info
        self.device = self.factory(info)
        self.connect_delay = 2
        self.signals.connected.emit(
            {
                "led_count": self.device.led_count,
                "protocol": self.device.protocol_version,
                "via": self.device.via_version,
            }
        )
        self.signals.status.emit("Connected • Keychron K1 V6 ISO RGB • USB")
        if self.recovery.path.exists():
            # No automatic stale-snapshot replay after reconnect/startup.
            self.signals.status.emit("Recovery pending • RGB alerts blocked until resolved")
            self.signals.recovery.emit()

    def _play(self, job: RGBJob) -> None:
        if self.cancel.is_set():
            self.signals.event.emit(job.request_id, job.event.value, "Cancelled")
            return
        if self.device is None:
            self.signals.event.emit(job.request_id, job.event.value, "Failed: keyboard is disconnected")
            return
        if self.active:
            # Real monitoring always overrides a simulation; simulations never interrupt a live alert.
            if (job.test and not self.active.test) or (
                job.test == self.active.test and PRIORITY[job.event] >= PRIORITY[self.active.event]
            ):
                self.signals.event.emit(
                    job.request_id, job.event.value, "Skipped: higher priority alert active"
                )
                return
            self._finish("Interrupted by higher priority alert")
        if self.original is None:
            if self.recovery.path.exists():
                raise RuntimeError("Resolve the unfinished RGB session first")
            colors = self.device.snapshot()
            self.recovery.save(self.device, colors)  # Must succeed BEFORE the first write.
            self.original = colors
        self.active = job
        self.device.paint(job.rule.hsv)
        self.deadline = time.monotonic() + job.rule.duration
        self.next_frame = time.monotonic() + 0.6
        self.signals.preview.emit(job.rule.hsv)
        self.signals.event.emit(job.request_id, job.event.value, "TEST • Started" if job.test else "Started")

    def _tick(self) -> None:
        now = time.monotonic()
        if self.device is None and self.selected and now >= self.next_connect:
            self.next_connect = now + self.connect_delay
            self.connect_delay = min(60, self.connect_delay * 2)
            matches = [d for d in self.discovery() if d["path"] == self.selected["path"]]
            if matches:
                self._connect(matches[0])
        if self.active and now >= self.deadline:
            self._restore()
            self._finish("Restored and verified")
        elif self.active and self.active.rule.effect == "Pulse" and now >= self.next_frame:
            # Moderate 4-second cycle, bounded update rate. No mode/EEPROM commands.
            h, s, v = self.active.rule.hsv
            level = 0.55 + 0.45 * math.cos(now * math.tau / 4)
            color = (h, s, round(v * level))
            self.device.paint(color)
            self.signals.preview.emit(color)
            self.next_frame = time.monotonic() + 0.6

    def _error(self, message: str) -> None:
        log.warning("RGB operation failed; recovery retained if present")
        self.signals.status.emit(message)
        self._finish("Failed • " + message)
        # One best effort restore on this handle. On failure keep the recovery file for explicit recovery.
        try:
            self._restore()
        except Exception:
            self.signals.status.emit("Restoration failed • snapshot retained; reconnect and restore")
        if self.device:
            try:
                self.device.close()
            except Exception:
                pass
        self.device = None
        self.original = None
        self.next_connect = time.monotonic() + self.connect_delay
        self.signals.connected.emit(None)

    def _handle(self, action: str, data) -> None:
        if action == "scan":
            self.signals.devices.emit(self.discovery())
        elif action == "connect":
            self._connect(data)
        elif action == "play":
            self._play(data)
        elif action in ("restore", "stop"):
            self._restore()
            self._finish("Stopped and restored")
            self.cancel.clear()
        elif action == "recover":
            if self.original is not None or self.active:
                self.signals.status.emit("Finish the active alert before manual recovery")
                return
            if self.device is None:
                raise RuntimeError("Connect the matching keyboard first")
            self.recovery.restore(self.device)
            self.signals.status.emit("Recovery restored and verified")
        elif action == "discard":
            if self.original is not None or self.active:
                self.signals.status.emit(
                    "Active session recovery cannot be discarded; stop and restore first"
                )
                return
            self.recovery.discard()
            self.signals.status.emit("Old recovery discarded • next alert will take a new snapshot")
        elif action == "backup":
            if self.device is None or self.active:
                raise RuntimeError("Connect a keyboard and finish the active alert first")
            if self.recovery.path.exists():
                raise RuntimeError("Resolve pending recovery first")
            colors = self.device.snapshot()
            self.backup.discard()
            self.backup.save(self.device, colors)
            self.signals.status.emit("Current RGB backed up • explicit restore only")
        elif action == "restore_backup":
            if self.device is None or self.active or self.recovery.path.exists():
                raise RuntimeError("Connect the keyboard and resolve any active session first")
            colors = self.backup.load(self.device)
            self.original = self.device.snapshot()
            self.recovery.save(self.device, self.original)
            self.device.restore(colors)
            self.recovery.discard()
            self.original = None
            self.signals.status.emit("Manual backup restored and verified")

    def _run(self) -> None:
        try:
            while not self.halt.is_set():
                try:
                    try:
                        action, data = self.queue.get(timeout=0.1)
                    except Empty:
                        action, data = "tick", None
                    if self.halt.is_set():
                        break
                    self._handle(action, data)
                    self._tick()
                except Exception as exc:
                    # Only controlled application messages; raw device exceptions aren't persisted.
                    safe = (
                        str(exc)
                        if isinstance(exc, (ValueError, RuntimeError, TimeoutError))
                        else "USB HID operation failed"
                    )
                    if action == "play" and self.active is None:
                        self.signals.event.emit(data.request_id, data.event.value, "Failed • " + safe)
                    self._error(safe)
        finally:
            try:
                self._restore()
                self._finish("Stopped and restored")
            except Exception:
                self.signals.status.emit("Exit: restoration failed • snapshot retained")
            finally:
                if self.device:
                    try:
                        self.device.close()
                    except Exception:
                        pass
