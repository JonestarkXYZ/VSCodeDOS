# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Prepara una unidad C/C++ y la compila y ejecuta dentro de DOSBox."""
from __future__ import annotations

import argparse
import configparser
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCADE_ROOT = PROJECT_ROOT / "projects/Arcade_IA"
DOSBOX_MACHINES = ("hercules", "cga", "tandy", "pcjr", "ega", "vgaonly", "svga_s3",
                   "svga_et3000", "svga_et4000", "svga_paradise", "vesa_nolfb", "vesa_oldvbe")


def uses_polygons(source: Path) -> bool:
    """El include optativo activa el modulo, con nombres DOS 8.3 estables."""
    return source.is_file() and bool(re.search(
        r'^\s*#\s*include\s*[<"]PPOLY\.H[>"]',
        source.read_text(encoding="utf-8", errors="replace"), re.MULTILINE | re.IGNORECASE))


def uses_sound(source: Path) -> bool:
    """El driver es optativo; los programas existentes conservan su perfil de audio."""
    return source.is_file() and bool(re.search(
        r'^\s*#\s*include\s*[<"]SBDMA\.H[>"]',
        source.read_text(encoding="utf-8", errors="replace"), re.MULTILINE | re.IGNORECASE))


def prepare_audio(source: Path, root: Path, build: Path) -> None:
    """Prepara el header y, si se declara, compila el banco antes de abrir DOSBox."""
    if not uses_sound(source):
        return
    shutil.copy2(root / "src/sb_dma.h", build / "SBDMA.H")
    match = re.search(r'^\s*#\s*define\s+VSBOX_SOUND_BANK\s+"([^"\r\n]+)"',
                      source.read_text(encoding="utf-8"), re.MULTILINE)
    if match:
        recipe = (source.parent / match[1]).resolve()
        if not recipe.is_relative_to(root) or not recipe.is_file():
            raise ValueError("VSBOX_SOUND_BANK debe apuntar a una receta existente dentro del proyecto.")
        compiler = runpy.run_path(str(root / "tools/audio_compile.py"))
        changed = compiler["compile_bank"](recipe, build / "AUDIO")
        print(f"Audio: {len(changed)} WAV generados; los demas se reutilizan.", flush=True)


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
    machine = parser.get("dosbox", "machine", fallback="vgaonly").strip().lower()
    if machine not in DOSBOX_MACHINES:
        raise ValueError("Perfil DOSBox no reconocido en dosbox.machine: " + machine)
    cycles = parser.getint("dosbox", "cycles", fallback=30000)
    if not 1000 <= cycles <= 1000000:
        raise ValueError("dosbox.cycles debe estar entre 1000 y 1000000.")
    return {"selector_enabled": parser.getboolean("display", "selector_enabled", fallback=True),
            "countdown_seconds": seconds,
            "dosbox": parser.get("dosbox", "executable", fallback="").strip(),
            "machine": machine, "cycles": cycles}


def saved_screen(root: Path) -> bool:
    """Lee el formato DOS 1 completa / 0 ventana; no descarta valores inválidos."""
    choice = prepare_config(root).read_text(encoding="ascii").strip()
    if choice not in ("0", "1"):
        raise ValueError("config/FULLSCR.CFG debe contener 0 (ventana) o 1 (pantalla completa).")
    return choice == "1"


def uses_wheel_keys(source: Path) -> bool:
    """El adaptador es optativo por fuente, nunca se activa en el selector."""
    return source.is_file() and bool(re.search(
        r'^\s*#\s*define\s+VSBOX_MOUSE_WHEEL_KEYS\s+1\b',
        source.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))


def uses_training_lock(source: Path) -> bool:
    """Marca explicita: la recuperacion no afecta a otros ejemplos del proyecto."""
    return source.is_file() and bool(re.search(
        r'^\s*#\s*define\s+VSBOX_TRAINING_LOCK\s+1\b',
        source.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))


def uses_medium_model(source: Path) -> bool:
    """Turbo C medium amplía el código sin cambiar el modelo near de los datos."""
    return source.is_file() and bool(re.search(
        r'^\s*#\s*define\s+VSBOX_MEDIUM_MODEL\s+1\b',
        source.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))


def dosbox_processes_active() -> bool:
    """Cualquier DOSBox impide recuperar: tambien puede ser un entrenador visual.

    No inferir ausencia de procesos por un fallo de consulta ni por JOB.JSON viejo.
    Solo se devuelve el numero de procesos, sin exponer lineas de comandos.
    """
    command = "@(Get-CimInstance Win32_Process -Filter \"Name LIKE 'DOSBox%'\").Count"
    try:
        result = subprocess.run(['powershell','-NoProfile','-NonInteractive','-Command',
                                 "$ErrorActionPreference='Stop'; " + command],
                                capture_output=True,text=True,check=True,timeout=10)
        return int(result.stdout.strip()) > 0
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        raise RuntimeError('No se pudo comprobar DOSBox; el bloqueo se conserva.') from error


def recover_training_lock(root: Path | None = None) -> bool:
    """Solo para el host Windows, antes de abrir DOSBox; nunca toca el modelo.

    Una identidad/fecha distinta indica que otro proceso recreo el bloqueo
    durante la consulta. En ese caso se conserva aunque el proceso no figurase.
    """
    lock = (root or ARCADE_ROOT)/'logs/ai/NAVIA.LCK'
    try:
        before = lock.stat()
    except FileNotFoundError:
        return True
    if dosbox_processes_active():
        return False
    try:
        after = lock.stat()
        if (before.st_ino,before.st_mtime_ns,before.st_ctime_ns,before.st_size) != (
                after.st_ino,after.st_mtime_ns,after.st_ctime_ns,after.st_size):
            return False
        lock.unlink()
    except FileNotFoundError:
        pass
    return True


def run_dosbox(command: list[str], *, wheel_keys: bool = False, live_training: bool = False) -> None:
    """Captura streams en LOG; el cwd conserva tambien los TXT internos de SDL."""
    logs = PROJECT_ROOT / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / "stdout.log").open("ab") as out, (logs / "stderr.log").open("ab") as err:
        if live_training and os.name == "nt":
            adapter = runpy.run_path(str(ARCADE_ROOT / "tools/windows/live_arcade.py"))
            adapter["run_with_live"](command, root=ARCADE_ROOT,
                                     executable=logs / "build/ACTIVE.EXE",
                                     cwd=logs, stdout=out, stderr=err)
        elif wheel_keys and os.name == "nt":
            adapter = runpy.run_path(str(PROJECT_ROOT / "tools/windows/mouse_wheel.py"))
            adapter["run_with_wheel"](command, cwd=logs, stdout=out, stderr=err)
        else:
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
    # Invalidar primero el resultado anterior, tambien si falla la receta de audio.
    (build / "RESULT.DAT").unlink(missing_ok=True)
    prepare_audio(source, root, build)
    (root / "logs").mkdir(exist_ok=True)
    # CRLF explícito para DOS incluso tras clonar el repositorio en Linux.
    batch = (root / "tools" / "RUN.BAT").read_text(encoding="ascii")
    (root / "TURBOC3" / "BIN" / "RUN.BAT").write_bytes(
        batch.replace("\r\n", "\n").replace("\n", "\r\n").encode("ascii"))
    staged = build / ("ACTIVE" + source.suffix.upper())
    if source != staged:
        shutil.copy2(source, staged)
    if uses_polygons(source):
        for filename, alias in (("paint_polygons.c", "PPOLY.C"), ("paint_polygons.h", "PPOLY.H")):
            shutil.copy2(root / "src" / filename, build / alias)
    return staged


def build_command(executable: str, source: Path, staged: Path,
                  compile_only: bool, fullscreen: bool, machine: str = "vgaonly",
                  cycles: int = 30000) -> list[str]:
    """Monta también la carpeta fuente para resolver sus headers locales."""
    command = [executable, "-machine", machine]
    if os.name == "nt":
        command.append("-noconsole")
    if fullscreen:
        # DirectDraw escala en Windows sin depender de un contexto OpenGL.
        if os.name == "nt": command.extend(["-conf", str(PROJECT_ROOT / "config/fullscreen.conf")])
        command.append("-fullscreen")
    extra = uses_polygons(staged)
    mode = " CHECK" if compile_only else (" RUN" if extra else "")
    module = " BUILD\\PPOLY.C" if extra else ""
    # CONFIG es una orden interna documentada de DOSBox 0.74-3; no cambia AppData.
    commands = [f'config -set "cpu cycles={cycles}"',
                f'mount c "{PROJECT_ROOT}"', f'mount d "{source.parent}"',
                "c:", "cd TURBOC3\\BIN",
                "set VSBOX_CFLAGS=" + ("-mm" if uses_medium_model(staged) else ""),
                # Un solo -c: DOSBox clasico trunca arranques con demasiadas ordenes.
                "set VSBOX_SB16=" + ("1" if uses_sound(staged) and not compile_only else ""),
                f"RUN.BAT TURBOC3\\BUILD ACTIVE {staged.suffix}" +
                mode + module]
    # A: mantiene modelos y estado dentro del juego sin usar nombres DOS largos.
    if ARCADE_ROOT.is_dir():
        commands.insert(1, f'mount a "{ARCADE_ROOT}"')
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
            "> C:\\logs\\FSSEL.LOG"])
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
            raise RuntimeError("No se pudo compilar FSSEL. Revisa logs/FSSEL.LOG.")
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
    training = parser.add_mutually_exclusive_group()
    training.add_argument("--native", action="store_true", help="Entrenar NAVIA con Python, sin interfaz DOS.")
    training.add_argument("--legacy", action="store_true", help="Abrir el entrenador visual DOS historico de NAVIA.")
    training.add_argument("--native-v9", action="store_true", help="Entrenador numerico v9 anterior, aislado de L/v11.")
    training.add_argument("--native-v12", action="store_true", help="Conservar M/v12 y sus sensores originales.")
    training.add_argument("--native-v11", action="store_true", help="Conservar L/v11; el habitual N/v13 usa siete rayos y movimiento horizontal.")
    args = parser.parse_args()
    try:
        source = (PROJECT_ROOT / args.source).resolve()
        if (source.is_relative_to(PROJECT_ROOT) and source.is_file() and source.suffix.lower() in ('.c','.cpp') and
            not args.legacy and not (args.compile_only or args.prepare_only) and
            re.search(r'^\s*#\s*define\s+VSBOX_NATIVE_TRAINING\s+1\b',
                      source.read_text(encoding='utf-8'),re.MULTILINE)):
            # El entrenamiento nativo no necesita Turbo C, selector ni DOSBox.
            native = runpy.run_path(str(ARCADE_ROOT/'tools/ai/train.py'))
            return native['main'](['--native-v9'] if args.native_v9 else ['--native-v11'] if args.native_v11 else ['--native-v12'] if args.native_v12 else [])
        settings = load_settings(PROJECT_ROOT)
        prepare_config(PROJECT_ROOT)
        requested = args.dosbox or os.environ.get("DOSBOX") or settings["dosbox"] or None
        executable = None if args.prepare_only else find_dosbox(requested)
        source = (PROJECT_ROOT / args.source).resolve()
        if os.name == "nt" and not args.prepare_only and uses_training_lock(source):
            # Los alias de TCC se comparten solo durante la compilacion; cada
            # ventana ejecuta despues su copia y tiene sesion/observador propios.
            adapter = runpy.run_path(str(ARCADE_ROOT / "tools/windows/live_arcade.py"))
            return adapter["run_navia_build"](globals(),args,settings,executable)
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
        live_training = not args.compile_only and os.name == "nt" and uses_training_lock(staged)
        # NAVIA necesita CPU para el gradiente; no cambiar los ciclos del arcade humano.
        cycles = max(settings["cycles"],100000) if live_training else settings["cycles"]
        command = build_command(executable, source, staged, args.compile_only, fullscreen,
                                settings["machine"], cycles)
        print(f"DOSBox: {source}", flush=True)
        if live_training:
            recover_training_lock()
            run_dosbox(command, live_training=True)
        elif not args.compile_only and os.name == "nt" and uses_wheel_keys(staged):
            run_dosbox(command, wheel_keys=True)
        else:
            run_dosbox(command)
        result = PROJECT_ROOT / "TURBOC3" / "BUILD" / "RESULT.DAT"
        output = PROJECT_ROOT / "logs" / "OUTPUT.LOG"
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
