"""Keep the original source-checkout CLI and import path available."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lysimeter_analysis.run_analysis import main, run_analysis  # noqa: E402, F401

if __name__ == "__main__":
    main()
