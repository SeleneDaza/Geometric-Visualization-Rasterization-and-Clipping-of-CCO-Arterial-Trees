import sys
import unittest
from pathlib import Path

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visualization.ray_tracer import (
    intersect_ray_plane,
    intersect_ray_sphere,
    render_ray_traced_image,
)


class RayTracerModuleTests(unittest.TestCase):
    def test_sphere_and_plane_intersections(self):
        t_sphere = intersect_ray_sphere(
            (0.0, 0.0, 4.0),
            (0.0, 0.0, -1.0),
            center=(0.0, 0.0, 0.0),
            radius=1.0,
        )
        t_plane = intersect_ray_plane(
            (0.0, 2.0, 0.0),
            (0.0, -1.0, 0.0),
            plane_point=(0.0, -0.5, 0.0),
            plane_normal=(0.0, 1.0, 0.0),
        )

        self.assertIsNotNone(t_sphere)
        self.assertAlmostEqual(t_sphere, 3.0)
        self.assertIsNotNone(t_plane)
        self.assertAlmostEqual(t_plane, 2.5)

    def test_ray_tracing_traces_shadow_and_reflection_rays_beyond_ray_casting(self):
        img_rc, stats_rc = render_ray_traced_image(
            width=48,
            height=36,
            mode="ray_casting",
        )
        img_rt, stats_rt = render_ray_traced_image(
            width=48,
            height=36,
            mode="ray_tracing",
            max_depth=2,
            enable_shadows=True,
            enable_reflections=True,
        )

        self.assertEqual(img_rc.shape, (36, 48, 3))
        self.assertEqual(img_rt.shape, (36, 48, 3))
        self.assertEqual(stats_rc["shadow_rays"], 0)
        self.assertEqual(stats_rc["reflection_rays"], 0)
        self.assertGreater(stats_rt["shadow_rays"], 0)
        self.assertGreater(stats_rt["reflection_rays"], 0)
        self.assertFalse(np.array_equal(img_rc, img_rt))


if __name__ == "__main__":
    unittest.main()
