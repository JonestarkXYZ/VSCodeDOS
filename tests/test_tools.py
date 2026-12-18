# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Pruebas con toolchains ficticios y repositorios Git desechables."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load_tool(name):
    """Carga herramientas por ruta, sin modificar sys.path ni crear bytecode."""
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load_tool("build")
installer = load_tool("setup_turboc3")
project_map = load_tool("project_map")
release = load_tool("release")


def fake_toolchain(root):
    """Crea solo los archivos necesarios para probar preparación sin ejecutar DOS."""
    for name in ("BIN/TCC.EXE", "INCLUDE/GRAPHICS.H", "LIB/GRAPHICS.LIB"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"fixture")
    (root / "BGI").mkdir()


class ToolsTests(unittest.TestCase):
    """Los efectos destructivos se restringen a TemporaryDirectory."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="vsbox-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_generated_extensions_are_excluded_and_text_inputs_remain(self):
        # Mapa, exportacion y Git deben distinguir salidas de los TXT de entrada.
        inputs = ("models/model1.txt", "projects/demo/requirements.txt", "projects/demo/README.TXT")
        outputs = ("projects/demo/session.log", "projects/demo/BUILD.LOG",
                   "projects/demo/state.dat", "projects/DOS/create_date/DATETIME.DAT")
        for name in inputs + outputs:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture\n", encoding="ascii")
        with patch.object(project_map, "ROOT", self.root):
            inventory = set(project_map.inventory())
        for name in inputs:
            self.assertIn(name, inventory)
            self.assertFalse(release.blocked_path(name))
        for name in outputs:
            self.assertNotIn(name, inventory)
            self.assertTrue(release.blocked_path(name))
        shutil.copyfile(ROOT / ".gitignore", self.root / ".gitignore")
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        for name in inputs + outputs:
            result = subprocess.run(["git", "check-ignore", "--quiet", name], cwd=self.root)
            self.assertEqual(result.returncode, 0 if name in outputs else 1, name)

    def test_prepare_spaces_headers_and_crlf(self):
        fake_toolchain(self.root / "TURBOC3")
        (self.root / "tools").mkdir()
        shutil.copy2(ROOT / "tools/RUN.BAT", self.root / "tools/RUN.BAT")
        source = self.root / "carpeta con espacios" / "nombre largo.cpp"
        source.parent.mkdir()
        source.write_text('#include "local.h"\n', encoding="ascii")
        result = builder.prepare_source(source, self.root)
        self.assertEqual(result.name, "ACTIVE.CPP")
        self.assertEqual(result.read_bytes(), source.read_bytes())
        batch = (self.root / "TURBOC3/BIN/RUN.BAT").read_bytes()
        self.assertNotIn(b"\n", batch.replace(b"\r\n", b""))
        command = builder.build_command("dosbox", source, result, True, False)
        self.assertIn(f'mount d "{source.parent}"', command)
        self.assertIn("RUN.BAT TURBOC3\\BUILD ACTIVE .CPP CHECK", command)

    def test_prepare_rejects_outside_and_wrong_extension(self):
        outside = self.root.parent / "outside.c"
        with self.assertRaises(ValueError):
            builder.prepare_source(outside, self.root)
        invalid = self.root / "not-c.txt"
        invalid.write_text("no")
        with self.assertRaises(ValueError):
            builder.prepare_source(invalid, self.root)

    def test_polygon_module_uses_stable_dos_aliases_and_optional_link(self):
        # Usar los archivos reales: detectar cambios del contrato entre C y C++.
        fake_toolchain(self.root / "TURBOC3")
        (self.root / "tools").mkdir()
        (self.root / "src").mkdir()
        shutil.copy2(ROOT / "tools/RUN.BAT", self.root / "tools/RUN.BAT")
        for name in ("paint_polygons.c", "paint_polygons.h"):
            shutil.copy2(ROOT / "src" / name, self.root / "src" / name)
        source = self.root / "src/demo.cpp"
        source.write_text('#include "PPOLY.H"\nint main() { return 0; }\n')
        staged = builder.prepare_source(source, self.root)
        self.assertEqual((staged.parent / "PPOLY.C").read_bytes(), (ROOT / "src/paint_polygons.c").read_bytes())
        self.assertEqual((staged.parent / "PPOLY.H").read_bytes(), (ROOT / "src/paint_polygons.h").read_bytes())
        command = builder.build_command("dosbox", source, staged, False, False)
        self.assertIn("RUN.BAT TURBOC3\\BUILD ACTIVE .CPP RUN BUILD\\PPOLY.C", command)
        command = builder.build_command("dosbox", source, staged, True, False)
        self.assertIn("RUN.BAT TURBOC3\\BUILD ACTIVE .CPP CHECK BUILD\\PPOLY.C", command)

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_polygon_pages_visibility_and_persistent_geometry(self):
        # Montaje temporal: rasterizado BGI real sin tocar el EXE del usuario.
        (self.root / "logs").mkdir()
        for source, alias in (("src/paint_polygons.c", "PPOLY.C"),
                              ("src/paint_polygons.h", "PPOLY.H"),
                              ("tests/fixtures/POLYTEST.C", "POLYTEST.C")):
            shutil.copy2(ROOT / source, self.root / alias)
        command = [builder.find_dosbox()]
        if os.name == "nt":
            command.append("-noconsole")
        for value in (f'mount c "{self.root}"', f'mount t "{ROOT / "TURBOC3"}"',
                      "t:", "cd BIN", "TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\POLYTEST.C C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG",
                      "cd ..", "C:\\POLYTEST.EXE", "exit"):
            command.extend(["-c", value])
        subprocess.run(command, cwd=self.root / "logs", check=True, timeout=30)
        report = self.root / "logs/POLYTEST.LOG"
        log = (self.root / "logs/BUILD.LOG").read_text(encoding="cp437")
        self.assertTrue(report.is_file(), log)
        result = report.read_text()
        self.assertNotIn("FAIL", result)
        self.assertIn("failures=0", result)

    @unittest.skipUnless(os.name == "nt" and (ROOT / "environments/windows/venv/Scripts/python.exe").is_file(),
                         "Requiere el entorno Windows preparado por run_python.ps1")
    def test_windows_runner_reuses_local_python_and_preserves_arguments_and_exit(self):
        # Un cwd ajeno y PYTHONHOME/PYTHONPATH incorrectos no deben afectar al venv.
        python = ROOT / "environments/windows/venv/Scripts/python.exe"
        before = python.stat().st_mtime_ns
        script = self.root / "argumentos con espacios.py"
        script.write_text("import json, sys\nprint(json.dumps([sys.executable, sys.version.split()[0], sys.argv[1:]]))\nsys.exit(7)\n",
                          encoding="utf-8")
        env = dict(os.environ, PYTHONHOME=str(self.root / "missing"), PYTHONPATH=str(self.root / "missing"))
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(ROOT / "tools/windows/run_python.ps1"), str(script), "un argumento", "--opcion"],
            cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 7, result.stderr)
        executable, version, arguments = json.loads(result.stdout)
        self.assertEqual(Path(executable), python)
        self.assertEqual(version, (ROOT / "environments/python-version").read_text().strip())
        self.assertEqual(arguments, ["un argumento", "--opcion"])
        self.assertEqual(python.stat().st_mtime_ns, before)

    @unittest.skipUnless(os.name == "nt" and (ROOT / "environments/windows/uv/uv.exe").is_file(),
                         "Requiere el Python Windows local instalado")
    def test_windows_runner_recovers_invalid_venv_offline_in_project_with_spaces(self):
        # Copiar el runtime ya descargado permite comprobar creacion y recuperacion sin red.
        project = self.root / "proyecto con espacios"
        runner = project / "tools/windows/run_python.ps1"
        runner.parent.mkdir(parents=True)
        shutil.copy2(ROOT / "tools/windows/run_python.ps1", runner)
        folder = project / "environments/windows"
        shutil.copytree(ROOT / "environments/windows/python", folder / "python")
        (folder / "uv").mkdir()
        shutil.copy2(ROOT / "environments/windows/uv/uv.exe", folder / "uv/uv.exe")
        shutil.copy2(ROOT / "environments/python-version", project / "environments/python-version")
        (folder / "venv").mkdir()
        (folder / "venv/keep.txt").write_text("conservar", encoding="ascii")
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(runner)],
            cwd=self.root, env=dict(os.environ, UV_OFFLINE="1"),
            capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Python 3.12.12", result.stdout)
        self.assertTrue((folder / "venv/Scripts/python.exe").is_file())
        backups = list(folder.glob("venv.invalid-*"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "keep.txt").read_text(), "conservar")

    def test_environments_are_excluded_from_map_and_export(self):
        # Incluir incluso archivos sin extension: el Python Linux no termina en .exe.
        for name in ("environments/linux/venv/bin/python", "environments/windows/python/runtime.dat",
                     "environments/linux/cache/data", "environments/linux/.gitkeep",
                     "environments/windows/.gitkeep", "environments/README.md", "environments/python-version"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("fixture", encoding="utf-8")
        with patch.object(project_map, "ROOT", self.root):
            paths = project_map.inventory()
        self.assertEqual(set(paths), release.ENVIRONMENT_FILES)
        for name in release.candidates(self.root):
            self.assertEqual(release.blocked_path(name), name not in release.ENVIRONMENT_FILES)

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_compile_archives_exe_and_failed_compile_preserves_previous_copy(self):
        # Ejecutar en un montaje temporal con el toolchain local, sin tocar el build real.
        for name in ("BIN", "INCLUDE", "LIB", "BGI"):
            shutil.copytree(ROOT / "TURBOC3" / name, self.root / "TURBOC3" / name)
        (self.root / "tools").mkdir()
        shutil.copy2(ROOT / "tools/RUN.BAT", self.root / "tools/RUN.BAT")
        source = self.root / "TEST.C"
        source.write_text("int main(void) { return 0; }\n", encoding="ascii")
        executable = builder.find_dosbox()
        run = subprocess.run

        def bounded_run(*args, **kwargs):
            return run(*args, timeout=30, **kwargs)

        with (patch.object(builder, "PROJECT_ROOT", self.root),
              patch.object(builder.subprocess, "run", side_effect=bounded_run)):
            staged = builder.prepare_source(source, self.root)
            builder.run_dosbox(builder.build_command(executable, source, staged, True, False))
            result = self.root / "TURBOC3/BUILD/RESULT.DAT"
            archived = self.root / "logs/build/ACTIVE.EXE"
            output = (self.root / "logs/OUTPUT.LOG").read_text(encoding="cp437")
            self.assertTrue(result.is_file(), output)
            self.assertTrue(archived.is_file(), output)
            previous = archived.read_bytes()
            self.assertEqual(previous[:2], b"MZ")
            self.assertEqual(previous, (self.root / "TURBOC3/EXECUTE/ACTIVE.EXE").read_bytes())
            source.write_text("int main(void) { INVALID C; }\n", encoding="ascii")
            staged = builder.prepare_source(source, self.root)
            builder.run_dosbox(builder.build_command(executable, source, staged, True, False))
            self.assertFalse(result.exists())
            self.assertEqual(archived.read_bytes(), previous)

    def test_config_migrates_mode_and_loads_selector_options(self):
        legacy = self.root / "TURBOC3/FULLSCR.CFG"
        legacy.parent.mkdir()
        legacy.write_text("0\n", encoding="ascii")
        self.assertFalse(builder.saved_screen(self.root))
        self.assertTrue(legacy.exists())
        (self.root / "config/settings.ini").write_text(
            "[display]\nselector_enabled=false\ncountdown_seconds=8\n"
            "[dosbox]\nexecutable=dosbox-custom\n", encoding="ascii")
        settings = builder.load_settings(self.root)
        self.assertFalse(settings["selector_enabled"])
        self.assertEqual(settings["countdown_seconds"], 8)
        self.assertEqual(settings["dosbox"], "dosbox-custom")
        self.assertEqual(settings["machine"], "vgaonly")
        legacy.write_text("1\n", encoding="ascii")
        self.assertFalse(builder.saved_screen(self.root))

    def test_video_profile_reaches_dosbox_and_supports_svga_override(self):
        # La seleccion de pantalla sigue siendo independiente del perfil VGA.
        (self.root / "config").mkdir()
        config = self.root / "config/settings.ini"
        config.write_text("[dosbox]\nmachine=svga_s3\n", encoding="ascii")
        settings = builder.load_settings(self.root)
        command = builder.build_command("dosbox", self.root / "demo.c", self.root / "ACTIVE.C",
                                        False, False, settings["machine"])
        self.assertEqual(command[:3], ["dosbox", "-machine", "svga_s3"])
        config.write_text("[dosbox]\nmachine=invalid-profile\n", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "Perfil DOSBox"):
            builder.load_settings(self.root)

    def test_cpu_budget_is_configurable_and_reaches_dosbox(self):
        # Probar tambien otro valor para detectar un presupuesto fijo en el lanzador.
        self.assertEqual(builder.load_settings(self.root)["cycles"], 30000)
        (self.root / "config").mkdir()
        config = self.root / "config/settings.ini"
        config.write_text("[dosbox]\ncycles=12000\n", encoding="ascii")
        settings = builder.load_settings(self.root)
        command = builder.build_command("dosbox", self.root / "demo.c", self.root / "ACTIVE.C",
                                        False, False, settings["machine"], settings["cycles"])
        self.assertIn('config -set "cpu cycles=12000"', command)
        config.write_text("[dosbox]\ncycles=0\n", encoding="ascii")
        with self.assertRaisesRegex(ValueError, "dosbox.cycles"):
            builder.load_settings(self.root)

    def test_fullscreen_uses_private_scalable_profile_without_extra_dos_commands(self):
        # No modificar DOSBox global ni consumir otro argumento -c de su limite.
        args=("dosbox",self.root/"demo.c",self.root/"ACTIVE.C",False)
        windowed=builder.build_command(*args,False)
        fullscreen=builder.build_command(*args,True)
        self.assertNotIn('-conf',windowed)
        self.assertIn('-fullscreen',fullscreen)
        self.assertEqual('-conf' in fullscreen,os.name=='nt')
        self.assertEqual(windowed.count('-c'),fullscreen.count('-c'))
        profile=Path(__file__).resolve().parents[1]/'config/fullscreen.conf'
        content=profile.read_text()
        for setting in ('fullresolution=desktop','output=ddraw','aspect=true'):
            self.assertIn(setting,content)

    def test_disabled_selector_reuses_saved_mode_and_captures_logs(self):
        (self.root / "config").mkdir()
        (self.root / "config/settings.ini").write_text("[display]\nselector_enabled=false\n")
        (self.root / "config/FULLSCR.CFG").write_text("0\n")
        staged = self.root / "TURBOC3/BUILD/ACTIVE.C"
        staged.parent.mkdir(parents=True)

        def execute(command, **kwargs):
            self.assertNotIn("-fullscreen", command)
            self.assertEqual(kwargs["cwd"], self.root / "logs")
            kwargs["stdout"].write(b"stdout fixture\n")
            kwargs["stderr"].write(b"stderr fixture\n")
            (staged.parent / "RESULT.DAT").write_text("OK\n")

        with (patch.object(builder, "PROJECT_ROOT", self.root),
              patch.object(builder, "find_dosbox", return_value="dosbox"),
              patch.object(builder, "prepare_source", return_value=staged),
              patch.object(builder, "select_screen") as selector,
              patch.object(builder.subprocess, "run", side_effect=execute),
              patch.object(sys, "argv", ["build.py", "src/main.c"])):
            self.assertEqual(builder.main(), 0)
            selector.assert_not_called()
        self.assertIn(b"stdout fixture", (self.root / "logs/stdout.log").read_bytes())
        self.assertIn(b"stderr fixture", (self.root / "logs/stderr.log").read_bytes())
        self.assertFalse((self.root / "stdout.log").exists())
        self.assertFalse((self.root / "stderr.log").exists())
        self.assertFalse((self.root / "stdout.txt").exists())
        self.assertFalse((self.root / "stderr.txt").exists())

    def test_selector_builds_once_and_reuses_cached_executable(self):
        source = self.root / "projects/FSSELECT/FSSEL.C"
        source.parent.mkdir(parents=True)
        shutil.copy2(ROOT / "projects/FSSELECT/FSSEL.C", source)
        selector = self.root / "TURBOC3/BUILD/FSSEL.EXE"

        def compile_selector(command, **kwargs):
            self.assertTrue(any("TCC.EXE" in value and "FSSEL.C" in value for value in command))
            selector.write_bytes(b"compiled fixture")
            # Un EXE más reciente que su fuente no debe recompilarse al volver.
            timestamp = source.stat().st_mtime + 2
            os.utime(selector, (timestamp, timestamp))

        with patch.object(builder, "PROJECT_ROOT", self.root):
            with patch.object(builder.subprocess, "run", side_effect=compile_selector) as run:
                builder.ensure_selector("dosbox")
                builder.ensure_selector("dosbox")
                self.assertEqual(run.call_count, 1)
            timestamp = selector.stat().st_mtime + 2
            os.utime(source, (timestamp, timestamp))
            with patch.object(builder.subprocess, "run", side_effect=compile_selector) as run:
                builder.ensure_selector("dosbox")
                self.assertEqual(run.call_count, 1)

    def test_selector_reads_both_choices_and_rejects_cancelled_selection(self):
        build = self.root / "TURBOC3/BUILD"
        build.mkdir(parents=True)
        (build / "FSSEL.EXE").write_bytes(b"cached fixture")
        config = self.root / "config/FULLSCR.CFG"
        config.parent.mkdir(exist_ok=True)
        marker = build / "FSSEL.OK"
        with patch.object(builder, "PROJECT_ROOT", self.root):
            for choice in ("0", "1"):
                marker.write_text("old")

                def select(command, **kwargs):
                    self.assertIn("C:\\TURBOC3\\BUILD\\FSSEL.EXE 5", command)
                    self.assertFalse(marker.exists())
                    config.write_text(choice + "\n")
                    marker.write_text("OK\n")

                with patch.object(builder.subprocess, "run", side_effect=select):
                    self.assertEqual(builder.select_screen("dosbox"), choice == "1")
            with patch.object(builder.subprocess, "run"):
                with self.assertRaisesRegex(RuntimeError, "cancelada"):
                    builder.select_screen("dosbox")
            self.assertEqual(config.read_text().strip(), "1")

    def test_normal_build_selects_before_compiling_and_uses_chosen_mode(self):
        staged = self.root / "TURBOC3/BUILD/ACTIVE.C"
        staged.parent.mkdir(parents=True)
        events = []

        def select(executable, countdown=5):
            events.append("select")
            return True

        def execute(command, **kwargs):
            events.append("compile_and_run")
            self.assertIn("-fullscreen", command)
            (staged.parent / "RESULT.DAT").write_text("OK\n")

        with (patch.object(builder, "PROJECT_ROOT", self.root),
              patch.object(builder, "find_dosbox", return_value="dosbox"),
              patch.object(builder, "prepare_source", return_value=staged),
              patch.object(builder, "select_screen", side_effect=select),
              patch.object(builder.subprocess, "run", side_effect=execute),
              patch.object(sys, "argv", ["build.py", "src/main.c"])):
            self.assertEqual(builder.main(), 0)
        self.assertEqual(events, ["select", "compile_and_run"])

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_selector_timeout_preserves_both_saved_modes(self):
        # Ejecutar una copia del EXE en un montaje temporal sin tocar FULLSCR local.
        executable = builder.find_dosbox()
        original = builder.ensure_selector(executable)
        folder = self.root / "TURBOC3/BUILD"
        folder.mkdir(parents=True)
        shutil.copy2(original, folder / "FSSEL.EXE")
        config = self.root / "config/FULLSCR.CFG"
        config.parent.mkdir(exist_ok=True)
        run = subprocess.run

        def run_with_timeout(*args, **kwargs):
            return run(*args, timeout=20, **kwargs)

        with (patch.object(builder, "PROJECT_ROOT", self.root),
              patch.object(builder.subprocess, "run", side_effect=run_with_timeout)):
            for choice in ("0", "1"):
                with self.subTest(saved_mode=choice):
                    config.write_text(choice + "\n", encoding="ascii")
                    started = time.monotonic()
                    self.assertEqual(builder.select_screen(executable), choice == "1")
                    self.assertGreaterEqual(time.monotonic() - started, 4.0)
                    self.assertEqual(config.read_text(encoding="ascii").strip(), choice)
                    self.assertEqual((folder / "FSSEL.OK").read_text().strip(), "OK")

    @unittest.skipUnless(os.environ.get("VSBOX_TEST_DOSBOX") == "1",
                         "Prueba real opcional: VSBOX_TEST_DOSBOX=1")
    def test_real_selector_arrows_do_not_redraw_frame(self):
        # Compilar el mismo fuente con teclado simulado y contadores conio.
        executable = builder.find_dosbox()
        (self.root / "TURBOC3/BUILD").mkdir(parents=True)
        (self.root / "config").mkdir(exist_ok=True)
        (self.root / "logs").mkdir(exist_ok=True)
        (self.root / "config/FULLSCR.CFG").write_text("1\n", encoding="ascii")
        shutil.copy2(ROOT / "projects/FSSELECT/FSSEL.C", self.root / "FSSEL.C")
        shutil.copy2(ROOT / "tests/fixtures/SELKEY.C", self.root / "SELKEY.C")
        command = [executable]
        if os.name == "nt":
            command.append("-noconsole")
        commands = [f'mount c "{self.root}"', f'mount d "{ROOT}"',
                    "d:", "cd TURBOC3\\BIN",
                    "TCC.EXE -ID:\\TURBOC3\\INCLUDE -IC:\\ "
                    "-LD:\\TURBOC3\\LIB -nC:\\ C:\\SELKEY.C > C:\\logs\\BUILD.LOG",
                    "C:\\SELKEY.EXE", "exit"]
        for value in commands:
            command.extend(["-c", value])
        subprocess.run(command, cwd=self.root / "logs", check=True, timeout=20)
        report = self.root / "logs/SELTEST.LOG"
        log = (self.root / "logs/BUILD.LOG").read_text(encoding="cp437")
        self.assertTrue(report.is_file(), log)
        # Inicial + dos cambios; repetir Arriba sobre la misma opción no repinta.
        self.assertEqual(report.read_text().strip(),
                         "result=0 clears=1 option_rows=6 keys=7")
        self.assertEqual((self.root / "config/FULLSCR.CFG").read_text().strip(), "1")

    def test_install_discovers_nested_toolchain_and_replaces(self):
        source = self.root / "package/WinRoot/TURBOC3"
        fake_toolchain(source)
        self.assertEqual(installer.find_toolchain_root(self.root / "package"), source)
        target = self.root / "target"
        target.mkdir()
        (target / "old.txt").write_text("old")
        with self.assertRaises(FileExistsError):
            installer.copy_toolchain(source, target, False)
        installer.copy_toolchain(source, target, True)
        self.assertTrue((target / "BIN/TCC.EXE").exists())
        self.assertTrue((target / "BIN/RUN.BAT").exists())
        self.assertFalse((target / "old.txt").exists())

    def test_install_copy_failure_preserves_previous_install(self):
        source = self.root / "source"
        fake_toolchain(source)
        target = self.root / "target"
        target.mkdir()
        (target / "keep").write_text("previous")
        with patch.object(installer.shutil, "copytree", side_effect=OSError("copy failed")):
            with self.assertRaises(OSError):
                installer.copy_toolchain(source, target, True)
        self.assertEqual((target / "keep").read_text(), "previous")

    def test_install_rename_failure_rolls_back(self):
        source = self.root / "source"
        fake_toolchain(source)
        target = self.root / "target"
        target.mkdir()
        (target / "keep").write_text("previous")
        rename = Path.rename

        def fail_new(path, destination):
            # Fallar solo al publicar; permitir mover y recuperar la copia previa.
            if path.name == "new":
                raise OSError("publication failed")
            return rename(path, destination)

        with patch.object(Path, "rename", fail_new):
            with self.assertRaises(OSError):
                installer.copy_toolchain(source, target, True)
        self.assertEqual((target / "keep").read_text(), "previous")

    def test_install_rejects_overlapping_paths(self):
        fake_toolchain(self.root / "source")
        source = self.root / "source"
        for target in (source, source / "nested", self.root):
            with self.assertRaises(ValueError):
                installer.copy_toolchain(source, target, True)

    def test_zip_install_and_traversal_rejection(self):
        archive = self.root / "tool.zip"
        with zipfile.ZipFile(archive, "w") as zip_file:
            for name in ("BIN/TCC.EXE", "INCLUDE/GRAPHICS.H", "LIB/GRAPHICS.LIB", "BGI/"):
                zip_file.writestr("package/TURBOC3/" + name, b"fixture")
        target = self.root / "installed"
        with patch.object(installer, "DEST_DIR", target):
            installer.install_from_zip(archive, False)
        self.assertTrue((target / "BIN/RUN.BAT").is_file())
        with zipfile.ZipFile(archive, "w") as zip_file:
            zip_file.writestr("../escape.txt", "invalid")
        with self.assertRaises(ValueError):
            installer.install_from_zip(archive, False)
        self.assertFalse((self.root / "escape.txt").exists())

    @unittest.skipUnless(shutil.which("git"), "Requiere Git")
    def test_reset_preview_and_apply_preserve_index_and_nested_repo(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        tools = self.root / "tools"
        tools.mkdir()
        script = tools / "reset_project.py"
        shutil.copy2(ROOT / "tools/reset_project.py", script)
        tracked = self.root / "tracked.txt"
        tracked.write_text("original")
        (self.root / ".gitignore").write_text("cache/\n")
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        tracked.write_text("modified")
        cache = self.root / "cache"
        cache.mkdir()
        (cache / "ignored").write_text("delete")
        untracked = self.root / "new.txt"
        untracked.write_text("delete")
        nested = self.root / "nested"
        subprocess.run(["git", "init", "-q", str(nested)], check=True)
        (nested / "keep").write_text("keep")
        preview = subprocess.run([sys.executable, "-B", str(script)], capture_output=True)
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertTrue(untracked.exists())
        self.assertTrue(cache.exists())
        applied = subprocess.run([sys.executable, "-B", str(script), "--apply"], capture_output=True)
        self.assertEqual(applied.returncode, 0, applied.stderr)
        self.assertFalse(untracked.exists())
        self.assertFalse(cache.exists())
        self.assertEqual(tracked.read_text(), "modified")
        self.assertTrue(script.exists())
        self.assertTrue((nested / "keep").exists())
        self.assertTrue((self.root / ".git").exists())

    def test_map_preserves_ids_and_does_not_reuse_retired_ids(self):
        folder = self.root / ".agents"
        folder.mkdir()
        (folder / "red.tsv").write_text("F\t7\tkeep.txt\tKeep\n", encoding="utf-8")
        (folder / "proyecto.json").write_text(json.dumps({"siguiente_id": 20}), encoding="utf-8")
        for name in ("keep.txt", "new.txt"):
            (self.root / name).write_text("fixture")
        with (patch.object(project_map, "ROOT", self.root),
              patch.object(project_map, "MAP", folder),
              patch.object(project_map, "collect_edges", return_value=([], []))):
            bundle = project_map.build_bundle("test", "base")
        records = [json.loads(line) for line in bundle["archivos.jsonl"].splitlines()]
        self.assertEqual({row["ruta"]: row["id"] for row in records},
                         {"keep.txt": 7, "new.txt": 20})

    @unittest.skipUnless(shutil.which("git"), "Requiere Git")
    def test_public_export_excludes_toolchain_and_history_without_deleting(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for name in ("README.md", "licenses/LICENSE", "licenses/THIRD_PARTY_NOTICES.md"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("**Versi\u00f3n: 1.0.0**\n" if name == "README.md" else "fixture\n", encoding="utf-8")
        vendor = self.root / "TURBOC3/BIN/TCC.EXE"
        vendor.parent.mkdir(parents=True)
        vendor.write_bytes(b"MZ\0fixture")
        (self.root / "config").mkdir()
        (self.root / "config/settings.ini").write_text("[display]\nselector_enabled=true\n")
        (self.root / "config/FULLSCR.CFG").write_text("0\n")
        (self.root / ".gitignore").write_text("/config/FULLSCR.CFG\n")
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=Release Fixture",
                        "-c", "user.email=release@example.invalid", "commit", "-qm", "fixture"], check=True)
        public, excluded, issues = release.audit(self.root)
        self.assertEqual(issues, [])
        self.assertEqual(excluded, ["TURBOC3/BIN/TCC.EXE"])
        self.assertIn("TURBOC3/BIN/TCC.EXE", release.history_exclusions(self.root))
        destination = release.export_sources(self.root, public, "1.0.0")
        self.assertTrue(vendor.is_file())
        self.assertFalse((destination / ".git").exists())
        self.assertFalse((destination / "TURBOC3").exists())
        self.assertFalse((destination / "config/FULLSCR.CFG").exists())
        self.assertTrue((destination / "config/settings.ini").is_file())
        self.assertFalse((destination / "VERSION").exists())
        self.assertEqual(release.read_version(destination), "1.0.0")
        self.assertEqual(release.audit(destination)[1:], ([], []))
        with zipfile.ZipFile(self.root / "dist/VSBOX-1.0.0.zip") as archive:
            self.assertEqual(set(archive.namelist()), {"VSBOX-1.0.0/" + path for path in public})
        manifest = json.loads((self.root / "dist/VSBOX-1.0.0-manifest.json").read_text())
        self.assertEqual(manifest["version"], "1.0.0")
        self.assertEqual(len(manifest["archivos"]), len(public))

    def test_public_audit_flags_known_token_without_echoing_it(self):
        for name in ("README.md", "licenses/LICENSE", "licenses/THIRD_PARTY_NOTICES.md"):
            path = self.root / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("**Versi\u00f3n: 1.0.0**\n" if name == "README.md" else "fixture\n", encoding="utf-8")
        token = "gh" + "p_" + "a" * 36
        (self.root / "README.md").write_text("**Versi\u00f3n: 1.0.0**\ntoken=" + token, encoding="utf-8")
        public, excluded, issues = release.audit(self.root)
        self.assertEqual(issues, ["posible credencial: README.md:2"])
        self.assertNotIn(token, "\n".join(issues))
        self.assertTrue(release.blocked_path("nested/.env"))
        with self.assertRaises(ValueError):
            release.export_sources(self.root, public, "../invalid")

    @unittest.skipUnless(shutil.which("git"), "Requiere Git")
    def test_reset_refuses_apply_when_script_is_not_in_index(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        (self.root / "tools").mkdir()
        script = self.root / "tools/reset_project.py"
        shutil.copy2(ROOT / "tools/reset_project.py", script)
        untracked = self.root / "keep.txt"
        untracked.write_text("keep")
        result = subprocess.run([sys.executable, "-B", str(script), "--apply"], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(untracked.exists())
        self.assertTrue(script.exists())


if __name__ == "__main__":
    unittest.main()
