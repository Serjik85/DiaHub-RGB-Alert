import math
from urllib.parse import urlsplit, urlunsplit

import requests

from diahub_rgb.core.models import Reading


class NightscoutError(RuntimeError):
    """Safe public error: never includes request URLs, tokens or response bodies."""


def normalize_url(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.username
            or parts.password
            or parts.query
            or parts.fragment
            or parts.port == 0
        ):
            raise ValueError
        return urlunsplit((parts.scheme, parts.netloc, parts.path.rstrip("/"), "", ""))
    except ValueError:
        raise ValueError("Use an HTTPS server URL without credentials, query or fragment") from None


def parse_entries(payload: object) -> list[Reading]:
    if isinstance(payload, dict):
        payload = payload.get("value")
    if not isinstance(payload, list):
        raise NightscoutError("Invalid Nightscout response format")
    readings = []
    for entry in payload:
        if not isinstance(entry, dict) or entry.get("type", "sgv") != "sgv":
            continue
        try:
            sgv, stamp = entry["sgv"], entry["date"]
            noise = entry.get("noise", 0)
            if any(
                isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
                for v in (sgv, stamp, noise)
            ):
                continue
            if not 20 <= sgv <= 600 or stamp <= 0 or stamp != int(stamp) or not 0 <= noise <= 4:
                continue
            direction = entry.get("direction")
            readings.append(
                Reading(
                    float(sgv), int(stamp), direction if isinstance(direction, str) else "Unknown", int(noise)
                )
            )
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
    # Latest timestamp wins; do not silently use an older good reading if latest is noisy/future.
    return sorted(readings, key=lambda r: r.timestamp_ms, reverse=True)


class NightscoutClient:
    def __init__(self, server_url: str, token: str, session=None):
        self.url = normalize_url(server_url) + "/api/v1/entries.json"
        self._token = token
        self.session = session or requests.Session()

    def fetch(self) -> list[Reading]:
        try:
            # Redirects are rejected so a token cannot be forwarded to another origin or HTTP.
            response = self.session.get(
                self.url, params={"count": 3, "token": self._token}, timeout=(5, 10), allow_redirects=False
            )
            if response.status_code != 200:
                messages = {
                    401: "Unauthorized: check the read-only token",
                    403: "Forbidden: check token permissions",
                    429: "Rate limited: retrying with backoff",
                }
                raise NightscoutError(
                    messages.get(response.status_code, f"Nightscout returned HTTP {response.status_code}")
                )
            return parse_entries(response.json())
        except NightscoutError:
            raise
        except (requests.RequestException, ValueError):
            raise NightscoutError("Nightscout connection failed or returned invalid JSON") from None

    def close(self) -> None:
        self.session.close()
