"""DUSIB shelters, occupancy and rescue history. Kept so the original command still works; the code lives in pipeline/ (see pipeline/__main__.py)."""
import pathlib
import subprocess
import sys

if __name__ == "__main__":
    sys.exit(subprocess.call([sys.executable, "-m", "pipeline", "run", *sys.argv[1:]],
                             cwd=pathlib.Path(__file__).resolve().parents[1]))
