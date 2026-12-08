import unittest
from pathlib import Path

import numpy as np
import pyvista as pv

from src.visualization.geometry import build_tubular_mesh


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class GeometryTests(unittest.TestCase):
    def setUp(self):
        self.model = pv.read(
            PROJECT_ROOT / "data" / "3D" / "tree3D_Nterm016.vtk"
        )

    def test_builds_triangulated_tubular_mesh_with_normals_and_radii(self):
        mesh = build_tubular_mesh(self.model)

        self.assertIsInstance(mesh, pv.PolyData)
        self.assertGreater(mesh.n_cells, 0)
        self.assertIn("raio", mesh.cell_data)
        self.assertIn("Normals", mesh.point_data)
        self.assertIn("Normals", mesh.cell_data)

    def test_zero_thickness_scale_produces_uniform_positive_tubes(self):
        uniform_mesh = build_tubular_mesh(self.model, thickness_scale=0.0)
        varied_mesh = build_tubular_mesh(self.model, thickness_scale=1.0)

        self.assertGreater(uniform_mesh.n_cells, 0)
        self.assertNotEqual(
            uniform_mesh.bounds,
            varied_mesh.bounds,
        )

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(TypeError):
            build_tubular_mesh("invalid")

        with self.assertRaises(ValueError):
            build_tubular_mesh(self.model, sides=2)

        with self.assertRaises(ValueError):
            build_tubular_mesh(self.model, sides=True)

        with self.assertRaises(ValueError):
            build_tubular_mesh(self.model, radius_scale=0.0)

        with self.assertRaises(ValueError):
            build_tubular_mesh(self.model, thickness_scale=-0.1)

        missing_radius = self.model.copy()
        del missing_radius.cell_data["raio"]
        with self.assertRaises(ValueError):
            build_tubular_mesh(missing_radius)

        non_positive_radius = self.model.copy()
        non_positive_radius.cell_data["raio"] = np.zeros(self.model.n_cells)
        with self.assertRaises(ValueError):
            build_tubular_mesh(non_positive_radius)


if __name__ == "__main__":
    unittest.main()
