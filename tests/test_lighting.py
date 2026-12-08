import sys
import unittest
from pathlib import Path

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from lighting.lights import configure_light
from lighting.shading import compute_phong_illumination, configure_shading


class DummyPlotter:
    def __init__(self):
        self.lights = []

    def add_light(self, light):
        self.lights.append(light)


class DummyProp:
    def __init__(self):
        self.interpolation = None
        self.ambient = 0.0
        self.diffuse = 0.0
        self.specular = 0.0
        self.specular_power = 1.0


class LightingModuleTests(unittest.TestCase):
    def test_configure_light_supports_positional_and_directional(self):
        plotter = DummyPlotter()
        point_light = configure_light(
            plotter,
            position=(1.0, 2.0, 3.0),
            intensity=1.5,
            light_type="positional",
            focal_point=(0.0, 0.0, 0.0),
        )
        dir_light = configure_light(
            plotter,
            position=(0.0, 1.0, 0.0),
            intensity=0.8,
            light_type="directional",
            focal_point=(0.0, 0.0, 0.0),
        )

        self.assertEqual(len(plotter.lights), 2)
        self.assertTrue(point_light.positional)
        self.assertAlmostEqual(point_light.intensity, 1.5)
        self.assertFalse(dir_light.positional)
        self.assertAlmostEqual(dir_light.intensity, 0.8)

    def test_configure_light_rejects_invalid_inputs(self):
        with self.assertRaises(ValueError):
            configure_light(DummyPlotter(), position=(1.0, 0.0, 0.0), light_type="spot")
        with self.assertRaises(ValueError):
            configure_light(DummyPlotter(), position=(1.0, 0.0), intensity=1.0)
        with self.assertRaises(ValueError):
            configure_light(DummyPlotter(), position=(1.0, 0.0, 0.0), intensity=-0.5)

    def test_configure_shading_sets_model_and_material_coefficients(self):
        actor = type("DummyActor", (), {"prop": DummyProp()})()
        configure_shading(
            actor,
            model="gouraud",
            ambient=0.2,
            diffuse=0.8,
            specular=0.6,
            specular_power=48.0,
        )

        self.assertEqual(actor.prop.interpolation, "gouraud")
        self.assertAlmostEqual(actor.prop.ambient, 0.2)
        self.assertAlmostEqual(actor.prop.diffuse, 0.8)
        self.assertAlmostEqual(actor.prop.specular, 0.6)
        self.assertAlmostEqual(actor.prop.specular_power, 48.0)

        with self.assertRaises(ValueError):
            configure_shading(actor, model="toon")

    def test_phong_illumination_distinguishes_diffuse_and_specular_terms(self):
        # Normal aligned with half-way/reflection for strong specular peak
        normal = (0.0, 0.0, 1.0)
        light_dir = (0.0, 0.0, 1.0)
        view_dir = (0.0, 0.0, 1.0)

        diffuse_only = compute_phong_illumination(
            normal,
            view_dir,
            light_dir,
            ka=0.1,
            kd=0.6,
            ks=0.0,
            surface_color=(0.8, 0.2, 0.2),
        )
        with_specular = compute_phong_illumination(
            normal,
            view_dir,
            light_dir,
            ka=0.1,
            kd=0.6,
            ks=0.35,
            shininess=32.0,
            surface_color=(0.8, 0.2, 0.2),
        )

        self.assertEqual(diffuse_only["specular"], (0.0, 0.0, 0.0))
        self.assertGreater(with_specular["specular"][1], 0.3)
        self.assertGreater(
            np.linalg.norm(with_specular["color"]),
            np.linalg.norm(diffuse_only["color"]),
        )


if __name__ == "__main__":
    unittest.main()
