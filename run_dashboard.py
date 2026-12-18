"""Start the LIVE market dashboard (prices, related stocks, news, options) in your browser.

Run it from this folder:   python run_dashboard.py   (add --help to see options)
It just starts `python -m dashboard` inside the technical/ folder.
"""

import os
import runpy
import sys
from pathlib import Path

TECH_DIR = Path(__file__).resolve().parent / "technical"
os.chdir(TECH_DIR)
sys.path.insert(0, str(TECH_DIR))
runpy.run_module("dashboard", run_name="__main__", alter_sys=True)
