# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Regresion del juego real en un montaje DOS desechable, sin tocar puntajes."""
import importlib.util
import os
from pathlib import Path
import shutil
import runpy
import subprocess
import tempfile
import unittest

WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = WORKSPACE/'projects/Arcade_IA'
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
                ('src/NAV3D.H', 'NAV3D.H'),
                ('src/NAVNET.H', 'NAVNET.H'),
                ('src/NAVKEY.H', 'NAVKEY.H'),
                ('src/NAVCAT.H', 'NAVCAT.H'),  # Dependencia del selector de modelos del juego.
                ('src/NAVDBG.H', 'NAVDBG.H'),  # Diagnostico F3 incluido por ARCADE.
                ('src/NAVFAST.H', 'NAVFAST.H'),
                ('../../tests/fixtures/ARCTEST.CPP', 'ARCTEST.CPP'),
                ('../../tests/fixtures/ENTRY.CPP', 'ENTRY.CPP'),
                ('../../src/paint_polygons.c', 'PPOLY.C'),
                ('../../src/paint_polygons.h', 'PPOLY.H'),
                ('../../src/sb_dma.h', 'SBDMA.H'),
                ('models/nave.obj', 'models/nave.obj'),
                ('models/bala.obj', 'models/bala.obj'),
                ('models/roca.obj', 'models/roca.obj'),
                ('models/vida.obj', 'models/vida.obj'),
                ('models/energia.obj', 'models/energia.obj'),
            ):
                shutil.copy2(ROOT/source, root/target)
            audio = runpy.run_path(str(WORKSPACE/'tools/audio_compile.py'))
            audio['compile_bank'](ROOT/'audio/sounds.json', root/'TURBOC3/BUILD/AUDIO')
            # El vuelo nuevo se compila aparte para respetar tablas de Turbo C.
            (root/'FLIGHT.CPP').write_text('#define ARCADE_FLIGHT_TEST 1\n#define ARCADE_NO_AUDIO 1\n#include "ARCTEST.CPP"\n', encoding='ascii')
            (root/'RENDER.CPP').write_text('#define ARCADE_RENDER_TEST 1\n#include "ARCTEST.CPP"\n', encoding='ascii')
            batch = ['config -set "cpu cycles=30000"',
                     'config -set "sblaster sbtype=sb16"', 'config -set "sblaster sbbase=220"',
                     'config -set "sblaster irq=7"', 'config -set "sblaster dma=1"',
                     't:', 'cd BIN',
                     # Compactar codigo y literales evita agotar tablas de Turbo C.
                     'TCC.EXE -mm -O -Z -d -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\ARCTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                     'cd ..', 'C:\\ARCTEST.EXE', 'cd BIN',
                     'TCC.EXE -mm -O -Z -d -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\RENDER.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\RBUILD.LOG',
                     'cd ..', 'C:\\RENDER.EXE', 'cd BIN',
                     'TCC.EXE -mm -O -Z -d -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\FLIGHT.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\FLBUILD.LOG',
                     'cd ..', 'C:\\FLIGHT.EXE', 'cd BIN',
                     # La entrada visual usa los mismos flags que el lanzador real.
                     'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\ENTRY.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\EBUILD.LOG',
                     'cd ..', 'C:\\ENTRY.EXE', 'exit']
            (root/'RUNTEST.BAT').write_bytes(('\r\n'.join(batch)+'\r\n').encode('ascii'))
            command = [builder.find_dosbox(), '-machine', 'vgaonly']
            if os.name == 'nt':
                command.append('-noconsole')
            for value in (
                f'mount a "{root}"', f'mount c "{root}"', f'mount t "{WORKSPACE / "TURBOC3"}"',
                'C:\\RUNTEST.BAT',
            ):
                command.extend(['-c', value])
            with (root/'logs/host.log').open('wb') as output:
                subprocess.run(command, cwd=root/'logs', stdout=output, stderr=output, check=True, timeout=70)
            log = (root/'logs/BUILD.LOG').read_text(encoding='cp437')
            report = root/'logs/ARCTEST.LOG'
            self.assertTrue(report.is_file(), log)
            render = root/'logs/RENDER.LOG'
            self.assertTrue(render.is_file(), (root/'logs/RBUILD.LOG').read_text(encoding='cp437'))
            result = report.read_text()+render.read_text()
            self.assertNotIn('FAIL', result, result + '\n' + log)
            self.assertIn('failures=0', result)
            self.assertIn('caras=378', result)
            self.assertEqual(len((root/'logs/ARCADE.DAT').read_text().splitlines()), 4)
            flight = root/'logs/FLIGHT.LOG'
            flight_build = (root/'logs/FLBUILD.LOG').read_text(encoding='cp437')
            self.assertTrue(flight.is_file(), flight_build)
            self.assertNotIn('FAIL', flight.read_text(), flight.read_text()+'\n'+flight_build)
            self.assertIn('failures=0', flight.read_text())
            entry = root/'logs/ENTRY.LOG'
            entry_build = (root/'logs/EBUILD.LOG').read_text(encoding='cp437')
            self.assertTrue(entry.is_file(), entry_build)
            self.assertNotIn('FAIL', entry.read_text(), entry.read_text()+'\n'+entry_build)
            self.assertIn('failures=0', entry.read_text())
            print(result.strip())
            print(flight.read_text().strip())
            print(entry.read_text().strip())


if __name__ == '__main__':
    unittest.main()
