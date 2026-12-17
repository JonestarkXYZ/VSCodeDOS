# Python: Windows=../../../environments/windows/venv/Scripts/python.exe | Linux=../../../environments/linux/venv/bin/python
"""Regresion del juego real en un montaje DOS desechable, sin tocar puntajes."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parents[1]
spec = importlib.util.spec_from_file_location('arcade_builder', WORKSPACE/'tools/build.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class ArcadeTests(unittest.TestCase):
    """La prueba integra teclado, simulacion, archivo y rasterizado Turbo C/BGI."""

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX') == '1', 'Requiere VSBOX_TEST_DOSBOX=1 y Turbo C/DOSBox local')
    def test_real_arcade(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-arcade-test-') as folder:
            root = Path(folder)
            (root/'logs').mkdir()
            (root/'models').mkdir()
            for source, target in (
                ('src/ARCADE.CPP', 'GAME.CPP'),
                ('src/NAVPOL.H', 'NAVPOL.H'),
                ('src/NAVNET.H', 'NAVNET.H'),
                ('src/NAVFAST.H', 'NAVFAST.H'),
                ('tests/fixtures/ARCTEST.CPP', 'ARCTEST.CPP'),
                ('../../src/paint_polygons.c', 'PPOLY.C'),
                ('../../src/paint_polygons.h', 'PPOLY.H'),
                ('models/nave.obj', 'models/nave.obj'),
                ('models/bala.obj', 'models/bala.obj'),
                ('models/roca.obj', 'models/roca.obj'),
            ):
                shutil.copy2(ROOT/source, root/target)
            command = [builder.find_dosbox(), '-machine', 'vgaonly']
            if os.name == 'nt':
                command.append('-noconsole')
            for value in (
                'config -set "cpu cycles=30000"',
                f'mount a "{root}"', f'mount c "{root}"', f'mount t "{WORKSPACE / "TURBOC3"}"',
                't:', 'cd BIN',
                'TCC.EXE -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\ARCTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.TXT',
                'cd ..', 'C:\\ARCTEST.EXE', 'exit',
            ):
                command.extend(['-c', value])
            with (root/'logs/host.txt').open('wb') as output:
                subprocess.run(command, cwd=root/'logs', stdout=output, stderr=output, check=True, timeout=50)
            log = (root/'logs/BUILD.TXT').read_text(encoding='cp437')
            report = root/'logs/ARCTEST.TXT'
            self.assertTrue(report.is_file(), log)
            result = report.read_text()
            self.assertNotIn('FAIL', result, result + '\n' + log)
            self.assertIn('failures=0', result)
            self.assertIn('caras=378', result)
            self.assertEqual(len((root/'logs/ARCADE.DAT').read_text().splitlines()), 3)
            print(result.strip())


if __name__ == '__main__':
    unittest.main()
