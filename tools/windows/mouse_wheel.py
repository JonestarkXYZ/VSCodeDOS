# Python: ../../environments/windows/venv/Scripts/python.exe
"""Adapta la rueda a RePag/AvPag en la ventana DOSBox lanzada por VSBOX."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import subprocess


class WheelSteps:
    """Acumula ruedas de alta resolucion; descarta restos cuando cambia el foco."""

    def __init__(self):
        self.pending = 0

    def feed(self, delta: int, active: bool) -> int:
        if not active:
            self.pending = 0
            return 0
        self.pending += delta
        steps = abs(self.pending) // 120
        if self.pending < 0:
            steps = -steps
        self.pending -= steps * 120
        return steps


def wheel_environment(executable):
    """SDL 1.2 windib acepta mensajes dirigidos; no cambiar SDL2 ni el entorno global."""
    folder = Path(executable).resolve().parent
    environment = dict(os.environ)
    if (folder / "SDL.dll").is_file() and not (folder / "SDL2.dll").is_file():
        environment["SDL_VIDEODRIVER"] = "windib"
    return environment


def configure_api():
    """Firmas explicitas: HWND, punteros y LRESULT conservan 64 bits en Windows."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int,
                                     wintypes.WPARAM, wintypes.LPARAM)
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, callback_type,
                                       wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HANDLE
    user32.CallNextHookEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                    wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = ctypes.c_ssize_t
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HANDLE]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.PeekMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                                  wintypes.UINT, wintypes.UINT, wintypes.UINT]
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = ctypes.c_ssize_t
    user32.MsgWaitForMultipleObjects.argtypes = [wintypes.DWORD, ctypes.c_void_p,
                                               wintypes.BOOL, wintypes.DWORD, wintypes.DWORD]
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    return user32, kernel32, callback_type


def window_belongs_to(user32, hwnd, process_id: int) -> bool:
    """No enviar entradas a otras ventanas, aunque haya varias sesiones DOSBox."""
    if not hwnd:
        return False
    owner = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
    return owner.value == process_id


def post_zoom_key(user32, hwnd, upwards: bool) -> bool:
    """Publica ambas transiciones solo al HWND objetivo, sin teclado global."""
    key, scan = (0x21, 0x49) if upwards else (0x22, 0x51)
    # Teclas extendidas RePag/AvPag: repeticion 1 y scan code de teclado PC.
    flags = 1 | (scan << 16) | (1 << 24)
    pressed = user32.PostMessageW(hwnd, 0x0100, key, flags)
    released = user32.PostMessageW(hwnd, 0x0101, key, flags | (3 << 30))
    return bool(pressed and released)


def forward_wheel(user32, process_id, wheel, point, delta):
    """Filtra por foco y posicion antes de convertir pasos en teclas dirigidas."""
    hwnd = user32.GetForegroundWindow()
    active = (window_belongs_to(user32, hwnd, process_id) and
              window_belongs_to(user32, user32.WindowFromPoint(point), process_id))
    steps = wheel.feed(delta, active)
    delivered = True
    for unused in range(abs(steps)):
        if not post_zoom_key(user32, hwnd, steps > 0):
            delivered = False
    return delivered


def run_with_wheel(command, *, cwd, stdout, stderr):
    """Mantiene el hook solo durante este proceso y propaga su codigo de salida."""
    class MouseEvent(ctypes.Structure):
        _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                    ("extraInfo", ctypes.c_size_t)]

    user32, kernel32, callback_type = configure_api()
    wheel = WheelSteps()
    process = subprocess.Popen(command, cwd=cwd, stdout=stdout, stderr=stderr,
                               env=wheel_environment(command[0]))
    hook = None
    delivery_failed = False

    @callback_type
    def on_mouse(code, message, pointer):
        nonlocal delivery_failed
        if code >= 0 and message == 0x020A:  # WM_MOUSEWHEEL, delta en palabra alta.
            event = ctypes.cast(pointer, ctypes.POINTER(MouseEvent)).contents
            delta = ctypes.c_short(event.mouseData >> 16).value
            if not forward_wheel(user32, process.pid, wheel, event.pt, delta):
                delivery_failed = True
        # No consumir la rueda: los drivers WheelAPI nativos tambien la necesitan.
        return user32.CallNextHookEx(hook, code, message, pointer)

    try:
        hook = user32.SetWindowsHookExW(14, on_mouse, kernel32.GetModuleHandleW(None), 0)
        if not hook:
            raise ctypes.WinError(ctypes.get_last_error())
        message = wintypes.MSG()
        while process.poll() is None:
            if not window_belongs_to(user32, user32.GetForegroundWindow(), process.pid):
                wheel.feed(0, False)
            while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 1):
                user32.TranslateMessage(ctypes.byref(message))
                user32.DispatchMessageW(ctypes.byref(message))
            # Bombeo de mensajes sin espera activa; el hook despierta esta espera.
            user32.MsgWaitForMultipleObjects(0, None, False, 50, 0x04FF)
        if delivery_failed:
            raise OSError("No se pudo entregar el zoom a la ventana DOSBox.")
        if process.returncode:
            raise subprocess.CalledProcessError(process.returncode, command)
    finally:
        if hook:
            user32.UnhookWindowsHookEx(hook)
        # Si fallo la instalacion o se interrumpio Python, cerrar solo nuestro hijo.
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
