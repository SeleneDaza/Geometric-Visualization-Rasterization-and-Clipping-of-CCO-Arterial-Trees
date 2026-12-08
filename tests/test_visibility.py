import sys
import unittest
from pathlib import Path

import numpy as np
import pyvista as pv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visibility.backface_culling import (
    compute_backface_visibility,
    configure_backface_culling,
)
from visibility.painter import sort_by_depth, sort_polydata_by_depth
from visibility.z_buffer import (
    configure_z_buffer,
    simulate_z_buffer_test,
)


class VisibilityModuleTests(unittest.TestCase):
    def test_backface_culling_classifies_front_and_back_faces_by_n_dot_v(self):
        sphere = pv.Sphere(radius=1.0, theta_resolution=16, phi_resolution=16).triangulate()
        result = compute_backface_visibility(sphere, camera_position=(0.0, 0.0, 5.0))

        self.assertEqual(result["total_faces"], sphere.n_cells)
        self.assertEqual(
            result["front_count"] + result["back_count"],
            result["total_faces"],
        )
        self.assertGreater(result["front_count"], 0)
        self.assertGreater(result["back_count"], 0)

        # Near-symmetric view of closed sphere keeps roughly half front faces
        self.assertAlmostEqual(
            result["front_count"] / result["total_faces"],
            0.5,
            delta=0.12,
        )

    def test_configure_backface_culling_updates_actor_prop(self):
        prop = type("DummyProp", (), {"culling": "none"})()
        actor = type("DummyActor", (), {"prop": prop})()
        plotter = type("DummyPlotter", (), {"actors": {"mesh": actor}})()

        configure_backface_culling(plotter, enabled=True)
        self.assertEqual(prop.culling, "back")

        configure_backface_culling(plotter, enabled=False)
        self.assertEqual(prop.culling, "none")

    def test_z_buffer_simulation_contrasts_depth_test_on_and_off(self):
        zbuf = np.full((3, 3), np.inf)
        cbuf = np.zeros((3, 3, 3), dtype=np.uint8)
        fragments = [
            (1, 1, 0.2, (0, 0, 255)),  # closer blue drawn first
            (1, 1, 0.8, (255, 0, 0)),  # farther red drawn second
        ]

        _, out_on, written_on = simulate_z_buffer_test(zbuf, cbuf, fragments, enabled=True)
        _, out_off, written_off = simulate_z_buffer_test(zbuf, cbuf, fragments, enabled=False)

        self.assertEqual(written_on, 1)
        self.assertEqual(tuple(out_on[1, 1]), (0, 0, 255))
        self.assertEqual(written_off, 2)
        self.assertEqual(tuple(out_off[1, 1]), (255, 0, 0))

    def test_configure_z_buffer_disables_opaque_writes_when_off(self):
        prop = type("DummyProp", (), {"opacity": 1.0})()
        actor = type("DummyActor", (), {"prop": prop})()
        plotter = type("DummyPlotter", (), {"actors": {"tree": actor}})()

        configure_z_buffer(plotter, enabled=False)
        self.assertLess(prop.opacity, 1.0)

        configure_z_buffer(plotter, enabled=True)
        self.assertEqual(prop.opacity, 1.0)

    def test_painter_sort_by_depth_orders_far_to_near(self):
        objects = [
            {"id": "near", "center": (0.0, 0.0, 4.0)},
            {"id": "far", "center": (0.0, 0.0, 0.0)},
            {"id": "mid", "center": (0.0, 0.0, 2.0)},
        ]

        ordered = sort_by_depth(objects, camera_position=(0.0, 0.0, 10.0))
        self.assertEqual([item["id"] for item in ordered], ["far", "mid", "near"])

        reversed_order = sort_by_depth(
            objects,
            camera_position=(0.0, 0.0, 10.0),
            reverse=True,
        )
        self.assertEqual(
            [item["id"] for item in reversed_order],
            ["near", "mid", "far"],
        )

    def test_sort_polydata_by_depth_preserves_cell_data_and_orders_triangles(self):
        near = pv.Triangle([(0.0, 0.0, 2.0), (1.0, 0.0, 2.0), (0.0, 1.0, 2.0)])
        far = pv.Triangle([(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)])
        combined = (
            pv.MultiBlock([near, far])
            .combine(merge_points=False)
            .extract_surface(algorithm="geometry")
        )
        combined.cell_data["raio"] = np.array([0.1, 0.5])

        sorted_mesh = sort_polydata_by_depth(
            combined,
            camera_position=(0.0, 0.0, 10.0),
            camera_direction=(0.0, 0.0, -1.0),
        )
        self.assertEqual(sorted_mesh.n_cells, 2)
        np.testing.assert_allclose(sorted_mesh.cell_data["raio"], [0.5, 0.1])


if __name__ == "__main__":
    unittest.main()
