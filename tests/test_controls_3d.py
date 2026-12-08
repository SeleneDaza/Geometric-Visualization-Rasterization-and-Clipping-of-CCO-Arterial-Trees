import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from interface.main_window import MainWindow
from visualization.viewer_3d import Viewer3D


class Controls3DTests(unittest.TestCase):
    def _window(self, dimension, has_loader=True):
        viewer_3d = Mock()
        window = SimpleNamespace(
            loader=object() if has_loader else None,
            _current_dimension=dimension,
            shading_selector=SimpleNamespace(currentData=lambda: "gouraud"),
            shading_title=Mock(),
            lighting_title=Mock(),
            lighting_checkbox=Mock(),
            viewer_3d=viewer_3d,
        )
        window.shading_selector.setVisible = Mock()
        return window, viewer_3d

    def test_update_shading_and_lighting_only_act_when_3d_loaded(self):
        window_3d, viewer_3d = self._window(3, has_loader=True)
        MainWindow._update_shading(window_3d)
        MainWindow._update_lighting(window_3d, False)

        viewer_3d.set_shading.assert_called_once_with("gouraud")
        viewer_3d.set_lighting_enabled.assert_called_once_with(False)

        for dimension, has_loader in ((2, True), (3, False), (None, False)):
            window, viewer = self._window(dimension, has_loader=has_loader)
            MainWindow._update_shading(window)
            MainWindow._update_lighting(window, True)
            viewer.set_shading.assert_not_called()
            viewer.set_lighting_enabled.assert_not_called()

    def test_update_dimension_controls_toggles_visibility(self):
        window, _ = self._window(None, has_loader=False)

        MainWindow._update_dimension_controls(window, None)
        window.shading_title.setVisible.assert_called_with(False)
        window.shading_selector.setVisible.assert_called_with(False)
        window.lighting_title.setVisible.assert_called_with(False)
        window.lighting_checkbox.setVisible.assert_called_with(False)

        MainWindow._update_dimension_controls(window, 3)
        window.shading_title.setVisible.assert_called_with(True)
        window.shading_selector.setVisible.assert_called_with(True)
        window.lighting_title.setVisible.assert_called_with(True)
        window.lighting_checkbox.setVisible.assert_called_with(True)

    def test_viewer_3d_setters_guard_against_missing_model(self):
        viewer = SimpleNamespace(
            _model=None,
            _color_map="viridis",
            _shading="phong",
            _thickness_scale=1.0,
            _lighting_enabled=True,
            _render_model=Mock(),
        )

        Viewer3D.set_color_map(viewer, "hsv")
        Viewer3D.set_shading(viewer, "flat")
        Viewer3D.set_thickness_scale(viewer, 0.5)
        Viewer3D.set_lighting_enabled(viewer, False)

        viewer._render_model.assert_not_called()
        self.assertEqual(viewer._color_map, "hsv")
        self.assertEqual(viewer._shading, "flat")
        self.assertEqual(viewer._thickness_scale, 0.5)
        self.assertFalse(viewer._lighting_enabled)

        with self.assertRaises(ValueError):
            Viewer3D.set_shading(viewer, "invalid")


if __name__ == "__main__":
    unittest.main()
