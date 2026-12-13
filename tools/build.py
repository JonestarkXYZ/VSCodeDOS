# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Prepara una unidad C/C++ y la compila y ejecuta dentro de DOSBox."""
from __future__ import annotations

import argparse
import configparser
import os
from pathlib import Path
import shutil
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def prepare_config(root: Path) -> Path:
    """Conserva la preferencia anterior al sacar la configuración del toolchain."""
    folder = root / "config"
    folder.mkdir(exist_ok=True)
    preference = folder / "FULLSCR.CFG"
    if not preference.exists():
        legacy = root / "TURBOC3" / "FULLSCR.CFG"
        choice = legacy.read_text(encoding="ascii").strip() if legacy.is_file() else "1"
        preference.write_text((choice if choice in ("0", "1") else "1") + "\n", encoding="ascii")
    return preference


def load_settings(root: Path) -> dict:
    """INI extensible con valores predeterminados para un clon recién instalado."""
    parser = configparser.ConfigParser()
    parser.read(root / "config" / "settings.ini", encoding="utf-8")
    seconds = parser.getint("display", "countdown_seconds", fallback=5)
    if not 1 <= seconds <= 60:
        raise ValueError("countdown_seconds debe estar entre 1 y 60.")
    return {"selector_enabled": parser.getboolean("display", "selector_enabled", fallback=True),
            "countdown_seconds": seconds,
            "dosbox": parser.get("dosbox", "executable", fallback="").strip()}


def saved_screen(root: Path) -> bool:
    """Lee el formato DOS 1 completa / 0 ventana; no descarta valores inválidos."""
    choice = prepare_config(root).read_text(encoding="ascii").strip()
    if choice not in ("0", "1"):
        raise ValueError("config/FULLSCR.CFG debe contener 0 (ventana) o 1 (pantalla completa).")
    return choice == "1"


def run_dosbox(command: list[str]) -> None:
    """El cwd mantiene también los stdout.txt/stderr.txt internos de SDL en logs."""
    logs = PROJECT_ROOT / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / "stdout.txt").open("ab") as out, (logs / "stderr.txt").open("ab") as err:
        subprocess.run(command, cwd=logs, stdout=out, stderr=err, check=True)


def find_dosbox(explicit: str | None = None) -> str:
    """Busca DOSBox por argumento, variable DOSBOX, PATH o instalación habitual."""
    requested = explicit or os.environ.get("DOSBOX")
    if requested:
        found = shutil.which(requested)
        if found:
            return found
        raise FileNotFoundError(f"No existe DOSBox: {requested}")
    found = shutil.which("dosbox")
    if found:
        return found
    if os.name == "nt":
        for variable in ("ProgramFiles(x86)", "ProgramFiles"):
            base = Path(os.environ.get(variable, "C:/Program Files"))
            candidate = base / "DOSBox-0.74-3" / "DOSBox.exe"
            if candidate.is_file():
                return str(candidate)
    raise FileNotFoundError("No se encontró DOSBox. Usa --dosbox RUTA o la variable DOSBOX.")


def prepare_source(source: Path, root: Path = PROJECT_ROOT) -> Path:
    """Valida límites y prepara nombres 8.3 sin depender del directorio actual."""
    root = root.resolve()
    source = (root / source).resolve()
    if not source.is_relative_to(root):
        raise ValueError("El archivo debe estar dentro del proyecto.")
    if not source.is_file() or source.suffix.lower() not in (".c", ".cpp"):
        raise ValueError("Selecciona un archivo .c o .cpp existente.")
    for required in ("BIN/TCC.EXE", "LIB/GRAPHICS.LIB", "INCLUDE/GRAPHICS.H", "BGI"):
        if not (root / "TURBOC3" / required).exists():
            raise FileNotFoundError(f"Falta TURBOC3/{required}. Ejecuta setup_turboc3.py.")
    build = root / "TURBOC3" / "BUILD"
    build.mkdir(parents=True, exist_ok=True)
    (root / "logs").mkdir(exist_ok=True)
    # CRLF explícito para DOS incluso tras clonar el repositorio en Linux.
    batch = (root / "tools" / "RUN.BAT").read_text(encoding="ascii")
    (root / "TURBOC3" / "BIN" / "RUN.BAT").write_bytes(
        batch.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
    staged = build / ("ACTIVE" + source.suffix.upper())
    if source != staged:
        shutil.copy2(source, staged)
    (build / "RESULT.TXT").unlink(missing_ok=True)
    return staged


def build_command(executable: str, source: Path, staged: Path,
                  compile_only: bool, fullscreen: bool) -> list[str]:
    """Monta también la carpeta fuente para resolver sus headers locales."""
    command = [executable]
    if os.name == "nt":
        command.append("-noconsole")
    if fullscreen:
        command.append("-fullscreen")
    commands = [f'mount c "{PROJECT_ROOT}"', f'mount d "{source.parent}"',
                "c:", "cd TURBOC3\\BIN",
                f"RUN.BAT TURBOC3\\BUILD ACTIVE {staged.suffix}" +
                (" CHECK" if compile_only else "")]
    for value in commands:
        command.extend(["-c", value])
    return command


def selector_command(executable: str, compile_selector: bool, countdown: int = 5) -> list[str]:
    """Abre una sesión auxiliar DOS, separada de la compilación del usuario."""
    command = [executable]
    if os.name == "nt":
        command.append("-noconsole")
    commands = [f'mount c "{PROJECT_ROOT}"', "c:"]
    if compile_selector:
        commands.extend([
            "cd TURBOC3\\BIN",
            "TCC.EXE -IC:\\TURBOC3\\INCLUDE -LC:\\TURBOC3\\LIB "
            "-nC:\\TURBOC3\\BUILD C:\\projects\\FSSELECT\\FSSEL.C "
            "> C:\\logs\\FSSEL.TXT"])
    else:
        commands.append(f"C:\\TURBOC3\\BUILD\\FSSEL.EXE {countdown}")
    for value in commands + ["exit"]:
        command.extend(["-c", value])
    return command


def ensure_selector(executable: str) -> Path:
    """Reutiliza FSSEL.EXE; lo genera solo si falta o cambió su fuente."""
    source = PROJECT_ROOT / "projects" / "FSSELECT" / "FSSEL.C"
    selector = PROJECT_ROOT / "TURBOC3" / "BUILD" / "FSSEL.EXE"
    stale = (source.is_file() and selector.is_file()
             and source.stat().st_mtime_ns > selector.stat().st_mtime_ns)
    if not selector.is_file() or stale:
        if not source.is_file():
            raise FileNotFoundError(f"Falta el selector y su fuente: {source}")
        selector.parent.mkdir(parents=True, exist_ok=True)
        (PROJECT_ROOT / "logs").mkdir(exist_ok=True)
        selector.unlink(missing_ok=True)
        print("DOSBox: preparando el ejecutable del selector de pantalla", flush=True)
        run_dosbox(selector_command(executable, True))
        if not selector.is_file():
            raise RuntimeError("No se pudo compilar FSSEL. Revisa logs/FSSEL.TXT.")
    return selector


def select_screen(executable: str, countdown: int = 5) -> bool:
    """Espera confirmación o cuenta regresiva y lee 1 completa / 0 ventana."""
    ensure_selector(executable)
    marker = PROJECT_ROOT / "TURBOC3" / "BUILD" / "FSSEL.OK"
    prepare_config(PROJECT_ROOT)
    marker.unlink(missing_ok=True)
    print("DOSBox: elige un modo o espera para usar el último guardado", flush=True)
    run_dosbox(selector_command(executable, False, countdown))
    if not marker.is_file() or marker.read_text(encoding="ascii").strip() != "OK":
        raise RuntimeError("Selección cancelada: no se confirmó un modo de pantalla.")
    return saved_screen(PROJECT_ROOT)


def main() -> int:
    """Comprueba el resultado de Turbo C: DOSBox no propaga su error de salida."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Archivo .c/.cpp del proyecto.")
    parser.add_argument("--dosbox", help="Ruta al ejecutable DOSBox.")
    screen = parser.add_mutually_exclusive_group()
    screen.add_argument("--fullscreen", action="store_true", help="Pantalla completa sin selector.")
    screen.add_argument("--windowed", action="store_true", help="Ventana sin selector.")
    parser.add_argument("--compile-only", action="store_true", help="Compilar sin ejecutar.")
    parser.add_argument("--prepare-only", action="store_true", help="Preparar sin abrir DOSBox.")
    args = parser.parse_args()
    try:
        settings = load_settings(PROJECT_ROOT)
        prepare_config(PROJECT_ROOT)
        requested = args.dosbox or os.environ.get("DOSBOX") or settings["dosbox"] or None
        executable = None if args.prepare_only else find_dosbox(requested)
        staged = prepare_source(args.source)
        if args.prepare_only:
            print(f"Preparado: {staged}")
            return 0
        source = (PROJECT_ROOT / args.source).resolve()
        fullscreen = args.fullscreen
        # La opción explícita prevalece; sin selector se reutiliza el modo guardado.
        if not (args.compile_only or args.fullscreen or args.windowed):
            fullscreen = (select_screen(executable, settings["countdown_seconds"])
                          if settings["selector_enabled"] else saved_screen(PROJECT_ROOT))
        command = build_command(executable, source, staged, args.compile_only, fullscreen)
        print(f"DOSBox: {source}", flush=True)
        run_dosbox(command)
        result = PROJECT_ROOT / "TURBOC3" / "BUILD" / "RESULT.TXT"
        output = PROJECT_ROOT / "logs" / "OUTPUT.TXT"
        print(f"Log: {output}")
        if not result.is_file() or result.read_text(encoding="ascii").strip() != "OK":
            if output.is_file():
                print(output.read_text(encoding="cp437", errors="replace"))
            raise RuntimeError("No se completó la compilación. Revisa el log.")
    except (OSError, ValueError, RuntimeError, configparser.Error, subprocess.CalledProcessError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
