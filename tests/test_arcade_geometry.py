"""Regresiones de tangencia N13 y de la distincion entre prediccion y rayo fisico."""
from pathlib import Path
import sys
import unittest
import numpy as np

WORKSPACE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(WORKSPACE))
from projects.Arcade_IA.tools.ai.sector_environment import SectorBatch


class GeometryTests(unittest.TestCase):
    def scene(self,position,radius=15):
        """Un solo objeto fisico; no ejecutar pasos de entrenamiento ni exploracion."""
        env=SectorBatch(1,version=13); env.active[:]=False; env.life_active[:]=False
        env.active[0,0]=True; env.rock[0,0]=position; env.radius[0,0]=radius
        env.kind[0,0]=2
        return env

    def test_origin_on_sphere_is_detected_in_every_central_direction(self):
        # Con radio conjunto 26, el origen toca la esfera incluso mirando hacia afuera.
        env=self.scene((26,5,0)); observed=env.inputs()[0]
        np.testing.assert_array_equal(observed[0:10:2],np.ones(5))
        np.testing.assert_array_equal(observed[1:10:2],np.full(5,.5))

    def test_wing_prediction_is_not_a_thin_ray_or_current_contact(self):
        env=self.scene((35,5,70)); observed=env.inputs()[0]
        # Distancia independiente: 79.36-sqrt(26^2-20.44^2).
        expected=79.36-np.sqrt(26**2-20.44**2)
        self.assertAlmostEqual((1-float(observed[12]))*90,expected,places=4)
        self.assertGreater(20.44,15)  # El rayo fino no cruza el radio fisico de la roca.
        self.assertGreater(35**2+70**2,26**2)  # Tampoco hay contacto nave/roca.

    def test_height_and_behind_do_not_create_forward_hits(self):
        for position in ((14.56,50,70),(0,5,-80)):
            with self.subTest(position=position):
                observed=self.scene(position).inputs()[0]
                np.testing.assert_array_equal(observed[:14],np.full(14,-1))


if __name__=='__main__':
    unittest.main()
