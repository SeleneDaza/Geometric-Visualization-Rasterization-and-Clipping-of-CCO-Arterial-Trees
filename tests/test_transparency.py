import sys
import unittest
from pathlib import Path

import numpy as np


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from visualization.transparency import (
    alpha_composite,
    compose_layers,
    validate_opacity,
)


class TransparencyModuleTests(unittest.TestCase):
    def test_alpha_composite_follows_over_equation(self):
        out = alpha_composite((1.0, 0.0, 0.0), 0.25, (0.0, 0.0, 1.0))
        np.testing.assert_allclose(out, (0.25, 0.0, 0.75))

    def test_compose_layers_is_order_dependent(self):
        back_to_front = [
            ((0.0, 0.0, 1.0), 0.5),  # blue in back
            ((1.0, 0.0, 0.0), 0.5),  # red in front
        ]
        front_to_back = list(reversed(back_to_front))

        result_correct = compose_layers(back_to_front, background=(0.0, 0.0, 0.0))
        result_wrong = compose_layers(front_to_back, background=(0.0, 0.0, 0.0))

        np.testing.assert_allclose(result_correct, (0.5, 0.0, 0.25))
        np.testing.assert_allclose(result_wrong, (0.25, 0.0, 0.5))
        self.assertNotEqual(result_correct, result_wrong)

    def test_validate_opacity_bounds(self):
        self.assertAlmostEqual(validate_opacity(0.6), 0.6)
        with self.assertRaises(ValueError):
            validate_opacity(0.0)
        with self.assertRaises(ValueError):
            validate_opacity(1.2)


if __name__ == "__main__":
    unittest.main()
