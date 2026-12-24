"""Start the LIVE Cipla (NSE) market dashboard in your browser.

Run it from this folder:   python run_cipla_dashboard.py   (add --help to see options)
It just starts `python -m cipla_dashboard` inside the technical/ folder.
"""

import os
import runpy
import sys
from pathlib import Path

TECH_DIR = Path(__file__).resolve().parent / "technical"
os.chdir(TECH_DIR)
sys.path.insert(0, str(TECH_DIR))
runpy.run_module("cipla_dashboard", run_name="__main__", alter_sys=True)
