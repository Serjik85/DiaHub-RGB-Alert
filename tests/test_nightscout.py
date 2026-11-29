import json
from unittest.mock import Mock

import pytest
import requests

from diahub_rgb.providers.nightscout import NightscoutClient, NightscoutError, normalize_url, parse_entries


def entry(**kwargs):
    return {"sgv": 195, "date": 1_800_000_000_000, "type": "sgv", "direction": "Flat", **kwargs}


@pytest.mark.parametrize("wrapped", [False, True])
def test_parse_conversion_and_sort(wrapped):
    payload = [entry(date=1_799_000_000_000), entry(direction=None)]
    readings = parse_entries({"value": payload} if wrapped else payload)
    assert readings[0].timestamp_ms == 1_800_000_000_000
    assert readings[0].mmol == 195 / 18
    assert readings[0].arrow == "?"
    assert not readings[0].reliable(1_700_000_000, 10)


@pytest.mark.parametrize(
    "bad",
    [
        entry(sgv=float("nan")),
        entry(sgv=True),
        entry(sgv=0),
        entry(date="bad"),
        entry(date=-1),
        entry(date=float("inf")),
        entry(noise="1"),
        {},
    ],
)
def test_malformed_entries(bad):
    assert parse_entries([bad]) == []


def test_empty_and_invalid_response():
    assert parse_entries([]) == []
    with pytest.raises(NightscoutError):
        parse_entries({"invalid": []})


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://u:p@example.com",
        "https://example.com?token=x",
        "https://example.com/#x",
        "file:///secret",
        "https://example.com:bad",
    ],
)
def test_reject_unsafe_urls(url):
    with pytest.raises(ValueError):
        normalize_url(url)


@pytest.mark.parametrize("status", [301, 302, 401, 403, 429, 500])
def test_http_errors_are_redacted(status, caplog):
    session = Mock()
    session.get.return_value.status_code = status
    token = "unit-test-secret-do-not-log"
    client = NightscoutClient("https://example.invalid", token, session=session)
    with pytest.raises(NightscoutError) as exc:
        client.fetch()
    assert token not in str(exc.value) + caplog.text
    assert "https://" not in str(exc.value)
    assert session.get.call_args.kwargs["allow_redirects"] is False
    assert session.get.call_args.kwargs["params"] == {"count": 3, "token": token}


@pytest.mark.parametrize(
    "error",
    [
        requests.Timeout("https://example.invalid?token=secret"),
        requests.ConnectionError("token=secret"),
        json.JSONDecodeError("secret", "", 0),
    ],
)
def test_transport_and_json_errors_are_redacted(error):
    session = Mock()
    session.get.side_effect = error
    with pytest.raises(NightscoutError) as exc:
        NightscoutClient("https://example.invalid", "secret", session).fetch()
    assert "secret" not in str(exc.value)


def test_no_fallback_from_noisy_latest():
    samples = parse_entries([entry(date=1_799_000_000_000), entry(noise=3)])
    assert not samples[0].reliable(1_800_000_000, 10)
