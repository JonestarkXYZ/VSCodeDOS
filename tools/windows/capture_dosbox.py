"""Ejecuta un EXE DOS ya compilado y guarda PNG de su ventana o capturas nativas."""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import struct
import time
import zlib

ROOT = Path(__file__).resolve().parents[2]


def load_builder():
    """Reutiliza la localizacion de DOSBox sin cambiar el build ni su selector."""
    spec = importlib.util.spec_from_file_location("vsbox_build", ROOT / "tools/build.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def valid_png(path):
    """Descarta tambien los archivos vacios producidos durante cambios de modo."""
    header = path.read_bytes()[:24]
    return (len(header) == 24 and header[:8] == b"\x89PNG\r\n\x1a\n" and
            header[12:16] == b"IHDR" and all(struct.unpack(">II", header[16:24])))


def window_for_process(user32, process_id):
    """Busca exclusivamente la ventana visible del proceso que acabamos de abrir."""
    windows = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @callback_type
    def visit(hwnd, unused):
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == process_id and user32.IsWindowVisible(hwnd):
            windows.append(hwnd)
        return True

    user32.EnumWindows(visit, 0)
    if len(windows) != 1:
        raise RuntimeError(f"Se esperaba una ventana DOSBox; se encontraron {len(windows)}.")
    return windows[0]


def screenshot_key(user32, hwnd):
    """Envia Ctrl+F5 solo mientras nuestra ventana mantiene el foco."""
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("DOSBox perdio el foco; se detiene la captura para no enviar teclas a otra app.")
    # No interferir con modificadores que el usuario este manteniendo pulsados.
    if any(user32.GetAsyncKeyState(key) & 0x8000 for key in (0x10, 0x11, 0x12)):
        raise RuntimeError("Hay un modificador pulsado; sueltalo y repite la captura.")
    user32.keybd_event(0x11, 0, 0, 0)
    try:
        user32.keybd_event(0x74, 0, 0, 0)
        time.sleep(0.025)
        user32.keybd_event(0x74, 0, 2, 0)
    finally:
        user32.keybd_event(0x11, 0, 2, 0)


def capture_window(user32, hwnd, destination):
    """PrintWindow copia solo el cliente de DOSBox; PNG se codifica con stdlib."""
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        raise ctypes.WinError(ctypes.get_last_error())
    width, height = rect.right, rect.bottom
    if width <= 0 or height <= 0:
        raise RuntimeError("DOSBox no tiene un area cliente capturable.")
    gdi = ctypes.WinDLL("gdi32", use_last_error=True)
    for name in ("CreateCompatibleDC", "CreateCompatibleBitmap", "SelectObject"):
        getattr(gdi, name).restype = wintypes.HANDLE
    gdi.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi.SelectObject.argtypes = [wintypes.HDC, wintypes.HANDLE]
    gdi.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi.DeleteDC.argtypes = [wintypes.HDC]
    gdi.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT,
                             wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
    source = user32.GetDC(hwnd)
    target = gdi.CreateCompatibleDC(source)
    bitmap = gdi.CreateCompatibleBitmap(source, width, height)
    previous = gdi.SelectObject(target, bitmap)
    try:
        if not user32.PrintWindow(hwnd, target, 1):
            raise RuntimeError("PrintWindow fallo; usa --method native o comprueba DOSBox.")
        gdi.SelectObject(target, previous)
        # DIB de arriba abajo y 32 bits: cada fila esta alineada naturalmente.
        header = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, width, -height,
                                                        1, 32, 0, 0, 0, 0, 0, 0))
        pixels = ctypes.create_string_buffer(width * height * 4)
        if gdi.GetDIBits(target, bitmap, 0, height, pixels, header, 0) != height:
            raise RuntimeError("No se pudo leer el bitmap de DOSBox.")
        raw = pixels.raw
        rows = bytearray()
        for row in range(height):
            bgra = raw[row * width * 4:(row + 1) * width * 4]
            rgb = bytearray(width * 3)
            rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
            rows.extend(b"\0")
            rows.extend(rgb)

        def chunk(kind, data):
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

        destination.write_bytes(b"\x89PNG\r\n\x1a\n" +
                                chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
                                chunk(b"IDAT", zlib.compress(rows, 3)) + chunk(b"IEND", b""))
        return width, height
    finally:
        gdi.SelectObject(target, previous)
        gdi.DeleteObject(bitmap)
        gdi.DeleteDC(target)
        user32.ReleaseDC(hwnd, source)


def main():
    """No compila: permite guardar antes/despues usando el mismo ejecutable validado."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, default=ROOT / "logs/build/ACTIVE.EXE")
    parser.add_argument("--dosbox", help="Ruta opcional al ejecutable DOSBox.")
    parser.add_argument("--label", default="color", help="Nombre corto de esta sesion.")
    parser.add_argument("--count", type=int, default=32)
    parser.add_argument("--interval", type=float, default=0.25, help="Segundos entre capturas.")
    parser.add_argument("--startup-delay", type=float, default=3.0)
    parser.add_argument("--method", choices=("window", "native"), default="native")
    parser.add_argument("--verify", action="store_true", help="Pasa --verify al programa DOS.")
    parser.add_argument("--cycles", type=int, default=30000, help="Ciclos fijos de DOSBox para comparar cargas.")
    parser.add_argument("--machine", choices=("vgaonly", "svga_s3"), help="Perfil VGA; por defecto usa settings.ini.")
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("Esta herramienta de teclado requiere Windows.")
    if not 1 <= args.count <= 1000 or not math.isfinite(args.interval) or args.interval < 0.05:
        parser.error("count debe estar entre 1 y 1000 e interval debe ser finito y >= 0.05.")
    if not math.isfinite(args.startup_delay) or args.startup_delay < 0:
        parser.error("startup-delay debe ser finito y >= 0.")
    if not 1000 <= args.cycles <= 1000000:
        parser.error("cycles debe estar entre 1000 y 1000000.")
    if not args.label or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-" for char in args.label):
        parser.error("label admite solo letras ASCII, numeros, guion y guion bajo.")
    executable = args.exe.resolve()
    if not executable.is_file() or executable.suffix.lower() != ".exe":
        parser.error("exe debe ser un ejecutable DOS existente.")
    if len(executable.stem) > 8 or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-~" for char in executable.stem):
        parser.error("El EXE debe tener un nombre DOS 8.3, como ACTIVE.EXE.")
    builder = load_builder()
    settings = builder.load_settings(ROOT)
    machine = args.machine or settings["machine"]
    dosbox = builder.find_dosbox(args.dosbox or settings["dosbox"] or None)
    folder = ROOT / "logs/captures" / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + "-" + args.label)
    folder.mkdir(parents=True)
    config = folder / "dosbox.conf"
    config.write_text(
        "[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n"
        f"[dosbox]\nmachine={machine}\ncaptures={folder}\n"
        f"[cpu]\ncycles=fixed {args.cycles}\n[render]\nframeskip=0\n", encoding="utf-8")
    command = [dosbox, "-noconsole", "-conf", str(config)]
    # Montaje E: permite lanzar incluso un EXE externo con nombre DOS 8.3.
    for value in (f'mount c "{ROOT}"', f'mount e "{executable.parent}"', "c:",
                  "cd TURBOC3", f"E:\\{executable.name}" + (" --verify" if args.verify else ""), "exit"):
        command.extend(["-c", value])
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    user32.GetAsyncKeyState.restype = ctypes.c_short
    process = None
    requested = []
    failure = None
    print(f"Capturas: {folder}", flush=True)
    try:
        with (folder / "host-stdout.log").open("wb") as out, (folder / "host-stderr.log").open("wb") as err:
            process = subprocess.Popen(command, cwd=folder, stdout=out, stderr=err)
        time.sleep(args.startup_delay)
        if process.poll() is not None:
            raise RuntimeError("DOSBox termino antes de iniciar las capturas.")
        hwnd = window_for_process(user32, process.pid)
        if args.method == "native":
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.15)
        start = time.perf_counter()
        for index in range(args.count):
            if process.poll() is not None:
                break
            sample = {"index": index, "seconds": round(time.perf_counter() - start, 4)}
            if args.method == "native":
                screenshot_key(user32, hwnd)
            else:
                sample["size"] = capture_window(user32, hwnd, folder / f"frame_{index:04d}.png")
            requested.append(sample)
            time.sleep(args.interval)
        # El programa conserva su salida normal; no se cierra DOSBox a la fuerza.
        process.wait(timeout=120)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        failure = str(exc)
        print(f"Error: {failure}", flush=True)
    finally:
        files = sorted(path.name for path in folder.glob("*.png") if valid_png(path))
        manifest = {"exe": str(executable), "dosbox": dosbox, "cycles": args.cycles,
                    "frameskip": 0, "machine": machine, "method": args.method, "startup_delay": args.startup_delay,
                    "interval": args.interval, "requested": requested, "png": files,
                    "error": failure, "exit_code": process.poll() if process else None}
        (folder / "sequence.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"PNG guardados: {len(files)}", flush=True)
    return 1 if failure or not files or len(files) != len(requested) or manifest["exit_code"] != 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
