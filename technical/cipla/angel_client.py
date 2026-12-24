"""DATA-ONLY Angel One SmartAPI client.

Angel One is a REAL-money broker with no paper-trading mode. This client can
only log in, read historical candles, read market quotes, and log out. Buy/sell
execution is impossible by construction: ``_post`` validates every path against
``ALLOWED_PATHS`` before any network call is attempted.
"""

from __future__ import annotations

import socket
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd
import requests

from cipla.totp import totp_now  # noqa: F401  (re-exported: tests and demo import it from here)
from data.base_provider import PRICE_COLUMNS, empty_price_frame
from utils.logging_setup import get_logger

log = get_logger(__name__)

BASE_URL = "https://apiconnect.angelone.in"
LOGIN_PATH = "/rest/auth/angelbroking/user/v1/loginByPassword"
CANDLE_PATH = "/rest/secure/angelbroking/historical/v1/getCandleData"
QUOTE_PATH = "/rest/secure/angelbroking/market/v1/quote/"
LOGOUT_PATH = "/rest/secure/angelbroking/user/v1/logout"
ALLOWED_PATHS: frozenset[str] = frozenset({LOGIN_PATH, CANDLE_PATH, QUOTE_PATH, LOGOUT_PATH})

# Per-call lookback limits (days); wider ranges are split across chunks.
INTERVAL_MAX_DAYS: dict[str, int] = {
    "ONE_MINUTE": 30, "THREE_MINUTE": 60, "FIVE_MINUTE": 100, "TEN_MINUTE": 100,
    "FIFTEEN_MINUTE": 200, "THIRTY_MINUTE": 200, "ONE_HOUR": 400, "ONE_DAY": 2000,
}

_IST = ZoneInfo("Asia/Kolkata")
_CHUNK_PAUSE_SECONDS = 0.4  # stay comfortably under the 3 calls/sec cap
_CRED_ENV_MAP: tuple[tuple[str, str], ...] = (
    ("api_key", "ANGEL_API_KEY"), ("client_code", "ANGEL_CLIENT_CODE"),
    ("mpin", "ANGEL_MPIN"), ("totp_secret", "ANGEL_TOTP_SECRET"),
)


class AngelError(RuntimeError):
    """Raised on Angel One authentication, validation, or API failures."""


@dataclass(frozen=True)
class AngelCredentials:
    """Angel One login credentials; ``repr`` hides every secret value."""

    api_key: str
    client_code: str
    mpin: str
    totp_secret: str

    @property
    def missing(self) -> list[str]:
        return [env for attr, env in _CRED_ENV_MAP if not getattr(self, attr, "").strip()]

    @classmethod
    def from_keys_file(cls) -> AngelCredentials:
        import config

        return cls(
            api_key=config._setting("ANGEL_API_KEY"), client_code=config._setting("ANGEL_CLIENT_CODE"),
            mpin=config._setting("ANGEL_MPIN"), totp_secret=config._setting("ANGEL_TOTP_SECRET"),
        )

    def __repr__(self) -> str:
        flags = ", ".join(f"{a}={'set' if getattr(self, a, '').strip() else 'missing'}" for a, _ in _CRED_ENV_MAP)
        return f"AngelCredentials({flags})"


def parse_candles(rows: list[Any]) -> pd.DataFrame:
    """Parse raw Angel ``[ts, o, h, l, c, v]`` rows into a UTC OHLCV frame.

    Broker candles are RAW (not dividend-adjusted), unlike Yahoo's adjusted bars,
    so splits/dividends create level differences when compared across sources.
    """
    if not rows:
        return empty_price_frame()
    timestamps: list[pd.Timestamp] = []
    values: list[tuple[float, float, float, float, float]] = []
    for ts_raw, o, h, l, c, v in rows:
        dt = datetime.fromisoformat(str(ts_raw))
        timestamps.append(pd.Timestamp(dt.replace(tzinfo=_IST) if dt.tzinfo is None else dt).tz_convert("UTC"))
        values.append((float(o), float(h), float(l), float(c), float(v)))
    frame = pd.DataFrame(values, index=pd.DatetimeIndex(timestamps, tz="UTC", name="timestamp"),
                         columns=list(PRICE_COLUMNS), dtype="float64")
    return frame.sort_index().loc[lambda df: ~df.index.duplicated(keep="last")]


def _local_ip() -> str:
    """Best-effort local IP via UDP socket connect without sending any packet."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return str(sock.getsockname()[0])
    except OSError:
        return "127.0.0.1"


def _mac_address() -> str:
    raw = f"{uuid.getnode():012x}"
    return ":".join(raw[i : i + 2] for i in range(0, 12, 2))


def _to_ist_str(dt: datetime) -> str:
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(_IST).strftime("%Y-%m-%d %H:%M")


class AngelDataClient:
    """Read-only Angel One SmartAPI session (login, candles, quotes, logout)."""

    def __init__(self, creds: AngelCredentials, session: requests.Session | None = None,
                 timeout: float = 15.0) -> None:
        self._creds = creds
        self._session = session if session is not None else requests.Session()
        self._timeout = timeout
        self._jwt: str | None = None
        self._ip = _local_ip()
        self._mac = _mac_address()

    @classmethod
    def from_keys_file(cls) -> AngelDataClient:
        creds = AngelCredentials.from_keys_file()
        if creds.missing:
            raise AngelError(f"Missing Angel One credentials: {', '.join(creds.missing)}")
        return cls(creds)

    @property
    def logged_in(self) -> bool:
        """True while this client holds a session token."""
        return self._jwt is not None

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json", "Accept": "application/json",
            "X-UserType": "USER", "X-SourceID": "WEB",
            "X-ClientLocalIP": self._ip, "X-ClientPublicIP": self._ip,
            "X-MACAddress": self._mac, "X-PrivateKey": self._creds.api_key,
        }
        if self._jwt:
            headers["Authorization"] = f"Bearer {self._jwt}"
        return headers

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """POST only to allowlisted paths; raise AngelError before any I/O otherwise."""
        if path not in ALLOWED_PATHS:
            raise AngelError(f"Disallowed Angel One API path blocked: {path!r}")
        resp = self._session.post(f"{BASE_URL}{path}", json=body, headers=self._headers(), timeout=self._timeout)
        resp.raise_for_status()
        payload: dict[str, Any] = resp.json()
        if not payload.get("status"):
            msg = str(payload.get("message", "Unknown Angel API error"))
            code = str(payload.get("errorcode", "")).strip()
            raise AngelError(f"{msg} ({code})" if code else msg)
        return payload

    def login(self) -> None:
        """Authenticate with client code, MPIN, and TOTP; never logs secrets or tokens."""
        self._jwt = None  # drop any expired token so a refused login reads as logged out
        payload = self._post(LOGIN_PATH, {
            "clientcode": self._creds.client_code,
            "password": self._creds.mpin,
            "totp": totp_now(self._creds.totp_secret),
        })
        jwt = (payload.get("data") or {}).get("jwtToken")
        if not jwt:
            raise AngelError("Angel login succeeded without returning a jwtToken")
        self._jwt = str(jwt)
        log.info("Angel One data session established")

    def candles(self, symbol_token: str, interval: str, start: datetime, end: datetime,
                exchange: str = "NSE") -> pd.DataFrame:
        """Fetch raw OHLCV candles across ``[start, end]``, chunked by interval limit."""
        if interval not in INTERVAL_MAX_DAYS:
            raise ValueError(f"Unsupported interval {interval!r}; choose from {sorted(INTERVAL_MAX_DAYS)}")
        start_utc = (start.replace(tzinfo=timezone.utc) if start.tzinfo is None else start).astimezone(timezone.utc)
        end_utc = (end.replace(tzinfo=timezone.utc) if end.tzinfo is None else end).astimezone(timezone.utc)
        if end_utc < start_utc:
            raise ValueError("end must be on or after start")
        if not self._jwt:
            self.login()

        max_span = timedelta(days=INTERVAL_MAX_DAYS[interval])
        rows: list[Any] = []
        cursor, chunk_idx = start_utc, 0
        while True:
            if chunk_idx > 0:
                time.sleep(_CHUNK_PAUSE_SECONDS)
            chunk_end = min(cursor + max_span, end_utc)
            payload = self._post(CANDLE_PATH, {
                "exchange": exchange, "symboltoken": str(symbol_token), "interval": interval,
                "fromdate": _to_ist_str(cursor), "todate": _to_ist_str(chunk_end),
            })
            rows.extend(payload.get("data") or [])
            chunk_idx += 1
            if chunk_end >= end_utc:
                break
            cursor = chunk_end
        return parse_candles(rows)

    def quote(self, tokens: list[str], mode: str = "LTP", exchange: str = "NSE") -> list[dict[str, Any]]:
        """Fetch live quote snapshots for ``tokens`` (logs in lazily if needed)."""
        if not self._jwt:
            self.login()
        payload = self._post(QUOTE_PATH, {"mode": mode, "exchangeTokens": {exchange: [str(t) for t in tokens]}})
        return list((payload.get("data") or {}).get("fetched") or [])

    def ltp(self, token: str) -> float:
        """Return the last traded price for ``token``, or raise ``AngelError``."""
        target = str(token)
        for item in self.quote([target], mode="LTP"):
            if str(item.get("symbolToken")) == target and item.get("ltp") is not None:
                return float(item["ltp"])
        raise AngelError(f"LTP not fetched for symbol token {target!r}")

    def logout(self) -> None:
        """Invalidate the active JWT session; ignore remote errors and clear token."""
        if not self._jwt:
            return
        try:
            self._post(LOGOUT_PATH, {"clientcode": self._creds.client_code})
        except Exception:
            log.warning("Angel One logout failed; clearing local token anyway")
        finally:
            self._jwt = None

    def __enter__(self) -> AngelDataClient:
        self.login()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.logout()


if __name__ == "__main__":
    sample_rows = [
        ["2026-01-05T09:15:00+05:30", 1500.0, 1512.5, 1498.0, 1510.0, 123456],
        ["2026-01-05T09:20:00+0530", 1510.0, 1515.0, 1507.5, 1514.0, 98765],
    ]
    print("Allowed paths:", sorted(ALLOWED_PATHS))
    print("RFC 6238 sample TOTP (digits=8, at=59):", totp_now("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", at=59, digits=8))
    print("Parsed offline candles (UTC):")
    print(parse_candles(sample_rows).to_string())
