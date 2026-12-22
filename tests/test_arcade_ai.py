# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Prueba real de NAVIA en un montaje temporal con checkpoint propio."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import runpy
from unittest import mock

WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = WORKSPACE/'projects/Arcade_IA'
spec = importlib.util.spec_from_file_location('ai_builder', WORKSPACE/'tools/build.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
reader_spec = importlib.util.spec_from_file_location('ai_reader', ROOT/'tools/windows/train_arcade_ai.py')
reader = importlib.util.module_from_spec(reader_spec)
reader_spec.loader.exec_module(reader)
live = runpy.run_path(str(ROOT/'tools/windows/live_arcade.py'))


class ArcadeAITests(unittest.TestCase):
    """Comprueba las reglas de entrenamiento sin alterar valores aprendidos reales."""

    def test_live_bridge_ignores_stale_request_and_restores_on_viewer_exit(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-ai-live-') as temporary:
            root = Path(temporary)
            folder = root/'logs/ai'
            folder.mkdir(parents=True)
            executable = root/'NAVIA.EXE'
            executable.write_bytes(b'ejecutable de prueba')
            request = folder/'LIVE.REQ'
            request.write_text('open\n')
            process = mock.Mock()
            process.poll.return_value = None
            with mock.patch.object(live['subprocess'],'Popen',return_value=process) as launch:
                with live['LiveArcadeBridge'](root,'dosbox',executable) as bridge:
                    bridge.tick(); launch.assert_not_called()
                    # Contenido de longitud distinta evita depender de resolucion del reloj FS.
                    request.write_text('open\n\n')
                    bridge.tick(); launch.assert_called_once()
                    self.assertTrue((folder/'LIVE.ON').exists())
                    command = launch.call_args.args[0]
                    self.assertIn('E:\\VIEW.EXE --live',command)
                    self.assertNotIn('--watch',command)
                    process.poll.return_value = 0
                    bridge.tick()
                    self.assertFalse((folder/'LIVE.ON').exists())
                    self.assertIsNone(bridge.process)
                process.terminate.assert_not_called()

    def test_live_bridge_close_request_and_launch_failure_remove_only_own_flag(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-ai-live-') as temporary:
            root = Path(temporary)
            executable = root/'NAVIA.EXE'
            executable.write_bytes(b'prueba')
            folder = root/'logs/ai'
            process = mock.Mock()
            process.poll.return_value = None
            with mock.patch.object(live['subprocess'],'Popen',return_value=process):
                with live['LiveArcadeBridge'](root,'dosbox',executable) as bridge:
                    (folder/'LIVE.REQ').write_text('open\n'); bridge.tick()
                    (folder/'LIVE.REQ').write_text('close\n'); bridge.tick()
                    self.assertFalse((folder/'LIVE.ON').exists())
            with mock.patch.object(live['subprocess'],'Popen',side_effect=OSError('fallo simulado')):
                with live['LiveArcadeBridge'](root,'dosbox',executable) as bridge:
                    (folder/'LIVE.REQ').write_text('open\n'); bridge.tick()
                    self.assertFalse((folder/'LIVE.ON').exists())
                    self.assertIn('fallo simulado',(folder/'LIVEHOST.LOG').read_text())

    def test_stale_lock_recovery_preserves_active_or_changed_lock(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-ai-lock-') as temporary:
            root = Path(temporary)
            folder = root/'logs/ai'
            folder.mkdir(parents=True)
            lock = folder/'NAVIA.LCK'
            checkpoint = folder/'NAVIA.Q'
            checkpoint.write_bytes(b'modelo conservado')
            lock.touch()
            with mock.patch.object(builder,'dosbox_processes_active',return_value=True):
                self.assertFalse(builder.recover_training_lock(root))
            self.assertTrue(lock.exists())
            def recreated():
                lock.write_bytes(b'otro propietario')
                return False
            with mock.patch.object(builder,'dosbox_processes_active',side_effect=recreated):
                self.assertFalse(builder.recover_training_lock(root))
            self.assertEqual(lock.read_bytes(),b'otro propietario')
            with mock.patch.object(builder,'dosbox_processes_active',return_value=False):
                self.assertTrue(builder.recover_training_lock(root))
            self.assertFalse(lock.exists())
            self.assertEqual(checkpoint.read_bytes(),b'modelo conservado')

    def test_lock_process_query_failure_never_means_no_writer(self):
        with mock.patch.object(builder.subprocess,'run',side_effect=subprocess.TimeoutExpired('powershell',10)):
            with self.assertRaisesRegex(RuntimeError,'bloqueo se conserva'):
                builder.dosbox_processes_active()

    def test_lock_recovery_requires_source_marker(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-ai-marker-') as temporary:
            source = Path(temporary)/'APP.CPP'
            source.write_text('// VSBOX_TRAINING_LOCK\n')
            self.assertFalse(builder.uses_training_lock(source))
            source.write_text('#define VSBOX_TRAINING_LOCK 1\n')
            self.assertTrue(builder.uses_training_lock(source))

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX') == '1', 'Requiere Turbo C/DOSBox local')
    def test_real_ai(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-ai-test-') as temporary:
            root = Path(temporary)
            (root/'logs/ai').mkdir(parents=True)
            (root/'models').mkdir()
            for source,target in (
                ('src/NAVIA.CPP','NAVIA.CPP'),('src/ARCADE.CPP','ARCADE.CPP'),
                ('src/NAVPOL.H','NAVPOL.H'),
                ('src/NAV3D.H','NAV3D.H'),
                ('src/NAVNET.H','NAVNET.H'),
                ('src/NAVKEY.H','NAVKEY.H'),
                ('src/NAVCAT.H','NAVCAT.H'),  # ARCADE incluido por el arnes tambien lo necesita.
                ('src/NAVDBG.H','NAVDBG.H'),  # Dependencia visual; no agrega casos de prueba.
                ('src/NAVFAST.H','NAVFAST.H'),
                ('src/NAVPAR.H','NAVPAR.H'),
                ('../../tests/fixtures/AITEST.CPP','AITEST.CPP'),('../../src/paint_polygons.c','PPOLY.C'),
                ('../../src/paint_polygons.h','PPOLY.H'),('models/nave.obj','models/nave.obj'),
                ('models/bala.obj','models/bala.obj'),('models/roca.obj','models/roca.obj'),
            ):
                shutil.copy2(ROOT/source,root/target)
            command = [builder.find_dosbox(),'-machine','vgaonly']
            if os.name == 'nt':
                command.append('-noconsole')
            steps = (
                'config -set "cpu cycles=100000"','t:','cd BIN',
                # Codigo far para el arnes y datos near iguales al entrenador real.
                'TCC.EXE -mm -DTEST_CONTROL_ONLY -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\AITEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\CONTROL.LOG',
                'cd ..','C:\\AITEST.EXE','copy A:\\logs\\AITEST.LOG A:\\logs\\AICTRL.LOG',
                'cd BIN',
                'TCC.EXE -mm -DTEST_TABLE_ONLY -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\AITEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                'cd ..','C:\\AITEST.EXE','copy A:\\logs\\AITEST.LOG A:\\logs\\AITABLE.LOG',
                'cd BIN',
                'TCC.EXE -mm -DTEST_NEURAL_ONLY -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\AITEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\NEURAL.LOG',
                'cd ..','C:\\AITEST.EXE','exit',
            )
            (root/'AITEST.BAT').write_bytes(('\r\n'.join(steps)+'\r\n').encode('ascii'))
            for value in (f'mount a "{root}"',f'mount c "{root}"',
                          f'mount t "{WORKSPACE/"TURBOC3"}"','C:\\AITEST.BAT'):
                command.extend(['-c',value])
            with (root/'logs/host.log').open('wb') as output:
                subprocess.run(command,cwd=root/'logs',stdout=output,stderr=output,check=True,timeout=50)
            build = (root/'logs/BUILD.LOG').read_text(encoding='cp437')
            report = root/'logs/AITEST.LOG'
            self.assertTrue(report.is_file(),build)
            self.assertTrue((root/'logs/AITABLE.LOG').exists(),build)
            self.assertTrue((root/'logs/AICTRL.LOG').exists(),(root/'logs/CONTROL.LOG').read_text())
            result = (root/'logs/AICTRL.LOG').read_text()+(root/'logs/AITABLE.LOG').read_text()+report.read_text()
            self.assertNotIn('FAIL',result,result+'\n'+build)
            self.assertIn('failures=0',result)
            self.assertEqual((root/'logs/ai/NAVIA.Q').stat().st_size,20200)
            saved = reader.checkpoint(root/'logs/ai/NAVIA.Q')
            self.assertTrue(saved['checksum_ok'])
            self.assertEqual((saved['version'],saved['states']),(2,504))
            self.assertEqual(saved['episodes'],7)
            neural = reader.checkpoint(root/'logs/ai/C104.Q')
            self.assertEqual((neural['version'],neural['hidden_layers'],neural['width'],neural['parameters']),(8,1,4,118))
            self.assertEqual(neural['episodes'],11)
            self.assertTrue(neural['checksum_ok'])
            largest = reader.checkpoint(root/'logs/ai/C316.Q')
            self.assertEqual((largest['hidden_layers'],largest['width'],largest['parameters']),(3,16,986))
            self.assertTrue(largest['checksum_ok'])
            self.assertFalse((root/'logs/ARCADE.DAT').exists())
            print(result.strip())


if __name__ == '__main__':
    unittest.main()
