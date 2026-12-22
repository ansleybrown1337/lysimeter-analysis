"""Command-line launcher for the optional Streamlit interface."""

from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys


def main():
    if find_spec("streamlit") is None:
        raise SystemExit('Install the app with python -m pip install "lysimeter-analysis[app]"')
    script = Path(__file__).with_name("lysimeter_app.py")
    return subprocess.call([sys.executable, "-m", "streamlit", "run", str(script), *sys.argv[1:]])
