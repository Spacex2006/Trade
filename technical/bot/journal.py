"""CSV trade journal for simulated paper-trading runs.

Recording every fill and daily summary to plain CSV files makes it easy to
audit trades in a spreadsheet, review why each signal fired, and compare
strategy changes over time.
"""

from __future__ import annotations

import csv
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import config
from bot.models import Fill, SignalAction
from utils.timeutils import now_utc, to_utc

FILL_COLUMNS: tuple[str, ...] = (
    "timestamp_utc",
    "run_id",
    "ticker",
    "side",
    "qty",
    "market_price",
    "fill_price",
    "slippage_cost",
    "commission",
    "cash",
    "equity",
    "realized_pnl",
    "strategy",
    "reason",
)

SUMMARY_COLUMNS: tuple[str, ...] = (
    "date_utc",
    "run_id",
    "ticker",
    "strategy",
    "bars_processed",
    "trades",
    "start_equity",
    "end_equity",
    "return_pct",
    "max_drawdown_pct",
    "buy_hold_return_pct",
)


def _append_row(path: Path, columns: tuple[str, ...], row: dict[str, object]) -> None:
    """Append one CSV row, writing the header if the file is new or empty."""
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0
    with path.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        if write_header:
            writer.writeheader()
        writer.writerow(row)


class TradeJournal:
    """Appends simulated fills and daily run summaries to CSV files."""

    def __init__(
        self,
        journal_dir: Path = config.JOURNAL_DIR,
        run_id: str | None = None,
    ) -> None:
        self.journal_dir = Path(journal_dir)
        if self.journal_dir == config.JOURNAL_DIR:
            config.ensure_dirs()
        else:
            self.journal_dir.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id or now_utc().strftime("%Y%m%dT%H%M%SZ")
        self.fills_path: Path = self.journal_dir / "fills.csv"
        self.summary_path: Path = self.journal_dir / "daily_summary.csv"

    def record_fill(self, fill: Fill) -> None:
        """Append one executed simulated fill to ``fills.csv``."""
        row: dict[str, object] = {
            "timestamp_utc": to_utc(fill.timestamp).isoformat(),
            "run_id": self.run_id,
            "ticker": fill.ticker,
            "side": fill.side.value,
            "qty": fill.qty,
            "market_price": f"{fill.market_price:.4f}",
            "fill_price": f"{fill.fill_price:.4f}",
            "slippage_cost": f"{fill.slippage_cost:.4f}",
            "commission": f"{fill.commission:.4f}",
            "cash": f"{fill.cash_after:.2f}",
            "equity": f"{fill.equity_after:.2f}",
            "realized_pnl": f"{fill.realized_pnl:.2f}",
            "strategy": fill.strategy,
            "reason": fill.reason,
        }
        _append_row(self.fills_path, FILL_COLUMNS, row)

    def record_summary(
        self,
        *,
        ticker: str,
        strategy: str,
        bars_processed: int,
        trades: int,
        start_equity: float,
        end_equity: float,
        return_pct: float,
        max_drawdown_pct: float,
        buy_hold_return_pct: float,
        date_utc: datetime | None = None,
    ) -> None:
        """Append one session summary row to ``daily_summary.csv``."""
        ts = to_utc(date_utc or now_utc())
        row: dict[str, object] = {
            "date_utc": ts.isoformat(),
            "run_id": self.run_id,
            "ticker": ticker,
            "strategy": strategy,
            "bars_processed": bars_processed,
            "trades": trades,
            "start_equity": f"{start_equity:.2f}",
            "end_equity": f"{end_equity:.2f}",
            "return_pct": f"{return_pct:.4f}",
            "max_drawdown_pct": f"{max_drawdown_pct:.4f}",
            "buy_hold_return_pct": f"{buy_hold_return_pct:.4f}",
        }
        _append_row(self.summary_path, SUMMARY_COLUMNS, row)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        journal = TradeJournal(journal_dir=Path(tmp), run_id="demo")
        sample = Fill(
            timestamp=datetime.now(timezone.utc),
            ticker="NVDA",
            side=SignalAction.BUY,
            qty=10,
            market_price=100.0,
            fill_price=100.05,
            slippage_cost=0.50,
            commission=0.0,
            cash_after=98_999.50,
            equity_after=99_999.50,
            realized_pnl=0.0,
            strategy="demo",
            reason="example entry",
        )
        journal.record_fill(sample)
        journal.record_summary(
            ticker="NVDA",
            strategy="demo",
            bars_processed=10,
            trades=1,
            start_equity=100_000.0,
            end_equity=99_999.50,
            return_pct=-0.0005,
            max_drawdown_pct=0.0005,
            buy_hold_return_pct=0.0,
        )
        print("Fills CSV:\n" + journal.fills_path.read_text(encoding="utf-8"))
        print("Summary CSV:\n" + journal.summary_path.read_text(encoding="utf-8"))
