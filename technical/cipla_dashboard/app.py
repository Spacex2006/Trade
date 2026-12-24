"""Dash application factory and CLI entry point for Cipla Market Desk.

Runs on ``127.0.0.1`` only, defaulting to port ``8051`` so it can run side by
side with the NVDA dashboard on port ``8050``.
"""

from __future__ import annotations

import argparse
import threading
import webbrowser

import dash

from cipla_dashboard.callbacks import register_callbacks
from cipla_dashboard.layout import build_layout
from dashboard.app import _INDEX_HTML
from dashboard.theme import CSS
from utils.logging_setup import get_logger

log = get_logger(__name__)

HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8051


def create_app() -> dash.Dash:
    """Create and configure the Cipla Market Desk Dash application (offline)."""
    app = dash.Dash(__name__, title="Cipla Market Desk", suppress_callback_exceptions=False)
    app.index_string = _INDEX_HTML.replace("%CSS%", CSS)
    app.layout = build_layout()
    register_callbacks(app)
    return app


def main() -> None:
    """Parse CLI flags, optionally open a browser tab, and start Dash locally."""
    parser = argparse.ArgumentParser(description="Start the live Cipla (NSE) market dashboard.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Local port (default: {DEFAULT_PORT}).")
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser window automatically.")
    args = parser.parse_args()

    url = f"http://{HOST}:{args.port}"
    log.info("Starting Cipla Market Desk at %s", url)
    if not args.no_open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app = create_app()
    app.run(host=HOST, port=args.port, debug=False)


if __name__ == "__main__":
    main()
