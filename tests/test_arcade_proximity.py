"""R15: detector sin colision, recompensa causal y ampliacion conservadora de P14."""
from pathlib import Path
import configparser
import contextlib
import io
import json
import tempfile
import unittest
import numpy as np
from projects.Arcade_IA.tools.ai.flight_environment import FlightBatch
from projects.Arcade_IA.tools.ai.flight_network import FlightLearner
from projects.Arcade_IA.tools.ai.sector_network import decode_keys
from projects.Arcade_IA.tools.ai.model_catalog import checkpoint_bytes
from projects.Arcade_IA.tools.ai.train_flight import main, PROFILES

ROOT=Path(__file__).resolve().parents[1]/'projects/Arcade_IA'


class ProximityTests(unittest.TestCase):
    def scene(self,position=(20,42,0),version=15,kind=2):
        env=FlightBatch(1,version=version)
        env.active[:]=False; env.respawn[:]=9999; env.life_wait[:]=env.energy_wait[:]=9999
        env.active[0,0]=True; env.rock[0,0]=position; env.radius[0,0]=15; env.kind[0,0]=kind
        return env

    def test_detector_fills_ray_gap_and_does_not_change_physical_hitbox(self):
        env=self.scene((33,0,33)); inputs=env.inputs()[0]
        np.testing.assert_array_equal(inputs[:34],np.full(34,-1))
        np.testing.assert_allclose(inputs[48:51],[33/120,0,33/120])
        env.step([0]); self.assertEqual(env.hits[0],0); self.assertEqual(env.lives[0],3)
        env=self.scene((48,0,0))
        self.assertTrue(env.proximity([0])[1][0])  # Tangencia: radio33 + roca15.
        env.rock[0,0,0]=48.001; np.testing.assert_array_equal(env.inputs()[0,48:51],np.zeros(3))

    def test_relative_vector_closest_surface_and_pickup_exclusion(self):
        env=self.scene((30,0,0)); env.radius[0,0]=2
        env.active[0,1]=True; env.rock[0,1]=(45,0,0); env.radius[0,1]=25
        # La roca mas grande tiene superficie mas cercana aunque su centro este mas lejos.
        target,detected,relative=env.proximity([0])
        self.assertEqual(target[0],1); self.assertTrue(detected[0])
        np.testing.assert_array_equal(relative[0],[45,0,0])
        env.ship[0]=(10,0,-5); env.rock[0,:2]+=env.ship[0]
        np.testing.assert_allclose(env.inputs()[0,48:51],[45/120,0,0])
        env.active[:]=False; env.life_active[0]=env.energy_active[0]=True
        env.life[0]=env.energy[0]=env.ship[0]
        np.testing.assert_array_equal(env.inputs()[0,48:51],np.zeros(3))

    def test_reward_credits_ship_motion_and_not_passage_or_destruction(self):
        for action,sign in ((0,0),(2,1),(8,-1)):
            old=self.scene(version=14); new=self.scene(version=15)
            a=old.step([action])[1][0]; b=new.step([action])[1][0]
            self.assertEqual(np.sign(b-a),sign)
            if sign: self.assertAlmostEqual(float(b-a),sign*.08,places=5)
        for position,kind,action in (((20,-40,0),2,2),((0,42,0),0,18)):
            old=self.scene(position,14,kind); new=self.scene(position,15,kind)
            a=old.step([action])[1][0]; b=new.step([action])[1][0]
            self.assertAlmostEqual(float(a),float(b),places=6)

    def test_expansion_keeps_policy_and_discards_incompatible_replay(self):
        source=FlightLearner(capacity=128)
        rng=np.random.default_rng(1526)
        for group in (source.weights,source.target):
            for w in group: w[:]=rng.uniform(-.7,.7,w.shape)
        source.project(); source.target=[w.copy() for w in source.weights]
        states=rng.uniform(-1,1,(128,48)).astype(np.float32)
        source.remember(states,source.actions_for(states),np.zeros(128),states,np.zeros(128,bool))
        source.episodes=19; source.updates=345
        expanded=FlightLearner.from_flight(source)
        extended=np.concatenate((states,rng.uniform(-1,1,(128,3)).astype(np.float32)),axis=1)
        np.testing.assert_allclose(source.forward(states),expanded.forward(extended),atol=2e-7,rtol=2e-6)
        np.testing.assert_array_equal(source.actions_for(states),expanded.actions_for(extended))
        np.testing.assert_array_equal(expanded.weights[0][:,48:51],0)
        self.assertEqual(expanded.count,0); self.assertEqual(expanded.decisions,source.decisions)
        self.assertEqual(expanded.episodes,19); self.assertEqual(expanded.updates,345)
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp); expanded.save(folder/'LAST.npz',{'profile':PROFILES[15]})
            expanded.export(folder/'LAST.Q')
            self.assertEqual(checkpoint_bytes(folder/'LAST.npz'),(folder/'LAST.Q').read_bytes())
            self.assertEqual(decode_keys((folder/'LAST.Q').read_bytes())[0]['version'],15)
            loaded,_=FlightLearner.load(folder/'LAST.npz')
            np.testing.assert_array_equal(loaded.forward(extended),expanded.forward(extended))
            loaded.remember(extended,loaded.actions_for(extended),np.ones(128),extended,np.ones(128,bool))
            before=loaded.weights[0][:,48:51].copy(); loaded.fit(32)
            self.assertFalse(np.array_equal(before,loaded.weights[0][:,48:51]))

    def test_cli_upgrades_previous_training_and_can_continue(self):
        # La ampliacion ocurre en una carpeta nueva y nunca modifica el origen.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/'P14.npz'; learner=FlightLearner(capacity=128)
            learner.decisions=100000; learner.save(source,{'profile':PROFILES[14],'quality':{'points':1234}})
            original=source.read_bytes(); config=configparser.ConfigParser()
            config.read(ROOT/'config/navia.ini',encoding='utf-8'); settings=config['native15']
            for key,value in dict(environments='4',replay_capacity='128',batch_size='32',warmup_decisions='128').items(): settings[key]=value
            ini=root/'navia.ini'
            with ini.open('w',encoding='utf-8') as stream: config.write(stream)
            args=['--folder',str(root/'R15'),'--config',str(ini),'--no-deploy','--steps','128']
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(main([*args,'--resume-from',str(source)]),0)
            loaded,extra=FlightLearner.load(root/'R15/LAST.npz')
            self.assertEqual(loaded.version,15); self.assertEqual(loaded.decisions,100128)
            self.assertIsNone(extra['quality']); self.assertEqual(source.read_bytes(),original)
            with contextlib.redirect_stdout(io.StringIO()): self.assertEqual(main([*args,'--resume']),0)
            status=json.loads((root/'R15/STATUS.json').read_text())
            self.assertEqual(status['version'],15); self.assertEqual(status['decisions'],100256)


if __name__=='__main__': unittest.main()
