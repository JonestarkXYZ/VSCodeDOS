# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Contrato nuevo de NAVIA: entradas continuas y cinco teclas independientes."""
import importlib.util
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest

WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = WORKSPACE/'projects/Arcade_IA'


class KeyNetworkTests(unittest.TestCase):
    """Ejecuta el mismo gradiente, sensores y protocolo que usa el entrenador."""

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX') == '1','Requiere Turbo C y DOSBox')
    def test_independent_keys_continuous_sensors_feedback_and_partial_batches(self):
        spec = importlib.util.spec_from_file_location('keys_builder',WORKSPACE/'tools/build.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        reader = runpy.run_path(str(ROOT/'tools/windows/train_arcade_ai.py'))
        with tempfile.TemporaryDirectory(prefix='vsbox-key-test-') as temporary:
            root = Path(temporary)
            (root/'logs/ai').mkdir(parents=True)
            shutil.copytree(ROOT/'models',root/'models')
            for name in ('NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAV3D.H','NAVNET.H','NAVKEY.H','NAVPAR.H','NAVFAST.H','NAVCAT.H','NAVDBG.H'):
                shutil.copy2(ROOT/'src'/name,root/name)
            for source,target in (('tests/fixtures/KEYTEST.CPP','KEYTEST.CPP'),
                                  ('src/paint_polygons.c','PPOLY.C'),('src/paint_polygons.h','PPOLY.H')):
                shutil.copy2(WORKSPACE/source,root/target)
            command = [builder.find_dosbox(),'-noconsole','-machine','vgaonly']
            for value in ('config -set "cpu cycles=100000"',f'mount a "{root}"',f'mount c "{root}"',
                          f'mount t "{WORKSPACE / "TURBOC3"}"','t:','cd BIN',
                          'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\KEYTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                          'cd ..','C:\\KEYTEST.EXE','exit'):
                command.extend(['-c',value])
            with (root/'logs/HOST.LOG').open('wb') as output:
                subprocess.run(command,cwd=root,stdout=output,stderr=output,check=True,timeout=40)
            report = root/'logs/KEYTEST.LOG'
            self.assertTrue(report.exists(),(root/'logs/BUILD.LOG').read_text(encoding='cp437'))
            text = report.read_text()
            self.assertNotIn('FAIL',text,text)
            self.assertIn('failures=0',text)
            largest = reader['checkpoint'](root/'logs/ai/K316.Q')
            self.assertEqual((largest['version'],largest['states'],largest['parameters']),(10,21,998))
            trained = reader['checkpoint'](root/'logs/ai/K104.Q')
            self.assertEqual((trained['episodes'],trained['decisions']),(1,103))
            # Evidencia visual del renderer real; no modifica modelos del proyecto.
            captures = WORKSPACE/'logs/captures/navia-keys-v10'
            captures.mkdir(parents=True,exist_ok=True)
            shutil.copy2(root/'logs/KEYUI.BMP',captures/'KEYUI.BMP')
            shutil.copy2(report,captures/'KEYTEST.LOG')
            print(text.strip())


if __name__ == '__main__':
    unittest.main()
