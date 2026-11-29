import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from diahub_rgb.core.models import AlertRule, Event, default_rules


def data_directory() -> Path:
    return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / ".local/share"))) / "DiaHub RGB Alert"


def atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)


@dataclass
class Config:
    server_url: str = ""
    poll_interval: int = 30
    max_age: float = 10
    theme: str = "Dark"
    language: str = "en"
    start_minimized: bool = False
    minimize_to_tray: bool = True
    start_with_windows: bool = False
    notifications: bool = False
    history_enabled: bool = True
    logging_level: str = "INFO"
    rules: dict[Event, AlertRule] = field(default_factory=default_rules)

    def validate(self) -> None:
        if (
            not 10 <= self.poll_interval <= 3600
            or not 1 <= self.max_age <= 60
            or self.theme not in ("Dark", "Light")
            or self.language != "en"
            or self.logging_level not in ("DEBUG", "INFO", "WARNING", "ERROR")
        ):
            raise ValueError("Invalid general settings")
        for rule in self.rules.values():
            rule.validate()
        if self.rules[Event.URGENT].threshold > self.rules[Event.LOW].threshold:
            raise ValueError("Urgent Low must not exceed Low Glucose")

    def save(self, path: Path) -> None:
        self.validate()
        data = asdict(self)
        data["rules"] = {e.value: asdict(r) for e, r in self.rules.items()}
        atomic_json(path, data)

    @classmethod
    def load(cls, path: Path) -> "Config":
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        rules = default_rules()
        for name, value in data.pop("rules", {}).items():
            value["hsv"] = tuple(value["hsv"])
            rules[Event(name)] = AlertRule(**value)
        config = cls(**data, rules=rules)
        config.validate()
        return config
