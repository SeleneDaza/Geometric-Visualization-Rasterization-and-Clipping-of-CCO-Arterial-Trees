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
            light_type_selector=SimpleNamespace(currentData=lambda: "directional"),
            texture_selector=SimpleNamespace(currentData=lambda: "plane"),
            light_x_slider=SimpleNamespace(value=lambda: 50),
            light_y_slider=SimpleNamespace(value=lambda: -100),
            light_z_slider=SimpleNamespace(value=lambda: 150),
            diffuse_slider=SimpleNamespace(value=lambda: 80),
            specular_slider=SimpleNamespace(value=lambda: 60),
            shininess_slider=SimpleNamespace(value=lambda: 40),
            radius_min_slider=SimpleNamespace(value=lambda: 20),
            radius_max_slider=SimpleNamespace(value=lambda: 90),
            shading_title=Mock(),
            lighting_title=Mock(),
            lighting_checkbox=Mock(),
            _lighting_extra_widgets=[Mock()],
            visibility_title=Mock(),
            backface_culling_checkbox=Mock(),
            z_buffer_checkbox=Mock(),
            painters_checkbox=Mock(),
            visibility_stats_label=Mock(),
            transparency_title=Mock(),
            opacity_presets_row=Mock(),
            texture_title=Mock(),
            bilinear_checkbox=Mock(),
            ray_casting_title=Mock(),
            ray_casting_checkbox=Mock(),
            clear_ray_button=Mock(),
            ray_casting_info_label=Mock(),
            ray_tracing_title=Mock(),
            ray_tracing_button=Mock(),
            _extras_widgets=[Mock()],
            viewer_3d=viewer_3d,
        )
        window.shading_selector.setVisible = Mock()
        window.texture_selector.setVisible = Mock()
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
        Viewer3D.set_backface_culling(viewer, True)
        Viewer3D.set_z_buffer_enabled(viewer, False)
        Viewer3D.set_painters_enabled(viewer, True)

        viewer._render_model.assert_not_called()
        self.assertEqual(viewer._color_map, "hsv")
        self.assertEqual(viewer._shading, "flat")
        self.assertEqual(viewer._thickness_scale, 0.5)
        self.assertFalse(viewer._lighting_enabled)
        self.assertTrue(viewer._backface_culling)
        self.assertFalse(viewer._z_buffer_enabled)
        self.assertTrue(viewer._painters_enabled)

        with self.assertRaises(ValueError):
            Viewer3D.set_shading(viewer, "invalid")

    def test_visibility_controls_delegate_to_viewer_3d(self):
        window_3d, viewer_3d = self._window(3, has_loader=True)
        MainWindow._update_backface_culling(window_3d, True)
        MainWindow._update_z_buffer(window_3d, False)
        MainWindow._update_painters(window_3d, True)

        viewer_3d.set_backface_culling.assert_called_once_with(True)
        viewer_3d.set_z_buffer_enabled.assert_called_once_with(False)
        viewer_3d.set_painters_enabled.assert_called_once_with(True)

        MainWindow._on_visibility_stats_updated(
            window_3d,
            {"front_count": 120, "back_count": 80, "total_faces": 200},
        )
        window_3d.visibility_stats_label.setText.assert_called_once()

    def test_lighting_configuration_delegates_to_viewer_3d(self):
        window_3d, viewer_3d = self._window(3, has_loader=True)
        MainWindow._update_light_type(window_3d)
        MainWindow._update_light_intensity(window_3d, 150)
        MainWindow._update_light_position(window_3d)
        MainWindow._update_material_properties(window_3d)
        MainWindow._update_light_marker(window_3d, False)

        viewer_3d.set_light_type.assert_called_once_with("directional")
        viewer_3d.set_light_intensity.assert_called_once_with(1.5)
        viewer_3d.set_light_position.assert_called_once_with(0.5, -1.0, 1.5)
        viewer_3d.set_material_properties.assert_called_once_with(
            diffuse=0.8,
            specular=0.6,
            specular_power=40.0,
        )
        viewer_3d.set_show_light_marker.assert_called_once_with(False)

        MainWindow._update_opacity(window_3d, 60)
        viewer_3d.set_opacity.assert_called_once_with(0.6)

        MainWindow._update_texture_target(window_3d)
        MainWindow._update_bilinear_filtering(window_3d, False)
        viewer_3d.set_texture_target.assert_called_once_with("plane")
        viewer_3d.set_bilinear_filtering.assert_called_once_with(False)

        MainWindow._update_ray_casting(window_3d, True)
        MainWindow._clear_ray_picking(window_3d)
        viewer_3d.set_ray_casting_enabled.assert_called_once_with(True)
        viewer_3d.clear_ray_picking.assert_called_once()
        MainWindow._on_vessel_picked(
            window_3d,
            {"cell_id": 4, "radius": 0.45, "length": 0.12, "t": 1.25},
        )
        window_3d.ray_casting_info_label.setText.assert_called_once()

        MainWindow._update_radius_filter(window_3d)
        MainWindow._update_major_vessels(window_3d, True)
        viewer_3d.set_radius_filter.assert_called_once_with(0.2, 0.9)
        viewer_3d.set_highlight_major_vessels.assert_called_once_with(True)

    def test_show_model_clears_previous_ray_picking_selection(self):
        viewer = SimpleNamespace(
            _model=None,
            _color_map="viridis",
            _thickness_scale=1.0,
            _transform_matrix=None,
            _translation=None,
            _rotation=None,
            _scale=None,
            _picked_vessel={"cell_id": 2},
            _clear_highlight_actors=Mock(),
            vessel_picked=Mock(),
            _render_model=Mock(),
        )
        dummy_model = object()
        Viewer3D.show_model(viewer, dummy_model)

        self.assertIsNone(viewer._picked_vessel)
        viewer._clear_highlight_actors.assert_called_once()
        viewer.vessel_picked.emit.assert_called_once_with(None)
        viewer._render_model.assert_called_once_with(reset_camera=True)

    def test_light_drag_mode_and_slider_sync(self):
        viewer = SimpleNamespace(
            _light_drag_mode=False,
            _dragging_light=False,
            _last_light_drag_pos=None,
            setCursor=Mock(),
            light_drag_mode_changed=Mock(),
        )
        viewer.set_light_drag_mode = lambda active: Viewer3D.set_light_drag_mode(
            viewer, active
        )
        Viewer3D.toggle_light_drag_mode(viewer)
        self.assertTrue(viewer._light_drag_mode)
        viewer.light_drag_mode_changed.emit.assert_called_once_with(True)

        Viewer3D.toggle_light_drag_mode(viewer)
        self.assertFalse(viewer._light_drag_mode)
        viewer.light_drag_mode_changed.emit.assert_called_with(False)

        window = SimpleNamespace(
            light_x_slider=Mock(),
            light_y_slider=Mock(),
            light_z_slider=Mock(),
            _syncing_light_sliders=False,
        )
        MainWindow._sync_light_sliders(window, -0.55, 0.65, 1.2)
        window.light_x_slider.setValue.assert_called_once_with(-55)
        window.light_y_slider.setValue.assert_called_once_with(65)
        window.light_z_slider.setValue.assert_called_once_with(120)
        self.assertFalse(window._syncing_light_sliders)


if __name__ == "__main__":
    unittest.main()
