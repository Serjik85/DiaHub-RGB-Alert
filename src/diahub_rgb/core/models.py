import math
from dataclasses import dataclass
from enum import Enum


class Event(str, Enum):
    STALE = "Stale Data"
    URGENT = "Urgent Low"
    LOW = "Low Glucose"
    FALLING = "Fast Falling"
    HIGH = "High Glucose"
    RISING = "Fast Rising"


PRIORITY = {event: rank for rank, event in enumerate(Event)}
ARROWS = {
    "DoubleDown": "↓↓",
    "SingleDown": "↓",
    "FortyFiveDown": "↘",
    "Flat": "→",
    "FortyFiveUp": "↗",
    "SingleUp": "↑",
    "DoubleUp": "↑↑",
}


@dataclass(frozen=True)
class Reading:
    mg_dl: float
    timestamp_ms: int
    direction: str = "Unknown"
    noise: int = 0
    test: bool = False

    @property
    def mmol(self) -> float:
        return self.mg_dl / 18.0

    @property
    def arrow(self) -> str:
        return ARROWS.get(self.direction, "?")

    def age(self, now: float) -> float:
        return (now - self.timestamp_ms / 1000) / 60

    def reliable(self, now: float, max_age: float) -> bool:
        return (
            math.isfinite(self.mg_dl)
            and 20 <= self.mg_dl <= 600
            and self.noise < 3
            and -2 <= self.age(now) <= max_age
        )


@dataclass
class AlertRule:
    enabled: bool = True
    threshold: float = 0
    hsv: tuple[int, int, int] = (0, 255, 255)
    duration: float = 10
    cooldown: float = 300
    effect: str = "Solid"

    def validate(self) -> None:
        if (
            len(self.hsv) != 3
            or any(type(v) is not int or not 0 <= v <= 255 for v in self.hsv)
            or not all(math.isfinite(v) for v in (self.threshold, self.duration, self.cooldown))
            or not 1 <= self.duration <= 120
            or not 0 <= self.cooldown <= 86400
            or not 0 <= self.threshold <= 60
            or self.effect not in ("Solid", "Pulse")
        ):
            raise ValueError("Invalid alert settings")


def default_rules() -> dict[Event, AlertRule]:
    return {
        Event.STALE: AlertRule(threshold=10, hsv=(170, 255, 255)),
        Event.URGENT: AlertRule(threshold=3.0, duration=30, effect="Pulse"),
        Event.LOW: AlertRule(threshold=3.9, duration=20),
        Event.FALLING: AlertRule(hsv=(21, 255, 255)),
        Event.HIGH: AlertRule(threshold=13.0, hsv=(200, 255, 255), duration=15),
        Event.RISING: AlertRule(hsv=(43, 255, 255)),
    }
