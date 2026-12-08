import sys
import unittest
from pathlib import Path

import pyvista as pv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visualization.scientific_analysis import (
    compute_vascular_metrics,
    extract_major_vessels,
    filter_by_radius_fraction,
)


class ScientificAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.model = pv.read(PROJECT_ROOT / "data" / "3D" / "tree3D_Nterm016.vtk")

    def test_compute_vascular_metrics_returns_positive_quantities(self):
        metrics = compute_vascular_metrics(self.model)
        self.assertEqual(metrics["segment_count"], self.model.n_lines)
        self.assertGreater(metrics["total_length"], 0.0)
        self.assertGreater(metrics["estimated_volume"], 0.0)
        self.assertGreater(metrics["bifurcations"], 0)
        self.assertGreater(metrics["terminals"], 0)

    def test_filter_by_radius_fraction_restricts_segments(self):
        filtered = filter_by_radius_fraction(self.model, min_fraction=0.5, max_fraction=1.0)
        self.assertGreater(filtered.n_lines, 0)
        self.assertLess(filtered.n_lines, self.model.n_lines)
        r_min_full = float(self.model.cell_data["raio"].min())
        self.assertGreater(float(filtered.cell_data["raio"].min()), r_min_full)

    def test_extract_major_vessels_returns_largest_segments(self):
        major = extract_major_vessels(self.model, top_fraction=0.15)
        self.assertGreater(major.n_lines, 0)
        self.assertLessEqual(major.n_lines, self.model.n_lines)
        self.assertAlmostEqual(
            float(major.cell_data["raio"].max()),
            float(self.model.cell_data["raio"].max()),
        )


if __name__ == "__main__":
    unittest.main()
