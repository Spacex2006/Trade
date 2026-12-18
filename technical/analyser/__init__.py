"""Visual market analyser: charts, summary tables and HTML reporting."""

from analyser.report import generate_report
from analyser.summary import CHART_EXPLANATIONS, build_summary_table

__all__ = ["generate_report", "build_summary_table", "CHART_EXPLANATIONS"]
