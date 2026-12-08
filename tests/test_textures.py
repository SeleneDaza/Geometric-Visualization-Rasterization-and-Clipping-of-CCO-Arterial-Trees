import sys
import unittest
from pathlib import Path

import numpy as np
import pyvista as pv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visualization.textures import (
    build_perfusion_domain_for_model,
    build_reference_grid_texture,
    build_reference_plane_for_model,
    compute_planar_uv,
    compute_spherical_uv,
    create_pyvista_texture,
    sample_bilinear,
    sample_nearest,
)


class TextureModuleTests(unittest.TestCase):
    def test_sample_bilinear_interpolates_between_texels(self):
        img = np.array(
            [
                [[0, 0, 0], [100, 0, 0]],
                [[0, 100, 0], [100, 100, 0]],
            ],
            dtype=np.uint8,
        )
        nearest = sample_nearest(img, 0.25, 0.25)
        bilinear = sample_bilinear(img, 0.25, 0.25)

        self.assertEqual(nearest, (0.0, 0.0, 0.0))
        np.testing.assert_allclose(bilinear, (25.0, 25.0, 0.0))

    def test_planar_and_spherical_uv_stay_within_unit_square(self):
        pts = np.array([[0.0, 0.0, 0.0], [2.0, 1.0, 0.5], [4.0, 2.0, -1.0]])
        planar = compute_planar_uv(pts)
        spherical = compute_spherical_uv(pts, center=(1.0, 1.0, 0.0))

        self.assertEqual(planar.shape, (3, 2))
        self.assertTrue(np.all((planar >= 0.0) & (planar <= 1.0)))
        self.assertEqual(spherical.shape, (3, 2))
        self.assertTrue(np.all((spherical >= 0.0) & (spherical <= 1.0)))

    def test_builds_textured_plane_and_domain_with_bilinear_flag(self):
        model = pv.read(PROJECT_ROOT / "data" / "3D" / "tree3D_Nterm016.vtk")
        plane, tex_plane = build_reference_plane_for_model(model, bilinear=True)
        domain, tex_domain = build_perfusion_domain_for_model(model, bilinear=False)

        self.assertIsNotNone(plane.active_texture_coordinates)
        self.assertTrue(tex_plane.interpolate)
        self.assertIsNotNone(domain.active_texture_coordinates)
        self.assertFalse(tex_domain.interpolate)

    def test_create_pyvista_texture_sets_interpolate_mode(self):
        img = build_reference_grid_texture(16, 4)
        tex_on = create_pyvista_texture(img, bilinear=True)
        tex_off = create_pyvista_texture(img, bilinear=False)

        self.assertTrue(tex_on.interpolate)
        self.assertFalse(tex_off.interpolate)


if __name__ == "__main__":
    unittest.main()
