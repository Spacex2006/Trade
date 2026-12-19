"""Visual theme: colour tokens, page CSS and shared Plotly settings.

Every colour lives here so panels never hard-code hex values. The palette is
a neutral dark grey (not navy) with one blue accent. Up/down colours always
travel with a sign or arrow, so meaning never depends on colour alone
(about 1 in 12 men cannot tell red from green).
"""

from __future__ import annotations

# --- Surfaces & text ----------------------------------------------------
BG = "#121212"          # page
PANEL = "#1b1b1b"       # cards and chart surface
PANEL_2 = "#232323"     # raised controls, table header
BORDER = "#2c2c2c"
GRID = "#262626"
TEXT = "#efefef"
TEXT_2 = "#a3a3a3"
TEXT_3 = "#6e6e6e"
ACCENT = "#338ced"

# --- Meaning colours (always paired with +/- or an arrow) -----------------
UP = "#0aac23"
DOWN = "#eb6263"
WARN = "#fbb315"

# --- Categorical series (validated dark-mode order, adjacent pairs) ------
# Slot 1 is reserved for NVDA so it is the same colour on every chart.
SERIES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b"]
MAX_COMPARE = len(SERIES)

SESSION_SHADES = {
    "pre_market": "rgba(255, 255, 255, 0.035)",
    "after_hours": "rgba(51, 140, 237, 0.06)",
    "overnight": "rgba(152, 135, 239, 0.07)",
}

SESSION_LABELS = {"pre_market": "pre-market", "after_hours": "after-hours", "overnight": "overnight"}

FONT = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif'
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace'


def change_color(val: float | None) -> str:
    """Up/down colour for a signed number; neutral text for zero or NaN."""
    if val is None or val != val or val == 0:
        return TEXT
    return UP if val > 0 else DOWN


def base_layout(height: int, margin: dict[str, int] | None = None, **extra) -> dict:
    """Shared Plotly layout: quiet grid, readable axes, persistent zoom.

    ``uirevision`` is the key to zoom: Plotly keeps the user's zoom/pan as
    long as it stays the same between refreshes, so a 30-second data update
    no longer snaps the view back to the full range.
    """
    axis = {"gridcolor": GRID, "zeroline": False, "linecolor": BORDER,
            "tickfont": {"size": 11, "color": TEXT_2}, "showspikes": True,
            "spikecolor": TEXT_3, "spikethickness": 1, "spikedash": "dot", "spikemode": "across"}
    layout = {
        "paper_bgcolor": PANEL, "plot_bgcolor": PANEL, "height": height,
        "font": {"family": FONT, "color": TEXT, "size": 12},
        "margin": margin or {"l": 8, "r": 56, "t": 8, "b": 28},
        "xaxis": dict(axis), "yaxis": {**axis, "side": "right"},
        "hoverlabel": {"bgcolor": PANEL_2, "bordercolor": BORDER, "font": {"family": MONO, "size": 12, "color": TEXT}},
        "legend": {"orientation": "h", "x": 0, "y": 1.0, "yanchor": "bottom", "font": {"size": 11, "color": TEXT_2}, "bgcolor": "rgba(0,0,0,0)"},
        "hovermode": "x unified", "dragmode": "pan", "uirevision": "keep",
    }
    layout.update(extra)
    return layout


# Mode bar: zoom, pan, reset and a PNG snapshot only. Scroll wheel zooms.
GRAPH_CONFIG = {
    "scrollZoom": True,
    "displaylogo": False,
    "displayModeBar": "hover",
    "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d", "toggleSpikelines",
                               "hoverClosestCartesian", "hoverCompareCartesian"],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}
STATIC_CONFIG = {"displayModeBar": False, "scrollZoom": False}

CSS = f"""
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: {BG}; color: {TEXT}; font-family: {FONT}; font-size: 13px; }}
.shell {{ padding: 14px 18px 8px; max-width: 1880px; margin: 0 auto; }}
.num {{ font-family: {MONO}; font-variant-numeric: tabular-nums; }}
.panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; padding: 14px; min-width: 0; }}
.panel-title {{ font-size: 12px; font-weight: 600; color: {TEXT_2}; text-transform: uppercase; letter-spacing: .06em; margin-bottom: 10px; display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
.main-grid {{ display: grid; grid-template-columns: minmax(0, 1fr) 360px; gap: 14px; }}
.side {{ display: flex; flex-direction: column; gap: 14px; min-width: 0; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 14px; }}
.kpi {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; padding: 10px 12px; min-width: 0; }}
.kpi-label {{ font-size: 11px; color: {TEXT_2}; display: flex; justify-content: space-between; }}
.kpi-value {{ font-size: 19px; font-weight: 600; margin-top: 4px; font-family: {MONO}; }}
.kpi-sub {{ font-size: 11px; color: {TEXT_3}; margin-top: 2px; }}
.learn {{ color: {TEXT_3}; text-decoration: none; font-size: 11px; }}
.learn:hover {{ color: {ACCENT}; }}
.toolbar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; margin-bottom: 10px; }}
.tool-label {{ font-size: 11px; color: {TEXT_3}; margin-right: 6px; }}
.seg {{ display: inline-flex; background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 2px; }}
.seg label {{ padding: 4px 10px; border-radius: 6px; cursor: pointer; color: {TEXT_2}; font-size: 12px; user-select: none; }}
.seg input {{ display: none; }}
.seg label:has(input:checked) {{ background: {BG}; color: {TEXT}; box-shadow: 0 0 0 1px {BORDER}; }}
.chips label {{ display: inline-block; padding: 3px 9px; margin: 2px 4px 2px 0; border: 1px solid {BORDER}; border-radius: 999px; color: {TEXT_2}; font-size: 12px; cursor: pointer; user-select: none; }}
.chips input {{ display: none; }}
.chips label:has(input:checked) {{ border-color: {ACCENT}; color: {TEXT}; background: rgba(51,140,237,.12); }}
.tabs-bar {{ border-bottom: 1px solid {BORDER} !important; margin-bottom: 12px; }}
.tab {{ background: transparent !important; border: none !important; border-bottom: 2px solid transparent !important; color: {TEXT_2} !important; padding: 8px 14px !important; font-size: 13px; }}
.tab--selected {{ color: {TEXT} !important; border-bottom: 2px solid {ACCENT} !important; }}
.strip {{ display: flex; gap: 8px; overflow-x: auto; padding-bottom: 4px; margin-bottom: 14px; scrollbar-width: thin; }}
.tick {{ flex: 0 0 auto; background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 10px; cursor: pointer; min-width: 104px; color: {TEXT}; font: inherit; text-align: left; }}
.tick:hover {{ border-color: {TEXT_3}; }}
.tick.active {{ border-color: {ACCENT}; box-shadow: inset 0 0 0 1px {ACCENT}; }}
.profile {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px 16px; margin-top: 12px; padding-top: 12px; border-top: 1px solid {BORDER}; }}
.stat-label {{ font-size: 11px; color: {TEXT_3}; }}
.stat-value {{ font-size: 14px; margin-top: 2px; font-family: {MONO}; }}
.range-track {{ position: relative; height: 4px; background: {PANEL_2}; border-radius: 2px; margin-top: 8px; }}
.range-dot {{ position: absolute; top: -3px; width: 10px; height: 10px; border-radius: 50%; background: {TEXT}; transform: translateX(-50%); }}
.news-item {{ padding: 9px 2px; border-bottom: 1px solid {BORDER}; }}
.news-item a {{ color: {TEXT}; text-decoration: none; font-size: 13px; line-height: 1.35; }}
.news-item a:hover {{ color: {ACCENT}; }}
.chip {{ font-size: 10.5px; padding: 1px 6px; border-radius: 4px; background: {PANEL_2}; color: {TEXT_2}; margin-right: 4px; }}
:root {{ --Dash-Fill-Interactive-Strong: {ACCENT}; --Dash-Fill-Inverse-Strong: {PANEL_2}; --Dash-Text-Strong: {TEXT};
  --Dash-Text-Primary: {TEXT}; --Dash-Text-Weak: {TEXT_2}; --Dash-Text-Disabled: {TEXT_3}; --Dash-Stroke-Strong: {BORDER};
  --Dash-Stroke-Weak: {BORDER}; --Dash-Fill-Primary-Hover: rgba(255,255,255,.05); --Dash-Fill-Primary-Active: rgba(255,255,255,.08);
  --Dash-Fill-Interactive-Weak: rgba(255,255,255,.04); --Dash-Fill-Disabled: {PANEL}; }}
.ws {{ position: relative; }}
.ws-tools {{ position: absolute; right: 14px; top: 10px; z-index: 2; margin: 0; }}
.tab-container {{ display: flex !important; }}
.tab {{ flex: 0 0 auto !important; width: auto !important; }}
.dash-spreadsheet td, .dash-spreadsheet th {{ font-family: {MONO} !important; }}
.foot {{ margin-top: 12px; padding: 10px; font-size: 11px; color: {TEXT_3}; text-align: center; }}
::-webkit-scrollbar {{ width: 8px; height: 8px; }} ::-webkit-scrollbar-thumb {{ background: {BORDER}; border-radius: 4px; }}
@media (max-width: 1200px) {{ .main-grid {{ grid-template-columns: 1fr; }} .ws-tools {{ position: static; margin-bottom: 8px; }} }}
"""
