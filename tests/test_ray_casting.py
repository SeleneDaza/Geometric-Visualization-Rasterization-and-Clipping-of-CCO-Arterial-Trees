import sys
import unittest
from pathlib import Path

import numpy as np
import pyvista as pv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visualization.geometry import _effective_tube_radii
from visualization.ray_casting import (
    build_picking_ray,
    cast_ray_against_arteries,
    intersect_ray_cylinder,
)


class RayCastingModuleTests(unittest.TestCase):
    def test_build_picking_ray_from_identity_inverse_vp(self):
        origin, direction = build_picking_ray(0.0, 0.0, np.eye(4))
        np.testing.assert_allclose(origin, [0.0, 0.0, -1.0])
        np.testing.assert_allclose(direction, [0.0, 0.0, 1.0])

    def test_intersect_ray_cylinder_hits_side_and_caps_and_misses_outside(self):
        t_side = intersect_ray_cylinder(
            ray_origin=(0.0, 0.0, 5.0),
            ray_dir=(0.0, 0.0, -1.0),
            p0=(-1.0, 0.0, 0.0),
            p1=(1.0, 0.0, 0.0),
            radius=0.5,
        )
        self.assertIsNotNone(t_side)
        self.assertAlmostEqual(t_side, 4.5, places=6)

        t_cap = intersect_ray_cylinder(
            ray_origin=(0.0, 0.0, 5.0),
            ray_dir=(0.0, 0.0, -1.0),
            p0=(0.0, 0.0, 0.0),
            p1=(0.0, 0.0, 2.0),
            radius=0.4,
        )
        self.assertIsNotNone(t_cap)
        self.assertAlmostEqual(t_cap, 3.0, places=6)

        t_miss = intersect_ray_cylinder(
            ray_origin=(0.0, 2.0, 5.0),
            ray_dir=(0.0, 0.0, -1.0),
            p0=(-1.0, 0.0, 0.0),
            p1=(1.0, 0.0, 0.0),
            radius=0.5,
        )
        self.assertIsNone(t_miss)

    def test_cast_ray_against_arteries_picks_closest_segment_on_cco_model(self):
        model = pv.read(PROJECT_ROOT / "data" / "3D" / "tree3D_Nterm016.vtk")
        radii = np.asarray(model.cell_data["raio"], dtype=float)
        eff = _effective_tube_radii(radii, radius_scale=0.0025, thickness_scale=1.0)

        # Aim directly through the midpoint of segment 0
        ids = model.get_cell(0).point_ids
        mid = 0.5 * (model.points[ids[0]] + model.points[ids[1]])
        ray_origin = mid + np.array([0.0, 0.0, 1.0])
        hit = cast_ray_against_arteries(
            ray_origin,
            (0.0, 0.0, -1.0),
            model,
            eff,
        )

        self.assertIsNotNone(hit)
        self.assertGreater(hit["radius"], 0.0)
        self.assertGreater(hit["t"], 0.0)


if __name__ == "__main__":
    unittest.main()
