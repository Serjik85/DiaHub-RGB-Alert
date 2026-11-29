import threading

from PySide6.QtCore import QObject, Signal

from diahub_rgb.providers.nightscout import NightscoutClient, NightscoutError


class MonitorSignals(QObject):
    sample = Signal(object)
    status = Signal(str)
    finished = Signal()


class Monitor:
    def __init__(
        self, url: str, token: str, interval: int, once: bool = False, client_factory=NightscoutClient
    ):
        self.signals = MonitorSignals()
        self.client = client_factory(url, token)
        self.interval, self.once = interval, once
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self._run, name="Nightscout monitor", daemon=False)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    def _run(self) -> None:
        failures = 0
        try:
            while not self.stop_event.is_set():
                delay = self.interval
                try:
                    entries = self.client.fetch()
                    if self.stop_event.is_set():
                        break
                    self.signals.sample.emit(entries[0] if entries else None)
                    self.signals.status.emit("Connected • no entries" if not entries else "Connected • HTTPS")
                    failures = 0
                except NightscoutError as exc:
                    failures += 1
                    delay = min(900, self.interval * 2 ** min(failures, 5))
                    self.signals.status.emit(f"{exc} • retry in {delay}s")
                except Exception:
                    failures += 1
                    delay = min(900, self.interval * 2 ** min(failures, 5))
                    self.signals.status.emit(f"Nightscout request failed • retry in {delay}s")
                if self.once or self.stop_event.wait(delay):
                    break
        finally:
            try:
                self.client.close()
            finally:
                self.signals.finished.emit()
