"""Contrato 3D nuevo: geometria, fisica, aprendizaje, persistencia e inferencia DOS."""
from pathlib import Path
import importlib.util
import configparser
import contextlib
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
from projects.Arcade_IA.tools.ai.flight_environment import FlightBatch, F, ray_entries
from projects.Arcade_IA.tools.ai.flight_network import FlightLearner, LEGAL_MASKS
from projects.Arcade_IA.tools.ai.sector_network import SectorLearner, decode_keys
from projects.Arcade_IA.tools.ai.model_catalog import checkpoint_bytes
from projects.Arcade_IA.tools.ai.train_flight import evaluate
from projects.Arcade_IA.tools.ai.train_flight import main as flight_main
from projects.Arcade_IA.tools.ai import train_flight, model_catalog

WORKSPACE=Path(__file__).resolve().parents[1]
ROOT=WORKSPACE/'projects/Arcade_IA'


class FlightTests(unittest.TestCase):
    def quiet(self,count=1,version=14):
        env=FlightBatch(count,version=version); env.active[:]=False; env.respawn[:]=9999
        env.life_wait[:]=env.energy_wait[:]=9999
        return env

    def test_full_3d_ray_and_target_occlusion(self):
        env=self.quiet(); env.active[0,0]=True; env.radius[0,0]=15; env.kind[0,0]=2
        for position,visible in (((0,100,0),True),((0,100,50),False),((0,-100,0),False)):
            env.rock[0,0]=position; data=env.inputs()[0]
            self.assertEqual(data[0]>-1,visible)
        # Alerta de ala no equivale a apuntar: el rayo fino central sigue libre.
        env.rock[0,0]=(35,100,0); data=env.inputs()[0]
        self.assertGreater(data[4],-1); self.assertEqual(data[45],-1)
        env.rock[0,0]=(0,100,0); env.active[0,1]=True
        env.rock[0,1]=(0,200,0); env.radius[0,1]=15; env.kind[0,1]=0
        self.assertEqual(env.inputs()[0,45],.5)  # El blindado oculta la roja lejana.
        self.assertEqual(ray_entries([26,0,0],[0,1,0],26),0)
        self.assertAlmostEqual(float(ray_entries([15,50,0],[0,1,0],15)),50)
        self.assertTrue(np.isinf(ray_entries([15.001,50,0],[0,1,0],15)))

    def test_diagonal_circle_shield_and_pickups(self):
        env=self.quiet(); env.step([9])
        self.assertAlmostEqual(float(np.linalg.norm(env.ship[0])),12,places=4)
        self.assertEqual(env.ship[0,1],0)
        env.ship[0]=(119,0,0); env.step([8]); self.assertAlmostEqual(env.ship[0,0],120,places=4)
        env=self.quiet(); env.active[0,:2]=True; env.rock[0,:2]=0; env.radius[0,:2]=15
        env.kind[0,:2]=2; env.step([32])
        self.assertEqual(env.absorbed[0],1); self.assertEqual(env.hits[0],1)
        self.assertEqual(env.lives[0],2); self.assertFalse(env.charged[0])
        env.energy_active[0]=True; env.energy[0]=env.ship[0]; env.step([0])
        self.assertTrue(env.charged[0]); self.assertFalse(env.shield[0])
        env.life_active[0]=True; env.life[0]=env.ship[0]; env.step([0]); self.assertEqual(env.lives[0],3)

    def test_replay_gradient_export_and_exact_resume(self):
        env=FlightBatch(16,shaping=True); env.reset(np.arange(16),lessons=np.arange(16)%5)
        learner=FlightLearner(capacity=128,hidden=2,width=8)
        for unused in range(8):
            states=env.inputs(); actions=learner.actions_for(states,1)
            future,reward,done=env.step(actions); learner.remember(states,actions,reward,future,done)
        before=[w.copy() for w in learner.weights]
        self.assertTrue(np.isfinite(learner.fit(32)))
        self.assertTrue(any(not np.array_equal(a,b) for a,b in zip(before,learner.weights)))
        self.assertTrue(np.isin(learner.actions_for(env.inputs(),1),LEGAL_MASKS).all())
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); learner.save(folder/'LAST.npz',{'environment':env.snapshot()})
            learner.export(folder/'TEST.Q'); self.assertEqual(checkpoint_bytes(folder/'LAST.npz'),(folder/'TEST.Q').read_bytes())
            self.assertEqual(decode_keys((folder/'TEST.Q').read_bytes())[0]['version'],14)
            restored,extra=FlightLearner.load(folder/'LAST.npz'); other=FlightBatch(16,shaping=True); other.restore(extra['environment'])
            for unused in range(3):
                a=learner.actions_for(env.inputs(),.25); b=restored.actions_for(other.inputs(),.25)
                np.testing.assert_array_equal(a,b)
                for x,y in zip(env.step(a),other.step(b)): np.testing.assert_array_equal(x,y)
                self.assertEqual(learner.fit(32),restored.fit(32))
            old=SectorLearner(version=13,capacity=128); old.export(folder/'OLD.Q')
            with self.assertRaises(ValueError): FlightLearner.import_dos(folder/'OLD.Q')
        # Evaluar no cambia pesos, RNG ni contadores del aprendiz.
        snapshot=repr(learner.rng.bit_generator.state); decisions=learner.decisions
        result=evaluate(learner,2,lesson=1)
        self.assertEqual(result['episodes'],2); self.assertEqual(repr(learner.rng.bit_generator.state),snapshot)
        self.assertEqual(learner.decisions,decisions)

    def test_time_limit_saves_and_next_session_continues(self):
        # El reloj debe detener steps=0 y dejar un checkpoint utilizable.
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); config=configparser.ConfigParser()
            config.read(ROOT/'config/navia.ini',encoding='utf-8')
            settings=config['native14']
            for key,value in dict(time_hours='.00001',environments='4',replay_capacity='128',
                                  batch_size='32',warmup_decisions='128',evaluate_every='100000').items(): settings[key]=value
            ini=folder/'navia.ini'
            with ini.open('w',encoding='utf-8') as stream: config.write(stream)
            args=['--native-v14','--config',str(ini),'--folder',str(folder),'--no-deploy']
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(flight_main([*args,'--new']),0)
            status=json.loads((folder/'STATUS.json').read_text())
            self.assertEqual(status['state'],'finished'); self.assertEqual(status['reason'],'tiempo cumplido')
            first=status['decisions']; FlightLearner.load(folder/'LAST.npz')
            settings['time_hours']='0'
            with ini.open('w',encoding='utf-8') as stream: config.write(stream)
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(flight_main([*args,'--resume','--steps','128']),0)
            status=json.loads((folder/'STATUS.json').read_text())
            self.assertEqual(status['origin'],'continuacion'); self.assertEqual(status['decisions'],first+128)

    def test_latest_training_is_published_and_selected_without_touching_user_models(self):
        # Redirigir las dos raices: el catalogo y PLAY.CFG de prueba son desechables.
        for version in (14,15):
            self.check_catalog_profile(version)

    def check_catalog_profile(self,version):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'config').mkdir()
            config=configparser.ConfigParser(); config.read(ROOT/'config/navia.ini',encoding='utf-8')
            settings=config[f'native{version}']
            for key,value in dict(environments='4',replay_capacity='128',batch_size='32',warmup_decisions='128').items(): settings[key]=value
            ini=root/'config/navia.ini'
            with ini.open('w',encoding='utf-8') as stream: config.write(stream)
            folder=root/f'logs/ai/native{version}'
            with patch.object(train_flight,'ROOT',root),patch.object(model_catalog,'ROOT',root),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(flight_main([f'--native-v{version}','--new','--steps','128','--config',str(ini),'--folder',str(folder)]),0)
            name=(root/'logs/ai/PLAY.CFG').read_text().strip()
            selected=(root/'logs/ai/MODELS'/name).read_bytes()
            self.assertEqual(selected,(folder/'LAST.Q').read_bytes())
            self.assertEqual(decode_keys(selected)[0]['version'],version)
            self.assertEqual((root/'config/NAVIA.CFG').read_text().strip(),str(version))

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX')=='1','Requiere Turbo C/DOSBox')
    def test_dos_sensors_physics_forward_and_catalog(self):
        for version in (14,15):
            with self.subTest(version=version): self.check_dos_profile(version)

    def check_dos_profile(self,version):
        spec=importlib.util.spec_from_file_location('flight_builder',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory(prefix='vsbox-p14-') as tmp:
            folder=Path(tmp); (folder/'models').mkdir(); (folder/'logs/ai/MODELS').mkdir(parents=True)
            for path in (ROOT/'src').glob('NAV*.H'): shutil.copy2(path,folder/path.name)
            for source,name in ((ROOT/'src/ARCADE.CPP','ARCADE.CPP'),(WORKSPACE/'src/paint_polygons.h','PPOLY.H'),
                                (WORKSPACE/'src/paint_polygons.c','PPOLY.C'),(WORKSPACE/'tests/fixtures/FL3TEST.CPP','FL3TEST.CPP'),
                                (ROOT/'models/roca.obj','models/roca.obj')): shutil.copy2(source,folder/name)
            learner=FlightLearner(hidden=3,width=16,capacity=128,version=version)
            input_count=learner.states.shape[1]
            learner.weights[-1][:]=learner.rng.uniform(-.5,.5,learner.weights[-1].shape); learner.project()
            learner.export(folder/'MODEL.Q'); shutil.copy2(folder/'MODEL.Q',folder/'logs/ai/MODELS/PTEST.Q')
            batch=['t:','cd BIN','TCC -mm -O -Z -d -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\FL3TEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\BUILD.LOG',
                   'cd ..','C:\\FL3TEST.EXE','exit']
            (folder/'RUN.BAT').write_bytes(('\r\n'.join(batch)+'\r\n').encode('ascii'))
            command=[builder.find_dosbox(),'-noconsole']
            for item in (f'mount a "{folder}"',f'mount c "{folder}"',f'mount t "{WORKSPACE / "TURBOC3"}"',
                         'config -set "cpu cycles=300000"','C:\\RUN.BAT'): command+=['-c',item]
            with (folder/'HOST.LOG').open('wb') as out: subprocess.run(command,cwd=folder,stdout=out,stderr=out,timeout=35,check=True)
            log=folder/'FL3.LOG'; self.assertTrue(log.exists(),(folder/'BUILD.LOG').read_text())
            lines=log.read_text().splitlines(); self.assertEqual(lines[-1],'OK',log.read_text())
            for line in lines[:-1]:
                fields=line.split(); case,step=map(int,fields[1:3])
                if fields[0]=='I':
                    if step==0:
                        env=self.quiet(version=version); env.active[0,0]=case!=7; env.radius[0,0]=15; env.kind[0,0]=2
                        env.rock[0,0]=(26 if case==1 else 35 if case==2 else 45 if case==4 else 0,
                                       0 if case in (1,6) else -80 if case==3 else 130 if case==4 else 100,
                                       35 if case==5 else -40 if case==4 else 0)
                        if case==8: env.kind[0,0]=0
                        if case in (9,10):
                            env.active[0,0]=False
                            getattr(env,'life_active' if case==9 else 'energy_active')[0]=True
                            getattr(env,'life' if case==9 else 'energy')[0]=(0,3,0)
                            if case==9: env.lives[0]=1
                            else: env.charged[0]=False
                        if case==11: env.active[:]=False; env.ship[0,0]=119
                        if case>=12:
                            env.rock[0,0]=(20,30,20)
                            if case==13: env.rock[0,0]=(48,0,0)
                            if case==14:
                                env.rock[0,0]=(10,30,0); env.rock[0,1]=(-10,30,0)
                                env.radius[0,1]=15; env.kind[0,1]=2; env.active[0,1]=True
                    inputs=env.inputs(); np.testing.assert_allclose(inputs[0],list(map(float,fields[4:4+input_count])),atol=3e-6,rtol=3e-5,err_msg=f'inputs {case}/{step}')
                    np.testing.assert_allclose(learner.forward(inputs)[0,:6],list(map(float,fields[4+input_count:])),atol=3e-6,rtol=3e-5)
                    self.assertEqual(learner.actions_for(inputs)[0],int(fields[3]))
                    env.step([32 if case==6 else 16 if case==8 else 9 if case==11 else 5 if case==4 else 0])
                else:
                    actual=[env.ship[0,0],env.ship[0,2],env.lives[0],env.kills[0],env.score[0],env.ammo[0],env.shots[0],env.hits[0],
                            env.cooldown[0],env.reload[0],env.invulnerable[0],env.charged[0],env.shield[0],env.follow[0,0],env.follow[0,1]]
                    np.testing.assert_allclose(actual,list(map(float,fields[3:])),atol=4e-5,rtol=3e-5,err_msg=f'physics {case}/{step}')


if __name__=='__main__': unittest.main()
