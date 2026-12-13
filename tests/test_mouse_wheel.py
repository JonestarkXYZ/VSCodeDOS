"""Regresiones del adaptador optativo de rueda, sin entradas al escritorio."""
import ctypes
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


def load_module(relative):
    """Importa codigo real por ruta sin depender del directorio de trabajo."""
    spec = importlib.util.spec_from_file_location(Path(relative).stem, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wheel = load_module("tools/windows/mouse_wheel.py")
builder = load_module("tools/build.py")


class MouseWheelTests(unittest.TestCase):
    def test_windib_only_for_sdl1_and_only_in_child_environment(self):
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "DOSBox.exe"
            with patch.dict(wheel.os.environ, {"SDL_VIDEODRIVER": "original"}):
                self.assertEqual(wheel.wheel_environment(executable)["SDL_VIDEODRIVER"], "original")
                (executable.parent / "SDL.dll").touch()
                self.assertEqual(wheel.wheel_environment(executable)["SDL_VIDEODRIVER"], "windib")
                self.assertEqual(wheel.os.environ["SDL_VIDEODRIVER"], "original")
                (executable.parent / "SDL2.dll").touch()
                self.assertEqual(wheel.wheel_environment(executable)["SDL_VIDEODRIVER"], "original")

    def test_high_resolution_deltas_and_focus_loss(self):
        # Los parciales deben acumularse con signo y no pasar a otra ventana.
        steps = wheel.WheelSteps()
        self.assertEqual(steps.feed(60, True), 0)
        self.assertEqual(steps.feed(60, True), 1)
        self.assertEqual(steps.feed(-300, True), -2)
        self.assertEqual(steps.pending, -60)
        self.assertEqual(steps.feed(0, False), 0)
        self.assertEqual(steps.feed(-60, True), 0)
        self.assertEqual(steps.feed(60, True), 0)
        self.assertEqual(steps.pending, 0)

    def test_window_filter_and_targeted_key_transitions(self):
        user32 = Mock()

        def owner(hwnd, pointer):
            ctypes.cast(pointer, ctypes.POINTER(wheel.wintypes.DWORD)).contents.value = 42

        user32.GetWindowThreadProcessId.side_effect = owner
        self.assertFalse(wheel.window_belongs_to(user32, None, 42))
        self.assertTrue(wheel.window_belongs_to(user32, 123, 42))
        self.assertFalse(wheel.window_belongs_to(user32, 123, 99))
        user32.PostMessageW.return_value = 1
        self.assertTrue(wheel.post_zoom_key(user32, 123, True))
        calls = user32.PostMessageW.call_args_list
        self.assertEqual([call.args[:3] for call in calls],
                         [(123, 0x100, 0x21), (123, 0x101, 0x21)])
        self.assertEqual(calls[0].args[3], 1 | (0x49 << 16) | (1 << 24))
        self.assertEqual(calls[1].args[3], calls[0].args[3] | (3 << 30))
        user32.PostMessageW.reset_mock()
        wheel.post_zoom_key(user32, 123, False)
        self.assertEqual(user32.PostMessageW.call_args_list[0].args[2], 0x22)
        user32.PostMessageW.return_value = 0
        self.assertFalse(wheel.post_zoom_key(user32, 123, False))

    def test_forwarding_requires_both_focus_and_pointer_in_child(self):
        user32 = Mock()
        user32.GetForegroundWindow.return_value = 123
        user32.WindowFromPoint.return_value = 123
        user32.PostMessageW.return_value = 1

        def owner(hwnd, pointer):
            ctypes.cast(pointer, ctypes.POINTER(wheel.wintypes.DWORD)).contents.value = (
                42 if hwnd == 123 else 99)

        user32.GetWindowThreadProcessId.side_effect = owner
        steps = wheel.WheelSteps()
        point = wheel.wintypes.POINT(10, 20)
        self.assertTrue(wheel.forward_wheel(user32, 42, steps, point, 120))
        self.assertEqual(user32.PostMessageW.call_count, 2)
        self.assertEqual(user32.PostMessageW.call_args_list[0].args[2], 0x21)
        user32.PostMessageW.reset_mock()
        user32.WindowFromPoint.return_value = 456
        self.assertTrue(wheel.forward_wheel(user32, 42, steps, point, -120))
        user32.PostMessageW.assert_not_called()
        user32.WindowFromPoint.return_value = 123
        user32.GetForegroundWindow.return_value = 456
        self.assertTrue(wheel.forward_wheel(user32, 42, steps, point, 120))
        user32.PostMessageW.assert_not_called()

    def test_build_bridge_requires_explicit_source_marker(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "demo.cpp"
            source.write_text("int main() { return 0; }\n", encoding="ascii")
            self.assertFalse(builder.uses_wheel_keys(source))
            source.write_text("#define VSBOX_MOUSE_WHEEL_KEYS 0\n", encoding="ascii")
            self.assertFalse(builder.uses_wheel_keys(source))
            source.write_text("#define VSBOX_MOUSE_WHEEL_KEYS 1\n", encoding="ascii")
            self.assertTrue(builder.uses_wheel_keys(source))
            # La compilacion sin ejecucion conserva el camino sin adaptador.
            with patch.object(builder, "PROJECT_ROOT", Path(directory)), \
                 patch.object(builder.subprocess, "run") as run, \
                 patch.object(builder.runpy, "run_path") as adapter:
                builder.run_dosbox(["dosbox"])
                run.assert_called_once()
                adapter.assert_not_called()


if __name__ == "__main__":
    unittest.main()
