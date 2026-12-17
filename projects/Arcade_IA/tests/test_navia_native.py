# Python: ../../../environments/windows/venv/Scripts/python.exe (Linux: venv/bin/python).
"""Regresion del aprendiz nativo y contraste con ARCADE/Turbo C reales."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
WORKSPACE=ROOT.parents[1]
sys.path.insert(0,str(WORKSPACE))
from projects.Arcade_IA.tools.ai.environment import Batch
from projects.Arcade_IA.tools.ai.network import Learner, decode_dos



class NativeTests(unittest.TestCase):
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

    def test_native_marker_bypasses_dosbox_and_selector(self):
        from unittest.mock import patch
        spec=importlib.util.spec_from_file_location('native_build_entry',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with patch.object(sys,'argv',['build.py','projects/Arcade_IA/src/NAVIA.CPP']),\
             patch.object(builder.runpy,'run_path',return_value={'main':lambda argv: 23}) as native,\
             patch.object(builder,'find_dosbox',side_effect=AssertionError('No debe abrir DOSBox')):
            self.assertEqual(builder.main(),23)
            self.assertTrue(Path(native.call_args.args[0]).as_posix().endswith('tools/ai/train.py'))

    def test_public_sources_include_inference_but_not_selection(self):
        spec=importlib.util.spec_from_file_location('native_release',WORKSPACE/'tools/release.py')
        release=importlib.util.module_from_spec(spec); spec.loader.exec_module(release)
        self.assertFalse(release.blocked_path('projects/Arcade_IA/src/NAVFAST.H'))
        self.assertTrue(release.blocked_path('test/historical/DATA.CPP'))
        self.assertTrue(release.blocked_path('projects/Arcade_IA/config/NAVIA.CFG'))

    @unittest.skipUnless(os.environ.get('VSBOX_TEST_DOSBOX')=='1','Requiere Turbo C/DOSBox')
    def test_dos_physics_sensors_and_forward(self):
        spec=importlib.util.spec_from_file_location('native_builder',WORKSPACE/'tools/build.py')
        builder=importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)
        with tempfile.TemporaryDirectory(prefix='vsbox-native-test-') as tmp:
            folder=Path(tmp); (folder/'logs/ai').mkdir(parents=True)
            (folder/'config').mkdir(); (folder/'models').mkdir()
            for name in ('ARCADE.CPP','NAVPOL.H','NAVNET.H','NAVFAST.H'):
                shutil.copy2(ROOT/'src'/name,folder/name)
            for source,name in [('../../src/paint_polygons.c','PPOLY.C'),('../../src/paint_polygons.h','PPOLY.H'),
                                ('tests/fixtures/FASTTEST.CPP','FASTTEST.CPP')]: shutil.copy2(ROOT/source,folder/name)
            learner=Learner(seed=8)
            learner.weights[-1][:]=learner.rng.uniform(-.4,.4,learner.weights[-1].shape)
            learner.export(folder/'logs/ai/NAVIA5.Q')
            config=folder/'DOS.CONF'; config.write_text('[sdl]\nfullscreen=false\n[dosbox]\nmachine=vgaonly\n[cpu]\ncycles=fixed 300000\n')
            command=[builder.find_dosbox(),'-conf',str(config)]
            if os.name=='nt': command+=['-noconsole']
            for value in [f'mount a "{folder}"', f'mount c "{folder}"',f'mount t "{WORKSPACE/"TURBOC3"}"','t:','cd BIN',
                          'TCC.EXE -mm -IT:\\INCLUDE;C:\\ -LT:\\LIB -nC:\\ C:\\FASTTEST.CPP C:\\PPOLY.C GRAPHICS.LIB > C:\\logs\\BUILD.TXT',
                          'cd ..','C:\\FASTTEST.EXE','exit']: command+=['-c',value]
            with (folder/'HOST.TXT').open('wb') as log:
                subprocess.run(command,cwd=folder,stdout=log,stderr=log,timeout=40,check=True)
            report=folder/'logs/FASTTEST.TXT'
            self.assertTrue(report.exists(),(folder/'logs/BUILD.TXT').read_text())
            lines=report.read_text().splitlines(); self.assertEqual(lines[-1],'OK')
            env=Batch(1)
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
