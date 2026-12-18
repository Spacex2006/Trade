"""Summary metrics table and plain-English explanations for each chart."""

from __future__ import annotations

import html
import math

import pandas as pd

import config
from analytics.correlation import beta
from analytics.indicators import rsi, sma
from analytics.returns import log_returns, max_drawdown, simple_returns

CHART_EXPLANATIONS: dict[str, str] = {
    "price": (
        "Shows daily open-high-low-close candles alongside 20-, 50- and 200-day "
        "simple moving averages and share volume. Moving averages smooth out "
        "short-term noise: price above rising averages signals an uptrend, while "
        "heavy volume highlights days with strong conviction."
    ),
    "momentum": (
        "Tracks trend speed using RSI(14) and MACD. RSI above 70 often signals "
        "stretched upside momentum and below 30 stretched downside momentum. "
        "MACD compares a fast and slow exponential average; its histogram widens "
        "when momentum is accelerating."
    ),
    "volatility": (
        "Compares realised historical volatility (21-day ~1 month and 63-day "
        "~1 quarter, annualised) against ^VIX, which measures option-implied "
        "30-day market volatility. Spikes usually coincide with sell-offs or "
        "uncertainty around earnings and macro events."
    ),
    "performance": (
        "Rebases every series to 100 at the start of the window so you can "
        "compare returns fairly across different share prices. This shows "
        "whether the lead stock outperformed its supply chain, hyperscaler "
        "customers and broad benchmarks."
    ),
    "correlation": (
        "Measures how closely daily log returns move together on a scale from "
        "-1 (opposite) to +1 (lockstep). Correlating returns rather than prices "
        "avoids misleadingly high numbers caused by shared long-term drift. "
        "Values near +1 mean weaker diversification across those tickers."
    ),
    "drawdown": (
        "Shows the percentage decline from each asset's highest prior close in "
        "the window. Comparing the focus stock against QQQ highlights how much "
        "extra downside pain it experiences during market pullbacks."
    ),
}


def _trailing_return(close: pd.Series, lookback: int) -> float:
    """Simple return over the last ``lookback`` trading sessions."""
    if len(close) <= lookback:
        return float("nan")
    return float((close.iloc[-1] / close.iloc[-1 - lookback]) - 1.0)


def _ytd_return(close: pd.Series) -> float:
    """Year-to-date simple return anchored to the prior year's final close."""
    if close.empty:
        return float("nan")
    current_year = close.index[-1].year
    prior = close[close.index.year < current_year]
    base = prior.iloc[-1] if not prior.empty else close[close.index.year == current_year].iloc[0]
    return float((close.iloc[-1] / base) - 1.0) if base > 0 else float("nan")


def build_summary_table(
    prices: dict[str, pd.DataFrame],
    benchmark: str = "QQQ",
) -> pd.DataFrame:
    """Build a cross-ticker snapshot table of returns, risk and technicals."""
    bench_rets = (
        log_returns(prices[benchmark]["close"])
        if benchmark in prices and not prices[benchmark].empty
        else pd.Series(dtype="float64")
    )
    rows: list[dict[str, float | str]] = []
    for ticker, df in prices.items():
        if df.empty or "close" not in df.columns:
            continue
        close = df["close"].dropna().astype("float64")
        if close.empty:
            continue
        s_rets = simple_returns(close).dropna()
        l_rets = log_returns(close).dropna()
        ann_vol = (
            float(s_rets.std(ddof=1) * math.sqrt(config.TRADING_DAYS_PER_YEAR))
            if len(s_rets) >= 2 else float("nan")
        )
        rsi_series = rsi(close, 14).dropna()
        sma50 = sma(close, 50).dropna()
        dist_sma50 = (
            float((close.iloc[-1] / sma50.iloc[-1]) - 1.0)
            if not sma50.empty and sma50.iloc[-1] > 0 else float("nan")
        )
        rows.append({
            "ticker": ticker,
            "last_close": float(close.iloc[-1]),
            "ret_1d": _trailing_return(close, 1),
            "ret_1m": _trailing_return(close, 21),
            "ret_ytd": _ytd_return(close),
            "ret_1y": _trailing_return(close, config.TRADING_DAYS_PER_YEAR),
            "ann_vol": ann_vol,
            "max_drawdown": max_drawdown(close),
            "beta_qqq": beta(l_rets, bench_rets) if not bench_rets.empty else float("nan"),
            "rsi_14": float(rsi_series.iloc[-1]) if not rsi_series.empty else float("nan"),
            "dist_sma50": dist_sma50,
        })
    return pd.DataFrame(rows)


def _fmt_pct(val: float, signed: bool = True) -> str:
    if pd.isna(val):
        return "—"
    return f"{val * 100:+.2f}%" if signed else f"{val * 100:.2f}%"


def _fmt_num(val: float) -> str:
    return "—" if pd.isna(val) else f"{val:,.2f}"


def _tone_class(val: float) -> str:
    if pd.isna(val) or val == 0:
        return ""
    return "pos" if val > 0 else "neg"


def format_summary_html(summary: pd.DataFrame) -> str:
    """Render the summary DataFrame as a styled, colour-coded HTML table."""
    if summary.empty:
        return "<p>No price data available to build a summary table.</p>"
    headers = [
        "Ticker", "Last Close", "1D", "1M", "YTD", "1Y",
        "Ann. Vol", "Max DD", "Beta (QQQ)", "RSI(14)", "vs SMA50",
    ]
    thead = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body_rows: list[str] = []
    for row in summary.itertuples(index=False):
        cells = [
            f"<td class='ticker'>{html.escape(str(row.ticker))}</td>",
            f"<td>{_fmt_num(row.last_close)}</td>",
            f"<td class='{_tone_class(row.ret_1d)}'>{_fmt_pct(row.ret_1d)}</td>",
            f"<td class='{_tone_class(row.ret_1m)}'>{_fmt_pct(row.ret_1m)}</td>",
            f"<td class='{_tone_class(row.ret_ytd)}'>{_fmt_pct(row.ret_ytd)}</td>",
            f"<td class='{_tone_class(row.ret_1y)}'>{_fmt_pct(row.ret_1y)}</td>",
            f"<td>{_fmt_pct(row.ann_vol, signed=False)}</td>",
            f"<td class='neg'>{_fmt_pct(row.max_drawdown)}</td>",
            f"<td>{_fmt_num(row.beta_qqq)}</td>",
            f"<td>{_fmt_num(row.rsi_14)}</td>",
            f"<td class='{_tone_class(row.dist_sma50)}'>{_fmt_pct(row.dist_sma50)}</td>",
        ]
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<div class='table-wrap'><table><thead><tr>{thead}</tr></thead><tbody>{''.join(body_rows)}</tbody></table></div>"


if __name__ == "__main__":
    from data.prices import load_prices

    data = load_prices(["NVDA", "QQQ", "SPY", "^VIX"], period="1y", interval="1d")
    tbl = build_summary_table(data)
    print(tbl.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
