"""Start the Big Money Tracker (NSE) dashboard in your browser.

Run it from this folder:   python run_bigmoney.py   (add --help to see options)
It just starts `python -m bigmoney` inside the technical/ folder.
"""

import os
import runpy
import sys
from pathlib import Path

TECH_DIR = Path(__file__).resolve().parent / "technical"
os.chdir(TECH_DIR)
sys.path.insert(0, str(TECH_DIR))
runpy.run_module("bigmoney", run_name="__main__", alter_sys=True)
