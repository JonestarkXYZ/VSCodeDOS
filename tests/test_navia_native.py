# Python: ../environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Regresion del aprendiz nativo y contraste con ARCADE/Turbo C reales."""
import importlib.util
import argparse
import configparser
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
WORKSPACE = Path(__file__).resolve().parents[1]
ROOT = WORKSPACE/'projects/Arcade_IA'
sys.path.insert(0,str(WORKSPACE))
from projects.Arcade_IA.tools.ai.environment import Batch, EMPTY, ONLY_GREEN, ONLY_RED, ONLY_ARMORED
from projects.Arcade_IA.tools.ai.network import Learner, decode_dos, softsign, inverse_softsign
from projects.Arcade_IA.tools.ai import train as trainer



class NativeTests(unittest.TestCase):
    def test_short_sensor_profile_preserves_legacy_and_rejects_mixed_resume(self):
        # La misma roca fuera del alcance nuevo permanece visible en el antiguo.
        short=Batch(1,version=9); legacy=Batch(1,version=7)
        for env in (short,legacy):
            env.active[:]=False; env.active[0,0]=True
            env.rock[0,0]=(0,5,250); env.radius[0,0]=10
        self.assertEqual(short.inputs()[0,1],1)
        self.assertLess(legacy.inputs()[0,1],1)
        with self.assertRaisesRegex(ValueError,'sensor'):
            short.restore(legacy.snapshot())
        with self.assertRaises(ValueError): Batch(version=8)
        with tempfile.TemporaryDirectory(prefix='vsbox-sensors-') as tmp:
            folder=Path(tmp)
            for version,magic in ((5,b'NAVNN03'),(7,b'NAVNN05'),(9,b'NAVNN07')):
                learner=Learner(version=version); learner.export(folder/'CHECK.Q')
                raw=(folder/'CHECK.Q').read_bytes()
                self.assertEqual(raw[:7],magic)
                self.assertEqual(decode_dos(raw)[0]['version'],version)
                if version==7:
                    learner.save(folder/'LAST.npz')
                    before=(folder/'LAST.npz').read_bytes()
                    with self.assertRaises(ValueError):
                        trainer.train(argparse.Namespace(),configparser.ConfigParser()['DEFAULT'],folder)
                    self.assertEqual((folder/'LAST.npz').read_bytes(),before)

    def test_bounded_layers_parameters_and_bellman_units(self):
        # Limites reales en todos los tamanos, tambien con senales extremas.
        rng=np.random.default_rng(819)
        for hidden,width in ((1,4),(2,12),(3,16)):
            learner=Learner(hidden=hidden,width=width,capacity=128)
            for weights in learner.weights: weights[:]=rng.choice([-1,1],weights.shape)
            states=rng.uniform(-100,100,(128,32)).astype(np.float32)
            for values in learner.forward(states,cache=True):
                self.assertTrue(np.isfinite(values).all())
                self.assertLessEqual(float(np.abs(values).max()),1)
            states=np.clip(states,-1,1)
            learner.remember(states,np.arange(128)%10,rng.uniform(-20,30,128),states,np.zeros(128,bool))
            for _ in range(10): self.assertTrue(np.isfinite(learner.fit(32)))
            for weights in learner.weights: self.assertLessEqual(float(np.abs(weights).max()),1)
        values=np.array([-30,-8,-1,0,1,8,30],np.float32)/8
        np.testing.assert_allclose(inverse_softsign(softsign(values)),values,rtol=2e-6)
        # Q=4, r=.04 y gamma=.99 forman un punto fijo. Comprimir r+z
        # directamente en lugar de restaurar Q no cumpliria esta identidad.
        learner=Learner(hidden=1,width=4,capacity=128)
        for weights in learner.weights: weights[:]=0
        learner.weights[-1][:,-1]=.5; learner.target=[w.copy() for w in learner.weights]
        states=np.zeros((16,32),np.float32)
        learner.remember(states,np.zeros(16,int),np.full(16,.04),states,np.zeros(16,bool))
        learner.fit(16)
        for moment in learner.m: self.assertLess(float(np.abs(moment).max()),1e-7)

    def test_softsign_backprop_matches_numerical_gradient(self):
        # Terminales fijan el objetivo; diferencias finitas contrastan el
        # gradiente usado realmente por Adam, incluyendo capas y sesgos.
        learner=Learner(seed=72,hidden=2,width=4,capacity=128)
        rng=np.random.default_rng(8)
        states=rng.uniform(-1,1,(8,32)).astype(np.float32)
        actions=np.arange(8)%10; rewards=np.linspace(-4,4,8,dtype=np.float32)
        learner.remember(states,actions,rewards,states,np.ones(8,bool))
        expected={}
        reference=[w.astype(np.float64) for w in learner.weights]
        for layer,row,col in ((0,0,0),(0,1,32),(1,2,1),(2,0,4)):
            # Diferencias finitas en doble precision, sin ruido de float32
            # ni el error de un paso grande cerca del cero de softsign.
            weights=reference[layer]; original=weights[row,col]
            def loss():
                errors=learner.forward(states,weights=reference)[np.arange(8),actions]-softsign(rewards.astype(np.float64)/8)
                return float(np.mean(.5*errors*errors))
            weights[row,col]=original+.00001; plus=loss()
            weights[row,col]=original-.00001; minus=loss()
            weights[row,col]=original
            expected[layer,row,col]=(plus-minus)/.00002
        with patch.object(learner,'rng') as samples:
            samples.integers.return_value=np.arange(8)
            learner.fit(8)
        for (layer,row,col),gradient in expected.items():
            self.assertAlmostEqual(float(learner.m[layer][row,col])/.1,gradient,delta=2e-5)

    def test_legacy_checkpoint_is_preserved_and_bounded_export_rejects_bad_weights(self):
        import hashlib
        with tempfile.TemporaryDirectory(prefix='vsbox-range-') as tmp:
            folder=Path(tmp); legacy=Learner(version=5,capacity=128)
            legacy.weights[-1][:,-1]=3
            legacy.save(folder/'OLD.npz'); legacy.export(folder/'OLD.Q')
            before=hashlib.sha256((folder/'OLD.npz').read_bytes()).hexdigest()
            restored,_=Learner.load(folder/'OLD.npz')
            self.assertEqual(restored.version,5)
            np.testing.assert_array_equal(restored.forward(np.zeros((1,32))),3)
            self.assertEqual(decode_dos((folder/'OLD.Q').read_bytes())[0]['version'],5)
            shutil.copy2(folder/'OLD.npz',folder/'LAST.npz')
            with self.assertRaisesRegex(ValueError,'Modelo antiguo sin normalizar'):
                trainer.train(argparse.Namespace(),configparser.ConfigParser()['DEFAULT'],folder)
            self.assertEqual(hashlib.sha256((folder/'LAST.npz').read_bytes()).hexdigest(),before)
            bounded=Learner(); bounded.export(folder/'NEW.Q')
            original=(folder/'NEW.Q').read_bytes()
            bounded.weights[0][0,0]=1.01
            with self.assertRaises(ValueError): bounded.export(folder/'NEW.Q')
            self.assertEqual((folder/'NEW.Q').read_bytes(),original)
            self.assertEqual(hashlib.sha256((folder/'OLD.npz').read_bytes()).hexdigest(),before)

    def test_empty_episode_has_real_telemetry_no_spawns_and_waste_is_negative(self):
        env=Batch(2,seed=42)
        # Mas de diez segundos para comprobar que tampoco aparecen rocas al recargar.
        env.reset([0,1],[EMPTY,EMPTY],episode_seconds=20)
        data=env.inputs()
        np.testing.assert_array_equal(data[:,:8],np.ones((2,8)))
        np.testing.assert_array_equal(data[:,8:11],0)
        np.testing.assert_array_equal(data[:,19:23],0)
        np.testing.assert_array_equal(data[:,29:32],0)
        np.testing.assert_array_equal(data[:,13],1)  # Tres balas reales, no entradas anuladas.
        rewards=np.zeros(2)
        for _ in range(5):
            _,reward,_=env.step([0,1]); rewards+=reward
        self.assertEqual(env.shots[1],3); self.assertEqual(env.ammo[1],0)
        self.assertAlmostEqual(rewards[0],0,places=6)
        self.assertAlmostEqual(rewards[1],-.155,places=6)
        for _ in range(100): env.step([0,1])
        self.assertFalse(env.active.any())
        np.testing.assert_array_equal(env.score,0); np.testing.assert_array_equal(env.kills,0)
        np.testing.assert_array_equal(env.lives,3)

    def test_color_phases_restrict_initial_and_respawned_rocks(self):
        env=Batch(3,seed=12)
        modes=[ONLY_GREEN,ONLY_RED,ONLY_ARMORED]
        env.reset([0,1,2],modes)
        initial=env.rock.copy()
        for _ in range(4):
            np.testing.assert_array_equal(env.kind,np.repeat([[1],[0],[2]],10,axis=1))
            self.assertTrue(env.active.all())
            env.active[:]=False; env.respawn[:]=0
            env.step([0,0,0])
        self.assertFalse(np.array_equal(initial,env.rock))
        np.testing.assert_array_equal(env.scenario,modes)

    def test_curriculum_order_progress_and_one_random_seed(self):
        env=Batch(4,seed=3); curriculum=trainer.Curriculum(stage_steps=10,empty_seconds=.6)
        curriculum.enter(env)
        for mode in (EMPTY,ONLY_GREEN,ONLY_RED,ONLY_ARMORED):
            np.testing.assert_array_equal(env.scenario,mode)
            self.assertFalse(curriculum.advance(4)); self.assertFalse(curriculum.advance(4))
            self.assertTrue(curriculum.advance(4))  # Redondeo al lote de cuatro.
            with patch.object(trainer.secrets,'randbits',return_value=123456) as seed:
                curriculum.enter(env)
                self.assertEqual(seed.call_count,1 if curriculum.complete else 0)
        self.assertTrue(curriculum.complete); self.assertEqual(curriculum.random_seed,123456)
        np.testing.assert_array_equal(env.scenario,0)
        saved=curriculum.snapshot(); restored=trainer.Curriculum(10,.6,saved)
        self.assertEqual(restored.snapshot(),saved)
        self.assertFalse(restored.advance(100))
        self.assertEqual(restored.random_seed,123456)
        with self.assertRaises(ValueError): trainer.Curriculum(11,.6,saved)

    def test_curriculum_short_empty_episode_resets_before_ammo_reload(self):
        env=Batch(1); curriculum=trainer.Curriculum()
        curriculum.enter(env)
        for _ in range(16): _,_,done=env.step([1])
        self.assertFalse(done[0]); self.assertEqual(env.ammo[0],0)
        _,_,done=env.step([1]); self.assertTrue(done[0])
        curriculum.reset(env,[0]); self.assertEqual(env.ammo[0],3)
        self.assertEqual(env.ticks[0],0); self.assertFalse(env.active.any())
        # Escenas antiguas sin limites individuales siguen siendo compatibles.
        old=Batch(1).snapshot(); old['arrays'].pop('episode_ticks')
        restored=Batch(1); restored.restore(old)
        self.assertEqual(restored.episode_ticks[0],3000)

    def test_training_curriculum_resume_matches_uninterrupted_and_migrates(self):
        # Entrenador real, con evaluador fijo para aislar secuencia y persistencia.
        settings=configparser.ConfigParser()
        settings['training']=dict(seed='12',environments='4',replay_capacity='2048',
            learning_rate='.0003',steps='40',evaluate_every='10000',validation_episodes='2',
            batch_size='16',patience='1',auto_deploy='false',holdout_episodes='2',
            curriculum_steps='16',empty_episode_seconds='.6')
        def run(folder,steps):
            args=argparse.Namespace(environments=None,steps=steps,episodes=None,no_deploy=True)
            return trainer.train(args,settings['training'],folder)
        def quality(*args,**kwargs):
            return dict(utilities=[0,0],utility=0,seconds=60,points=0,death_rate=0,movement_changes=0)
        with tempfile.TemporaryDirectory(prefix='vsbox-curriculum-') as tmp, \
                patch.object(trainer,'evaluate',side_effect=quality):
            root=Path(tmp); full=root/'full'; split=root/'split'; old=root/'old'
            self.assertEqual(run(full,40),0)
            self.assertEqual(run(split,24),0)
            _,partial=Learner.load(split/'LAST.npz')
            self.assertEqual((partial['curriculum']['stage'],partial['curriculum']['decisions']),(1,8))
            self.assertEqual(run(split,16),0)
            a,ma=Learner.load(full/'LAST.npz'); b,mb=Learner.load(split/'LAST.npz')
            for name in ('states','next','actions','rewards','terminal'):
                np.testing.assert_array_equal(getattr(a,name),getattr(b,name))
            self.assertEqual(ma['environment'],mb['environment'])
            self.assertEqual(ma['curriculum'],mb['curriculum'])
            with patch.object(trainer.secrets,'randbits',return_value=2468) as seed:
                run(split,28); self.assertEqual(seed.call_count,1)
            _,mixed=Learner.load(split/'LAST.npz')
            self.assertEqual(mixed['curriculum']['stage'],4)
            self.assertEqual(mixed['curriculum']['random_seed'],2468)
            self.assertEqual(mixed['environment']['arrays']['scenario'],[0]*4)
            with patch.object(trainer.secrets,'randbits',side_effect=AssertionError('No resortea al reanudar')):
                run(split,4)
            # Checkpoint anterior: mantener pesos/replay y comenzar fase vacia una vez.
            prior=Learner(seed=12,capacity=2048)
            prior.remember(np.zeros((4,32)),np.zeros(4),np.zeros(4),np.zeros((4,32)),np.zeros(4,bool))
            prior.save(old/'LAST.npz',dict(environment=Batch(4).snapshot(),validation_count=2))
            run(old,4); migrated,meta=Learner.load(old/'LAST.npz')
            self.assertEqual(migrated.count,8); self.assertEqual(migrated.decisions,8)
            for left,right in zip(prior.weights,migrated.weights): np.testing.assert_array_equal(left,right)
            self.assertEqual(meta['curriculum']['stage'],0)
            self.assertEqual(meta['environment']['arrays']['scenario'],[EMPTY]*4)

    def test_exercises_have_physical_causality(self):
        env=Batch(8,seed=123)
        env.reset(np.arange(8),np.arange(8))
        self.assertEqual(env.kind[1,0],0)
        self.assertEqual(env.kind[2,0],1)
        self.assertEqual(env.kind[3,0],2)
        self.assertEqual(env.ammo[4],0)
        self.assertTrue(np.all(env.kills==0))
        env.active[:]=False; env.respawn[:]=9999
        for i in (1,2,3):
            env.active[i,0]=True; env.rock[i,0]=(0,5,80); env.radius[i,0]=15
        for _ in range(4): env.step(np.ones(8,int))
        self.assertEqual(env.kills[1],1)
        self.assertEqual(env.kills[2],1)
        self.assertEqual(env.kills[3],0)
        self.assertEqual(env.score[1],100)
        self.assertEqual(env.score[2],100)

    def test_continuous_distance_reload_and_stable_policy(self):
        env=Batch(1); env.active[:]=False; env.active[0,0]=True
        env.rock[0,0]=(0,5,100); env.radius[0,0]=15
        a=env.inputs(); env.rock[0,0,2]=110; b=env.inputs()
        self.assertNotEqual(a[0,1],b[0,1])
        env.ammo[:]=0; env.reload[:]=9
        self.assertAlmostEqual(float(env.inputs()[0,14]),.1,places=6)
        nn=Learner(); self.assertTrue(np.all(nn.actions_for(np.repeat(a,20,axis=0))==0))

    def test_full_resume_and_corruption(self):
        learner=Learner(capacity=128)
        rng=np.random.default_rng(6); states=rng.uniform(-1,1,(128,32)).astype(np.float32)
        learner.remember(states,np.arange(128)%10,np.ones(128),states*.9,np.arange(128)%4==0)
        for _ in range(3): learner.fit(32)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); learner.save(folder/'LAST.npz',{'test':True})
            loaded,extra=Learner.load(folder/'LAST.npz')
            self.assertTrue(extra['test']); self.assertEqual(loaded.count,128)
            learner.fit(32); loaded.fit(32)
            for a,b in zip(learner.weights,loaded.weights): np.testing.assert_array_equal(a,b)
            learner.export(folder/'TEST.Q'); data=(folder/'TEST.Q').read_bytes()
            info,_=decode_dos(data); self.assertEqual(info['parameters'],970)
            import runpy
            reader=runpy.run_path(str(ROOT/'tools/windows/train_arcade_ai.py'))
            self.assertTrue(reader['checkpoint'](folder/'TEST.Q')['checksum_ok'])
            broken=bytearray(data); broken[-1]^=1
            with self.assertRaises(ValueError): decode_dos(broken)

    def test_environment_resume_keeps_next_transition(self):
        env=Batch(4,seed=99); env.step([1,2,3,4])
        saved=env.snapshot(); restored=Batch(4,seed=1); restored.restore(saved)
        for _ in range(6):
            a=env.step([2,3,1,4]); b=restored.step([2,3,1,4])
            for left,right in zip(a,b): np.testing.assert_array_equal(left,right)

    def test_explicit_native_mode_bypasses_dosbox_and_selector(self):
        from unittest.mock import patch
        spec=importlib.util.spec_from_file_location('native_build_entry',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with patch.object(sys,'argv',['build.py','projects/Arcade_IA/src/NAVIA.CPP','--native']),\
             patch.object(builder.runpy,'run_path',return_value={'main':lambda argv: 23}) as native,\
             patch.object(builder,'find_dosbox',side_effect=AssertionError('No debe abrir DOSBox')):
            self.assertEqual(builder.main(),23)
            self.assertTrue(Path(native.call_args.args[0]).as_posix().endswith('tools/ai/train.py'))

    @unittest.skipUnless(os.name == 'nt','El supervisor visual es Windows')
    def test_default_cpp_launch_uses_visual_adapter(self):
        # Ejecutar el CPP conserva el formulario DOS aunque tenga marca nativa.
        spec=importlib.util.spec_from_file_location('visual_build_entry',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with patch.object(sys,'argv',['build.py','projects/Arcade_IA/src/NAVIA.CPP']),\
             patch.object(builder.runpy,'run_path',return_value={'run_navia_build':lambda *args: 24}) as visual,\
             patch.object(builder,'prepare_config'),\
             patch.object(builder,'find_dosbox',return_value='DOSBox.exe'):
            self.assertEqual(builder.main(),24)
            self.assertTrue(Path(visual.call_args.args[0]).as_posix().endswith('tools/windows/live_arcade.py'))

    def test_medium_code_model_is_explicit_and_cleared_for_other_sources(self):
        spec=importlib.util.spec_from_file_location('medium_build_entry',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        source=ROOT/'src/NAVIA.CPP'
        self.assertIn('set VSBOX_CFLAGS=-mm',builder.build_command('dosbox',source,source,True,False))
        with tempfile.TemporaryDirectory(prefix='vsbox-memory-model-') as tmp:
            plain=Path(tmp)/'PLAIN.C'; plain.write_text('// VSBOX_MEDIUM_MODEL 1\n')
            command=builder.build_command('dosbox',plain,plain,True,False)
            self.assertIn('set VSBOX_CFLAGS=',command)
            self.assertNotIn('set VSBOX_CFLAGS=-mm',command)

    def test_public_sources_include_inference_but_not_selection(self):
        spec=importlib.util.spec_from_file_location('native_release',WORKSPACE/'tools/release.py')
        release=importlib.util.module_from_spec(spec); spec.loader.exec_module(release)
        self.assertFalse(release.blocked_path('projects/Arcade_IA/src/NAVFAST.H'))
        self.assertTrue(release.blocked_path('test/historical/DATA.CPP'))
        self.assertTrue(release.blocked_path('projects/Arcade_IA/config/NAVIA.CFG'))

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX')=='1','Requiere Turbo C/DOSBox')
    def test_dos_physics_sensors_and_forward(self):
        # Contrastar tambien lectores antiguos; cada version conserva su fisica.
        for version in (5,7,9):
            with self.subTest(version=version): self.check_dos_profile(version)

    def check_dos_profile(self,version):
        spec=importlib.util.spec_from_file_location('native_builder',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory(prefix='vsbox-native-test-') as tmp:
            folder=Path(tmp); (folder/'logs/ai').mkdir(parents=True)
            (folder/'config').mkdir(); (folder/'models').mkdir()
            for name in ('ARCADE.CPP','NAVPOL.H','NAVNET.H','NAVFAST.H','NAVKEY.H','NAVCAT.H','NAVDBG.H'):
                shutil.copy2(ROOT/'src'/name,folder/name)
            for source,name in [('../../src/paint_polygons.c','PPOLY.C'),('../../src/paint_polygons.h','PPOLY.H'),
                                ('../../tests/fixtures/FASTTEST.CPP','FASTTEST.CPP')]: shutil.copy2(ROOT/source,folder/name)
            learner=Learner(seed=8,version=version)
            learner.weights[-1][:]=learner.rng.uniform(-.4,.4,learner.weights[-1].shape)
            learner.export(folder/f'logs/ai/NAVIA{version}.Q')
            (folder/'config/NAVIA.CFG').write_text(f'{version}\n')
            config=folder/'DOS.CONF'; config.write_text('[sdl]\nfullscreen=false\n[dosbox]\nmachine=vgaonly\n[cpu]\ncycles=fixed 300000\n')
            command=[builder.find_dosbox(),'-conf',str(config)]
            if os.name=='nt': command+=['-noconsole']
            for value in [f'mount a "{folder}"', f'mount c "{folder}"',f'mount t "{WORKSPACE/"TURBOC3"}"','t:','cd BIN',
                          'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\FASTTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.LOG',
                          'cd ..','C:\\FASTTEST.EXE','exit']: command+=['-c',value]
            with (folder/'HOST.LOG').open('wb') as log:
                subprocess.run(command,cwd=folder,stdout=log,stderr=log,timeout=40,check=True)
            report=folder/'logs/FASTTEST.LOG'
            self.assertTrue(report.exists(),(folder/'logs/BUILD.LOG').read_text())
            lines=report.read_text().splitlines(); self.assertEqual(lines[-1],'OK')
            env=Batch(1,version=version)
            for line in lines[:-1]:
                fields=line.split(); case,step=map(int,fields[1:3])
                if fields[0]=='P':
                    if step==0:
                        env.reset([0]); env.active[:]=False; env.respawn[:]=9999
                        if case!=3:
                            env.active[0,0]=True; env.rock[0,0]=(104 if case==4 else 0,5,25 if case==5 else 80 if case==1 else 120)
                            env.radius[0,0]=15; env.kind[0,0]=1 if case==1 else 2 if case==2 else 0
                        if case==1: env.ammo[:]=1
                        if case==3: env.ammo[:]=0; env.reload[:]=9.9
                        if case==4: env.ship[0,0]=104
                    inputs=env.inputs(); expected=np.array(list(map(float,fields[4:36])))
                    np.testing.assert_allclose(inputs[0],expected,atol=2e-6,rtol=2e-5,err_msg=f'sensores {case}/{step}')
                    np.testing.assert_allclose(learner.forward(inputs)[0],np.array(list(map(float,fields[36:]))),atol=3e-6,rtol=3e-5)
                    self.assertEqual(learner.actions_for(inputs)[0],int(fields[3]))
                    env.step([4 if case==4 else 0 if case==5 else 1])
                else:
                    actual=[env.ship[0,0],env.ship[0,2],env.lives[0],env.kills[0],env.score[0],env.ammo[0],env.shots[0],env.empty[0],env.cooldown[0],env.reload[0],env.invulnerable[0]]
                    np.testing.assert_allclose(actual,list(map(float,fields[3:])),atol=3e-5,rtol=2e-5,err_msg=f'fisica {case}/{step}')


if __name__=='__main__': unittest.main()
