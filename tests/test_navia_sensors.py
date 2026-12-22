# Python local: environments/windows/venv/Scripts/python.exe
"""Geometria y recompensas L/v11 ejecutadas con la fisica DOS real."""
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


class SectorSensorTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX') == '1','Requiere Turbo C y DOSBox')
    def test_full_coverage_actual_healing_wall_learning_and_isolated_protocol(self):
        spec = importlib.util.spec_from_file_location('sector_builder',WORKSPACE/'tools/build.py')
        builder = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(builder)
        reader = runpy.run_path(str(ROOT/'tools/windows/train_arcade_ai.py'))
        with tempfile.TemporaryDirectory(prefix='vsbox-sector-test-') as temporary:
            root = Path(temporary)
            (root/'logs/ai').mkdir(parents=True)
            shutil.copytree(ROOT/'models',root/'models')
            for name in ('NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAV3D.H','NAVNET.H','NAVKEY.H','NAVPAR.H','NAVFAST.H','NAVCAT.H','NAVDBG.H'):
                shutil.copy2(ROOT/'src'/name,root/name)
            for source,target in (('tests/fixtures/SECTEST.CPP','SECTEST.CPP'),
                                  ('src/paint_polygons.c','PPOLY.C'),('src/paint_polygons.h','PPOLY.H')):
                shutil.copy2(WORKSPACE/source,root/target)
            command = [builder.find_dosbox(),'-noconsole','-machine','vgaonly']
            for value in ('config -set "cpu cycles=100000"',f'mount a "{root}"',f'mount c "{root}"',
                          f'mount t "{WORKSPACE / "TURBOC3"}"','t:','cd BIN',
                          'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\SECTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                          'cd ..','C:\\SECTEST.EXE','exit'):
                command.extend(['-c',value])
            with (root/'logs/HOST.LOG').open('wb') as output:
                subprocess.run(command,cwd=root,stdout=output,stderr=output,check=True,timeout=40)
            report = root/'logs/SECTEST.LOG'
            self.assertTrue(report.exists(),(root/'logs/BUILD.LOG').read_text(encoding='cp437'))
            result = report.read_text()
            self.assertNotIn('FAIL',result,result)
            self.assertIn('failures=0',result)
            model = reader['checkpoint'](root/'logs/ai/L104.Q')
            self.assertEqual((model['version'],model['states'],model['episodes'],model['decisions']),(11,21,1,1))
            self.assertEqual(reader['checkpoint_candidates'](root/'logs/ai')[0].name,'L104.Q')
            captures = WORKSPACE/'logs/captures/navia-sectors-v11'
            captures.mkdir(parents=True,exist_ok=True)
            shutil.copy2(report,captures/'SECTEST.LOG')
            shutil.copy2(root/'logs/SECTOR.BMP',captures/'SECTOR.BMP')
            print(result.strip())


if __name__ == '__main__':
    unittest.main()
