"""Dash application factory and CLI entry point."""

from __future__ import annotations

import argparse
import threading
import webbrowser

import dash

import config
from dashboard.callbacks import register_callbacks
from dashboard.layout import build_layout
from utils.logging_setup import get_logger

log = get_logger(__name__)

_INDEX_HTML = """<!DOCTYPE html>
<html>
  <head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <style>
      * { box-sizing: border-box; }
      body {
        margin: 0;
        background: #0b1120;
        color: #e2e8f0;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }
      .dashboard-shell { padding: 12px; max-width: 1800px; margin: 0 auto; }
      .main-grid { display: grid; grid-template-columns: minmax(0, 2.2fr) minmax(300px, 1fr); gap: 12px; }
      .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; }
      .options-grid { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.3fr); gap: 12px; }
      @media (max-width: 1100px) {
        .main-grid, .options-grid { grid-template-columns: 1fr; }
      }
      a:hover { text-decoration: underline; }
    </style>
  </head>
  <body>
    {%app_entry%}
    <footer>
      {%config%}
      {%scripts%}
      {%renderer%}
    </footer>
  </body>
</html>
"""


def create_app() -> dash.Dash:
    """Create and configure the Dash dashboard application."""
    app = dash.Dash(
        __name__,
        title="NVDA Live Market Dashboard",
        suppress_callback_exceptions=False,
    )
    app.index_string = _INDEX_HTML
    app.layout = build_layout()
    register_callbacks(app)
    return app


def main() -> None:
    """Parse CLI args, optionally open a browser tab, and start Dash."""
    parser = argparse.ArgumentParser(description="Start the live NVDA market dashboard.")
    parser.add_argument("--port", type=int, default=config.DASHBOARD_PORT, help="Local port (default: config.DASHBOARD_PORT).")
    parser.add_argument("--no-open", action="store_true", help="Do not open a browser window automatically.")
    args = parser.parse_args()

    url = f"http://{config.DASHBOARD_HOST}:{args.port}"
    log.info("Starting dashboard at %s", url)
    if not args.no_open:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app = create_app()
    app.run(host=config.DASHBOARD_HOST, port=args.port, debug=False)
