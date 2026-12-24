"""Offline tests for Angel One read-only client and instrument lookup."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from cipla import angel_client as ac
from cipla.angel_instruments import filter_nse, yahoo_to_angel

TECH_DIR = Path(__file__).resolve().parent.parent
ANGEL_CLIENT_PATH = TECH_DIR / "cipla" / "angel_client.py"
BOT_DIR = TECH_DIR / "bot"

# RFC 6238 Appendix B test vector: ASCII "12345678901234567890" in base32.
_RFC_SECRET_B32 = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


class _FailIfCalledSession:
    """Fake requests.Session that fails if any network call is attempted."""

    def post(self, *args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Network call must not be made for disallowed paths")


class _StubResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeSession:
    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.calls: list[tuple[str, dict[str, Any], dict[str, str]]] = []

    def post(self, url: str, json: dict[str, Any], headers: dict[str, str], timeout: float) -> _StubResponse:
        self.calls.append((url, json, headers))
        return _StubResponse(self._responses.pop(0))


def _sample_creds() -> ac.AngelCredentials:
    return ac.AngelCredentials(
        api_key="SECRET_API_KEY",
        client_code="SECRET_CLIENT",
        mpin="1234",
        totp_secret=_RFC_SECRET_B32,
    )


@pytest.mark.parametrize(
    ("at", "expected"),
    [
        (59, "94287082"),
        (1111111109, "07081804"),
    ],
)
def test_totp_now_matches_rfc6238_vectors(at: int, expected: str) -> None:
    assert ac.totp_now(_RFC_SECRET_B32, at=at, digits=8) == expected


def test_totp_now_normalizes_whitespace_and_case() -> None:
    spaced = "gezd gnbv gy3t qojq gezd gnbv gy3t qojq"
    assert ac.totp_now(spaced, at=59, digits=8) == "94287082"


def test_post_rejects_disallowed_path_without_network() -> None:
    client = ac.AngelDataClient(_sample_creds(), session=_FailIfCalledSession())  # type: ignore[arg-type]
    with pytest.raises(ac.AngelError):
        client._post("/rest/secure/angelbroking/order/v1/placeOrder", {})


def test_parse_candles_converts_ist_to_utc_and_deduplicates() -> None:
    rows = [
        ["2026-01-05T09:20:00+0530", 1510, 1515, 1508, 1512, 200],
        ["2026-01-05T09:15:00+05:30", 1500, 1512, 1498, 1510, 100],
        ["2026-01-05T09:15:00+05:30", 1501, 1513, 1499, 1511, 150],
    ]
    df = ac.parse_candles(rows)
    assert df.index.name == "timestamp"
    assert str(df.index.tz) == "UTC"
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]
    assert all(dtype == "float64" for dtype in df.dtypes)
    assert len(df) == 2
    assert df.index[0] == pd.Timestamp("2026-01-05T03:45:00Z")
    assert df.iloc[0]["close"] == pytest.approx(1511.0)


def test_parse_candles_empty_returns_standard_frame() -> None:
    df = ac.parse_candles([])
    assert df.empty
    assert df.index.name == "timestamp"
    assert str(df.index.tz) == "UTC"
    assert list(df.columns) == ["open", "high", "low", "close", "volume"]


def test_filter_nse_keeps_only_nse_and_stringifies_tokens() -> None:
    rows = [
        {"exch_seg": "NSE", "symbol": "CIPLA-EQ", "token": 694},
        {"exch_seg": "BSE", "symbol": "CIPLA", "token": "500087"},
        {"exch_seg": "NFO", "symbol": "CIPLA29JAN26FUT", "token": "99999"},
        {"exch_seg": "NSE", "symbol": "", "token": "123"},
    ]
    assert filter_nse(rows) == {"CIPLA-EQ": "694"}


def test_yahoo_to_angel_converts_and_rejects_non_ns() -> None:
    assert yahoo_to_angel("CIPLA.NS") == "CIPLA-EQ"
    assert yahoo_to_angel("drreddy.ns") == "DRREDDY-EQ"
    for bad in ("^NSEI", "^CNXPHARMA", "NVDA", "CIPLA.BO", ".NS"):
        with pytest.raises(ValueError):
            yahoo_to_angel(bad)


def test_credentials_repr_hides_secrets_and_reports_missing() -> None:
    creds = _sample_creds()
    rendered = repr(creds)
    for secret in (creds.api_key, creds.client_code, creds.mpin, creds.totp_secret):
        assert secret not in rendered
    assert creds.missing == []

    partial = ac.AngelCredentials(api_key="KEY", client_code="", mpin="", totp_secret="SEC")
    assert partial.missing == ["ANGEL_CLIENT_CODE", "ANGEL_MPIN"]
    assert "KEY" not in repr(partial)
    assert "SEC" not in repr(partial)


def test_client_lazy_login_quote_ltp_and_logout() -> None:
    fake = _FakeSession([
        {"status": True, "data": {"jwtToken": "FAKE_JWT"}},
        {"status": True, "data": {"fetched": [{"symbolToken": "694", "ltp": 1525.75}]}},
        {"status": True, "data": {}},
    ])
    client = ac.AngelDataClient(_sample_creds(), session=fake)  # type: ignore[arg-type]
    assert client.ltp("694") == pytest.approx(1525.75)
    assert fake.calls[0][0].endswith(ac.LOGIN_PATH)
    assert fake.calls[1][0].endswith(ac.QUOTE_PATH)
    assert fake.calls[1][2]["Authorization"] == "Bearer FAKE_JWT"
    client.logout()
    assert fake.calls[2][0].endswith(ac.LOGOUT_PATH)


def test_client_candles_formats_ist_window() -> None:
    fake = _FakeSession([
        {"status": True, "data": {"jwtToken": "FAKE_JWT"}},
        {"status": True, "data": [["2026-01-05T09:15:00+05:30", 1, 2, 0.5, 1.5, 10]]},
    ])
    client = ac.AngelDataClient(_sample_creds(), session=fake)  # type: ignore[arg-type]
    df = client.candles(
        "694",
        "ONE_DAY",
        datetime(2026, 1, 5, 3, 45, tzinfo=timezone.utc),
        datetime(2026, 1, 6, 10, 0, tzinfo=timezone.utc),
    )
    assert len(df) == 1
    body = fake.calls[1][1]
    assert body["fromdate"] == "2026-01-05 09:15"
    assert body["todate"] == "2026-01-06 15:30"


def test_angel_client_source_contains_no_forbidden_tokens() -> None:
    text_lower = ANGEL_CLIENT_PATH.read_text(encoding="utf-8").lower()
    for token in ("order", "gtt", "/rest/secure/angelbroking/order"):
        assert token not in text_lower, f"Forbidden token {token!r} found in angel_client.py"


def test_bot_package_does_not_import_angel_client() -> None:
    for path in sorted(BOT_DIR.rglob("*.py")):
        text_lower = path.read_text(encoding="utf-8").lower()
        assert "cipla.angel_client" not in text_lower, f"{path} imports cipla.angel_client"
        assert "angel_client" not in text_lower, f"{path} references angel_client"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
