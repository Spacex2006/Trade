"""Static safety scan ensuring technical/bot/ never references real brokers."""

from __future__ import annotations

from pathlib import Path

import pytest

BOT_DIR = Path(__file__).resolve().parent.parent / "bot"
FORBIDDEN_TOKENS: tuple[str, ...] = (
    "alpaca",
    "ib_insync",
    "ccxt",
    "submit_order",
    "api_key",
    "requests.",
)


def test_bot_package_contains_no_broker_or_live_order_tokens() -> None:
    py_files = sorted(BOT_DIR.rglob("*.py"))
    assert len(py_files) > 0, f"No Python files found under {BOT_DIR}"

    violations: list[str] = []
    for path in py_files:
        text_lower = path.read_text(encoding="utf-8").lower()
        for token in FORBIDDEN_TOKENS:
            if token in text_lower:
                violations.append(f"{path.relative_to(BOT_DIR.parent)} contains {token!r}")

    assert not violations, "Safety check failed:\n" + "\n".join(violations)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
