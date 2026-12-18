# Python: Windows=../environments/windows/venv/Scripts/python.exe | Linux=../environments/linux/venv/bin/python
"""Varias instancias DOS reales, con colas y modelo en un montaje temporal."""
from contextlib import ExitStack
import importlib.util
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import time
import unittest

WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = WORKSPACE/'projects/Arcade_IA'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


builder = load('parallel_builder',WORKSPACE/'tools/build.py')
reader = load('parallel_reader',ROOT/'tools/windows/train_arcade_ai.py')
adapter = runpy.run_path(str(ROOT/'tools/windows/live_arcade.py'))


class ParallelArcadeTests(unittest.TestCase):
    """Comprueba contribuciones exactas, no solo que abran varios procesos."""

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX') == '1','Requiere Turbo C y DOSBox')
    def test_durable_acknowledgement_and_transaction_recovery(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-par-transaction-') as temporary:
            root = Path(temporary)
            (root/'logs/ai').mkdir(parents=True)
            for name in ('NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAVNET.H','NAVPAR.H','NAVFAST.H'):
                shutil.copy2(ROOT/'src'/name,root/name)
            shutil.copy2(ROOT/'../../tests/fixtures/PARTEST.CPP',root/'PARTEST.CPP')
            shutil.copy2(WORKSPACE/'src/paint_polygons.c',root/'PPOLY.C')
            shutil.copy2(WORKSPACE/'src/paint_polygons.h',root/'PPOLY.H')
            command = [builder.find_dosbox(),'-noconsole','-machine','vgaonly']
            for value in ('config -set "cpu cycles=100000"',f'mount a "{root}"', f'mount c "{root}"',
                          f'mount t "{WORKSPACE / "TURBOC3"}"','t:','cd BIN',
                          'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\PARTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                          'cd ..','C:\\PARTEST.EXE','exit'):
                command.extend(['-c',value])
            with (root/'logs/HOST.LOG').open('wb') as output:
                subprocess.run(command,cwd=root,stdout=output,stderr=output,check=True,timeout=30)
            report = root/'logs/PARTEST.LOG'
            self.assertTrue(report.exists(),(root/'logs/BUILD.LOG').read_text(encoding='cp437'))
            result = report.read_text()
            self.assertNotIn('FAIL',result,result)
            self.assertIn('failures=0',result)
            self.assertEqual(reader.checkpoint(root/'logs/ai/NAVIA.Q')['episodes'],9)
            print(result.strip())

    @unittest.skipUnless(os.name == 'nt','Sesiones del lanzador Windows')
    def test_sessions_are_independent_and_preserve_pending_experiences(self):
        with tempfile.TemporaryDirectory(prefix='vsbox-session-') as temporary:
            root = Path(temporary)
            with adapter['ParallelSession'](root) as first, adapter['ParallelSession'](root) as second:
                self.assertNotEqual(first.slot,second.slot)
                self.assertNotEqual(first.folder,second.folder)
                self.assertIn(f'set NAVIA_SLOT={second.slot}',second.command(['dosbox']))
                pending = second.folder/'READY.DAT'
                pending.write_bytes(b'pendiente: conservar')
                second_folder = second.folder
            self.assertEqual(pending.read_bytes(),b'pendiente: conservar')
            self.assertFalse((second_folder/'HOST.LCK').exists())
            with adapter['ParallelSession'](root) as third:
                self.assertNotEqual(third.folder,second_folder)
                (third.folder/'NEXT.DAT').write_bytes(b'segundo lote: conservar')
                third_folder = third.folder
            with adapter['ParallelSession'](root) as fourth:
                self.assertNotEqual(fourth.folder,third_folder)

    @unittest.skipUnless(os.name == 'nt' and os.environ.get('VSBOX_TEST_DOSBOX') == '1',
                         'Requiere Windows, Turbo C y DOSBox')
    def test_two_actors_contribute_to_one_learner(self):
        self.run_parallel_case(2,1,4,30,8)

    @unittest.skipUnless(os.name == 'nt' and os.environ.get('VSBOX_TEST_DOSBOX') == '1',
                         'Requiere Windows, Turbo C y DOSBox')
    def test_five_actors_share_largest_network(self):
        # La red maxima tarda mas en leer; seis DOSBox ejercitan contencion real.
        self.run_parallel_case(5,3,16,30,12)

    @unittest.skipUnless(os.name == 'nt' and os.environ.get('VSBOX_TEST_DOSBOX') == '1',
                         'Requiere Windows, Turbo C y DOSBox')
    def test_stop_drains_published_and_partial_buffers(self):
        self.run_parallel_case(2,1,4,10000,10000,stop=True)

    def run_parallel_case(self, actor_count, hidden, width, own_limit, actor_limit, stop=False):
        with tempfile.TemporaryDirectory(prefix='vsbox-parallel-') as temporary, ExitStack() as stack:
            root = Path(temporary)
            (root/'logs/ai').mkdir(parents=True)
            shutil.copytree(ROOT/'models',root/'models')
            for name in ('NAVIA.CPP','ARCADE.CPP','NAVPOL.H','NAVNET.H','NAVPAR.H','NAVFAST.H'):
                shutil.copy2(ROOT/'src'/name,root/name)
            for name, target in (('paint_polygons.c','PPOLY.C'),('paint_polygons.h','PPOLY.H')):
                shutil.copy2(WORKSPACE/'src'/name,root/target)
            config = root/'TEST.CONF'
            config.write_text('[sdl]\nfullscreen=false\nautolock=false\noutput=surface\n'
                              '[dosbox]\nmachine=vgaonly\n[cpu]\ncycles=fixed 300000\n',encoding='ascii')
            base = [builder.find_dosbox(),'-noconsole','-conf',str(config)]
            for command in (f'mount a "{root}"', f'mount c "{root}"',f'mount t "{WORKSPACE / "TURBOC3"}"','t:'):
                base += ['-c',command]
            output = stack.enter_context((root/'logs/HOST.LOG').open('wb'))
            subprocess.run(base+['-c','cd BIN','-c',
                'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\NAVIA.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                '-c','exit'],cwd=root,stdout=output,stderr=output,check=True,timeout=40)
            self.assertTrue((root/'NAVIA.EXE').exists(),(root/'logs/BUILD.LOG').read_text(encoding='cp437'))
            (root/'logs/ai/NET.CFG').write_text(f'{hidden} {width}\n')
            processes = []
            sessions = []

            def reserve_session():
                session = stack.enter_context(adapter['ParallelSession'](root))
                sessions.append(session)
                return session

            def start(episodes, session):
                command = base+['-c',f'C:\\NAVIA.EXE --train {episodes} > C:\\logs\\ai\\W{session.slot:02d}\\RUN.LOG','-c','exit']
                process = subprocess.Popen(session.command(command),cwd=session.folder,stdout=output,stderr=output)
                processes.append(process)
                return process

            try:
                owner_session = reserve_session()
                actor_sessions = [reserve_session() for unused in range(actor_count)]
                # Barrera de arranque del montaje de prueba: con escenas vacias
                # el lote puede acabar antes de que Windows abra las otras ventanas.
                # Sus HOST.LCK ya son reales; parallelJoin reemplaza ACTOR.ON.
                for session in actor_sessions:
                    (session.folder/'ACTOR.ON').write_text(f'{session.token}\n')
                owner = start(own_limit, owner_session)
                deadline = time.monotonic()+10
                while not (root/'logs/ai/COORD.DAT').exists():
                    self.assertIsNone(owner.poll(),'El coordinador termino antes de publicar.')
                    self.assertLess(time.monotonic(),deadline,'No se publico el coordinador.')
                    time.sleep(.03)
                actors = [start(actor_limit, session) for session in actor_sessions]
                if stop:
                    # Solicitar parada mientras los actores aun tienen lotes en vuelo.
                    deadline = time.monotonic()+15
                    while not list(root.glob('logs/ai/W??/READY.DAT')):
                        self.assertIsNone(owner.poll())
                        self.assertLess(time.monotonic(),deadline)
                        time.sleep(.02)
                    (root/'logs/ai/STOP.AI').write_text('parada de prueba\n')
                for process in actors:
                    self.assertEqual(process.wait(timeout=90),0)
                self.assertEqual(owner.wait(timeout=60),0)
                reports = [(session.folder/'RUN.LOG').read_text(encoding='cp437') for session in sessions]
                for report in reports:
                    self.assertIn('Guardados ',report,report)
                actor_experiences = actor_episodes = 0
                for report in reports[1:]:
                    match = re.search(r'PARALELO rol=ACTOR sesion=\d+ propios=(\d+) importados=0 experiencias=(\d+)',report)
                    self.assertIsNotNone(match,report)
                    actor_episodes += int(match[1])
                    if stop:
                        self.assertLess(int(match[1]),actor_limit)
                    else:
                        self.assertEqual(int(match[1]),actor_limit)
                    experiences = int(match[2]); actor_experiences += experiences
                    batches = re.search(r'LOTES enviados=(\d+) sincronizaciones=(\d+) umbral=100',report)
                    self.assertIsNotNone(batches,report)
                    self.assertEqual(int(batches[1]),int(batches[2]),report)
                    self.assertLessEqual(int(batches[1]),(experiences+99)//100,report)
                coordinator = re.search(r'PARALELO rol=COORD sesion=\d+ propios=(\d+) importados=(\d+) experiencias=0 remotas=(\d+) global=(\d+)',reports[0])
                self.assertIsNotNone(coordinator,reports[0])
                own, imported, remote, total = map(int,coordinator.groups())
                if stop:
                    self.assertLess(own,own_limit)
                else:
                    self.assertEqual(own,own_limit)
                self.assertEqual(imported,actor_episodes)
                self.assertEqual(remote,actor_experiences)
                self.assertEqual(total,own+actor_episodes)
                saved = reader.checkpoint(root/f'logs/ai/C{hidden}{width:02d}.Q')
                self.assertEqual(saved['episodes'],total)
                rows = (root/f'logs/ai/C{hidden}{width:02d}.LOG').read_text().splitlines()
                self.assertEqual([int(row.split(',')[0]) for row in rows],list(range(1,total+1)))
                self.assertFalse((root/'logs/ai/NAVIA.LCK').exists())
                self.assertFalse(list(root.glob('logs/ai/W??/READY.DAT')))
                self.assertFalse((root/'logs/ARCADE.DAT').exists())
                print(f'paralelo: propios={own} importados={imported} total={total} experiencias_actores={remote}')
            finally:
                for process in processes:
                    if process.poll() is None:
                        process.terminate(); process.wait(timeout=5)


if __name__ == '__main__':
    unittest.main()

