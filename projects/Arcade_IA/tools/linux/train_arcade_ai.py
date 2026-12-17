# Python: ../../../../environments/linux/venv/bin/python
"""Entrada Linux al entrenador numerico compartido, sin DOSBox ni ventanas."""
from pathlib import Path
import runpy

if __name__ == '__main__':
    native=runpy.run_path(str(Path(__file__).resolve().parents[1]/'ai/train.py'))
    raise SystemExit(native['main']())
