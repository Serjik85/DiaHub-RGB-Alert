import pytest

from diahub_rgb.core.alerts import AlertEngine
from diahub_rgb.core.models import Event, Reading, default_rules

NOW = 1_800_000_000.0


def reading(mmol=5.5, direction="Flat", age=0, **kwargs):
    return Reading(mmol * 18, int((NOW - age * 60) * 1000), direction, **kwargs)


@pytest.mark.parametrize(
    "value,trend,expected",
    [
        (2.99, "DoubleUp", Event.URGENT),
        (3.0, "Flat", Event.LOW),
        (3.89, "SingleDown", Event.LOW),
        (3.9, "Flat", None),
        (3.9, "SingleDown", Event.FALLING),
        (14, "SingleDown", Event.FALLING),
        (13, "Flat", None),
        (13.001, "SingleUp", Event.HIGH),
        (9, "DoubleUp", Event.RISING),
        (5, "FortyFiveDown", None),
        (5, "Unknown", None),
        (5, "NOT COMPUTABLE", None),
        (5, "RATE OUT OF RANGE", None),
    ],
)
def test_thresholds_and_priorities(value, trend, expected):
    engine = AlertEngine(default_rules())
    assert engine.select(reading(value, trend), NOW, 10) == expected


@pytest.mark.parametrize("sample", [None, reading(2, age=10.01), reading(2, age=-2.01), reading(2, noise=3)])
def test_invalid_data_overrides_urgent(sample):
    assert AlertEngine(default_rules()).select(sample, NOW, 10) == Event.STALE


def test_age_boundaries():
    engine = AlertEngine(default_rules())
    assert engine.select(reading(age=10), NOW, 10) is None
    assert engine.select(reading(age=-2), NOW, 10) is None


def test_cooldown_and_deduplication():
    engine = AlertEngine(default_rules())
    sample = reading(3.5)
    assert engine.eligible(Event.LOW, sample, 0)
    engine.mark(Event.LOW, sample, 0)
    assert not engine.eligible(Event.LOW, sample, 1000)
    newer = reading(3.5, age=-1)
    assert not engine.eligible(Event.LOW, newer, 299)
    assert engine.eligible(Event.LOW, newer, 300)
    assert engine.eligible(Event.URGENT, reading(2.8), 1)
    engine.mark(Event.STALE, sample, 0)
    assert engine.eligible(Event.STALE, sample, 300)


def test_disable_and_test_isolation():
    rules = default_rules()
    rules[Event.URGENT].enabled = False
    engine = AlertEngine(rules)
    assert engine.select(reading(2.8), NOW, 10) == Event.LOW
    with pytest.raises(ValueError, match="TEST"):
        engine.select(reading(test=True), NOW, 10)
    rules[Event.STALE].enabled = False
    assert engine.select(reading(2.8, age=30), NOW, 10) is None
