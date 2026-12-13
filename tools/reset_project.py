# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Vista previa o eliminación de no versionados, incluidos los ignorados."""
import argparse
from pathlib import Path
import subprocess
import sys


def main() -> int:
    """Usa el índice Git para preservar archivos versionados y repos anidados."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Borrar los archivos no versionados.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    try:
        resolved = subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"], text=True).strip()
        if Path(resolved).resolve() != root:
            raise ValueError("La raíz del script no coincide con la del repositorio.")
        # Evita que el script recién creado se borre a sí mismo antes de git add.
        if args.apply:
            subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch",
                            "tools/reset_project.py"], check=True, stdout=subprocess.DEVNULL)
        print(f"Repositorio: {root}", flush=True)
        print("Se borrarán ignorados y archivos nuevos sin git add." if args.apply else
              "Vista previa; usa --apply para borrar.", flush=True)
        # Un solo -f conserva repositorios anidados; no restaura cambios versionados.
        return subprocess.run(["git", "-C", str(root), "clean",
                               "-fdx" if args.apply else "-ndx", "--", "."]).returncode
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
