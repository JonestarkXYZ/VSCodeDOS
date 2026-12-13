# Python: Windows=../../environments/windows/venv/Scripts/python.exe | Linux=../../environments/linux/venv/bin/python
"""Entrada de windows; delega en la implementación compartida."""
import runpy
from pathlib import Path

# Ejecutar por ruta evita depender del directorio actual o instalar paquetes.
if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parents[1] / "setup_turboc3.py"), run_name="__main__")
