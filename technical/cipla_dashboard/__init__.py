"""Live Dash market desk for Cipla (NSE) and Indian pharma peers.

Completely separate from the NVDA dashboard in ``dashboard/``. Reuses shared
theme, caching, analytics, news sentiment, and the data-only Angel One client.
"""

__all__ = ["create_app"]


def create_app():
    """Lazy import so importing the package stays fast and side-effect free."""
    from cipla_dashboard.app import create_app as _create_app

    return _create_app()


if __name__ == "__main__":
    print("Cipla Market Desk package — run via `python -m cipla_dashboard`.")
