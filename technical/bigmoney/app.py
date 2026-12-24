"""Dash application factory and CLI launcher for Big Money Tracker."""

from __future__ import annotations

import argparse
import threading
import webbrowser

import dash

from bigmoney.callbacks import load_snapshot, register_callbacks
from bigmoney.watch import WATCH_CSS, register_watch_callbacks
from bigmoney.layout import EXTRA_CSS, build_layout
from dashboard.app import _INDEX_HTML
from dashboard.theme import CSS
from utils.logging_setup import get_logger

log = get_logger(__name__)

HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8052


def create_app() -> dash.Dash:
    """Create the Big Money Tracker Dash app without making network calls."""
    app = dash.Dash(
        __name__,
        title="Big Money Tracker — NSE",
        suppress_callback_exceptions=False,
    )
    app.index_string = _INDEX_HTML.replace("%CSS%", CSS + "\n" + EXTRA_CSS + "\n" + WATCH_CSS)
    app.layout = build_layout()
    register_callbacks(app)
    register_watch_callbacks(app, load_snapshot)
    return app


def main() -> None:
    """Parse CLI args, optionally open a browser tab, and start Dash locally."""
    parser = argparse.ArgumentParser(description="Start the Big Money Tracker (NSE) dashboard.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Local port (default: {DEFAULT_PORT}).")
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser window automatically.")
    args = parser.parse_args()

    url = f"http://{HOST}:{args.port}"
    log.info("Starting Big Money Tracker at %s", url)
    if not args.no_open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app = create_app()
    app.run(host=HOST, port=args.port, debug=False)


if __name__ == "__main__":
    demo_app = create_app()
    print("Created offline app:", demo_app.title)
