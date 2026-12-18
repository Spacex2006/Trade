"""Build the market analysis report and open it in your browser.

Run it from this folder:   python run_analyser.py   (add --help to see options)
It just starts `python -m analyser` inside the technical/ folder.
"""

import os
import runpy
import sys
from pathlib import Path

TECH_DIR = Path(__file__).resolve().parent / "technical"
os.chdir(TECH_DIR)
sys.path.insert(0, str(TECH_DIR))
runpy.run_module("analyser", run_name="__main__", alter_sys=True)
