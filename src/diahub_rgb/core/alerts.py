from diahub_rgb.core.models import AlertRule, Event, Reading


class AlertEngine:
    """Pure event selection. Only accepted alerts consume a cooldown."""

    def __init__(self, rules: dict[Event, AlertRule]):
        self.rules = rules
        self.last: dict[Event, tuple[float, int | None]] = {}

    def select(self, reading: Reading | None, now: float, max_age: float) -> Event | None:
        if reading is not None and reading.test:
            raise ValueError("TEST readings cannot enter live alert evaluation")
        if reading is None or not reading.reliable(now, max_age):
            return Event.STALE if self.rules[Event.STALE].enabled else None
        candidates = {
            Event.URGENT: reading.mmol < self.rules[Event.URGENT].threshold,
            Event.LOW: reading.mmol < self.rules[Event.LOW].threshold,
            Event.FALLING: reading.direction in ("SingleDown", "DoubleDown"),
            Event.HIGH: reading.mmol > self.rules[Event.HIGH].threshold,
            Event.RISING: reading.direction in ("SingleUp", "DoubleUp"),
        }
        return next((e for e, matches in candidates.items() if matches and self.rules[e].enabled), None)

    def eligible(self, event: Event, reading: Reading | None, monotonic: float) -> bool:
        previous = self.last.get(event)
        if previous is None:
            return True
        elapsed = monotonic - previous[0]
        # Unchanged sensor samples never repeat glucose alerts; new samples can repeat after cooldown.
        return elapsed >= self.rules[event].cooldown and (
            event == Event.STALE or reading is not None and reading.timestamp_ms != previous[1]
        )

    def mark(self, event: Event, reading: Reading | None, monotonic: float) -> None:
        self.last[event] = (monotonic, reading.timestamp_ms if reading else None)
