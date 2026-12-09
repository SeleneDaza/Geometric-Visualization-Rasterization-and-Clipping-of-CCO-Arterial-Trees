import numpy as np
import pyvista as pv
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QApplication
from pyvistaqt import QtInteractor

from lighting.lights import LIGHT_TYPES, configure_light
from lighting.shading import configure_shading
from visibility.backface_culling import (
    compute_backface_visibility,
    configure_backface_culling,
)
from visualization.affine_transform import (
    rotation_matrix,
    scale_matrix,
    translation_matrix,
)
from visualization.arterial_renderer import (
    add_arterial_mesh,
    set_anti_aliasing,
)
from visualization.geometry import _effective_tube_radii, build_tubular_mesh
from visualization.ray_casting import (
    build_picking_ray_from_renderer,
    cast_ray_against_arteries,
)
from visualization.scientific_analysis import (
    extract_major_vessels,
    filter_by_radius_fraction,
)
from visualization.textures import (
    TEXTURE_TARGETS,
    build_perfusion_domain_for_model,
    build_reference_plane_for_model,
)
from visualization.transparency import validate_opacity


class Viewer3D(QtInteractor):
    visibility_stats_updated = Signal(object)
    vessel_picked = Signal(object)
    light_offset_changed = Signal(float, float, float)
    light_drag_mode_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = None
        self._anti_aliasing_enabled = True
        self._color_map = "viridis"
        self._thickness_scale = 1.0
        self._transform_matrix = np.eye(4)
        self._translation = (0.0, 0.0, 0.0)
        self._rotation = (0.0, 0.0, 0.0)
        self._scale = 1.0
        self._light = None
        self._light_marker_actor = None
        self._light_type = "positional"
        self._light_offset = (-0.55, 0.65, 0.60)
        self._light_intensity = 1.0
        self._show_light_marker = True
        self._shading = "phong"
        self._lighting_enabled = True
        self._ambient = 0.15
        self._diffuse = 0.75
        self._specular = 0.55
        self._specular_power = 32.0
        self._backface_culling = False
        self._z_buffer_enabled = True
        self._painters_enabled = False
        self._opacity = 1.0
        self._texture_target = "none"
        self._bilinear_filtering = True
        self._ray_casting_enabled = False
        self._picked_vessel = None
        self._highlight_actors = []
        self._press_position = None
        self._light_drag_mode = False
        self._dragging_light = False
        self._last_light_drag_pos = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)
        self._radius_filter = (0.0, 1.0)
        self._highlight_major_vessels = False
        self._rendered_mesh = None
        self._cached_base_mesh = None
        self._cached_base_key = None
        self._transformed_model = None
        self._arterial_actors = []
        self._visibility_stats = None
        iren = getattr(self, "iren", None)
        if iren is not None:
            if hasattr(iren, "add_observer"):
                iren.add_observer(
                    "EndInteractionEvent",
                    self._on_camera_interaction_end,
                )
            elif hasattr(iren, "AddObserver"):
                iren.AddObserver(
                    "EndInteractionEvent",
                    self._on_camera_interaction_end,
                )

    def show_model(self, model, color_map="viridis", thickness_scale=1.0):
        self._model = model
        self._color_map = color_map
        self._thickness_scale = thickness_scale
        self._transform_matrix = np.eye(4)
        self._translation = (0.0, 0.0, 0.0)
        self._rotation = (0.0, 0.0, 0.0)
        self._scale = 1.0
        self._picked_vessel = None
        self._cached_base_mesh = None
        self._cached_base_key = None
        self._clear_highlight_actors()
        if hasattr(self, "vessel_picked"):
            self.vessel_picked.emit(None)
        self._render_model(reset_camera=True)

    def set_color_map(self, color_map):
        self._color_map = color_map
        if self._model is not None:
            self._render_model()

    def set_shading(self, shading):
        if shading not in ("flat", "gouraud", "phong"):
            raise ValueError(f"Modelo de sombreamento não suportado: {shading}")

        self._shading = shading
        if self._model is not None:
            if getattr(self, "_arterial_actors", None):
                self._apply_material_to_actors()
                self.render()
            else:
                self._render_model()

    def set_thickness_scale(self, thickness_scale):
        self._thickness_scale = thickness_scale
        if self._model is not None:
            self._render_model()

    def set_lighting_enabled(self, enabled):
        self._lighting_enabled = bool(enabled)
        if self._model is not None:
            self._render_model()

    def set_light_type(self, light_type):
        if light_type not in LIGHT_TYPES:
            raise ValueError(f"Tipo de luz não suportado: {light_type}")
        self._light_type = light_type
        if self._model is not None:
            self._apply_lighting(getattr(self, "_transformed_model", None))
            self.render()

    def set_light_position(self, x, y, z):
        offset = tuple(float(v) for v in (x, y, z))
        if not all(np.isfinite(offset)):
            raise ValueError("A posição da luz deve conter valores finitos.")
        self._light_offset = offset
        if self._model is not None:
            self._apply_lighting(getattr(self, "_transformed_model", None))
            self.render()

    def set_light_intensity(self, intensity):
        if not np.isfinite(intensity) or intensity < 0:
            raise ValueError("A intensidade da luz deve ser não negativa.")
        self._light_intensity = float(intensity)
        if self._model is not None:
            self._apply_lighting(getattr(self, "_transformed_model", None))
            self.render()

    def set_material_properties(
        self,
        ambient=None,
        diffuse=None,
        specular=None,
        specular_power=None,
    ):
        if ambient is not None:
            self._ambient = float(np.clip(ambient, 0.0, 1.0))
        if diffuse is not None:
            self._diffuse = float(np.clip(diffuse, 0.0, 1.0))
        if specular is not None:
            self._specular = float(np.clip(specular, 0.0, 1.0))
        if specular_power is not None:
            self._specular_power = float(max(1.0, specular_power))
        if self._model is not None:
            self._apply_material_to_actors()
            self.render()

    def set_show_light_marker(self, enabled):
        self._show_light_marker = bool(enabled)
        if self._model is not None:
            self._apply_lighting(getattr(self, "_transformed_model", None))
            self.render()

    def _apply_material_to_actors(self):
        for actor in getattr(self, "_arterial_actors", []):
            configure_shading(
                actor,
                model=self._shading,
                ambient=self._ambient,
                diffuse=self._diffuse,
                specular=self._specular,
                specular_power=self._specular_power,
            )

    def set_backface_culling(self, enabled):
        self._backface_culling = bool(enabled)
        if self._model is not None:
            actors = getattr(self, "_arterial_actors", None)
            if actors:
                configure_backface_culling(actors[0], enabled=self._backface_culling)
                self._update_visibility_stats()
                self.render()
            else:
                self._render_model()

    def set_z_buffer_enabled(self, enabled):
        self._z_buffer_enabled = bool(enabled)
        if self._model is not None:
            self._render_model()

    def set_painters_enabled(self, enabled):
        self._painters_enabled = bool(enabled)
        if self._model is not None:
            self._render_model()

    def set_opacity(self, opacity):
        self._opacity = validate_opacity(opacity)
        if self._model is not None:
            self._render_model()

    def set_texture_target(self, target):
        if target not in TEXTURE_TARGETS:
            raise ValueError(f"Alvo de textura não suportado: {target}")
        self._texture_target = target
        if self._model is not None:
            self._render_model()

    def set_bilinear_filtering(self, enabled):
        self._bilinear_filtering = bool(enabled)
        if self._model is not None and self._texture_target != "none":
            self._render_model()

    def set_ray_casting_enabled(self, enabled):
        self._ray_casting_enabled = bool(enabled)
        if not self._ray_casting_enabled:
            self.clear_ray_picking()

    def set_radius_filter(self, min_fraction: float, max_fraction: float):
        low = float(np.clip(min(min_fraction, max_fraction), 0.0, 1.0))
        high = float(np.clip(max(min_fraction, max_fraction), 0.0, 1.0))
        self._radius_filter = (low, high)
        if self._model is not None:
            self._render_model()

    def set_highlight_major_vessels(self, enabled):
        self._highlight_major_vessels = bool(enabled)
        if self._model is not None:
            self._render_model()

    def export_screenshot(self, file_path):
        self.render()
        self.screenshot(str(file_path))

    def clear_ray_picking(self):
        self._picked_vessel = None
        self._cached_base_mesh = None
        self._cached_base_key = None
        self._clear_highlight_actors()
        if hasattr(self, "vessel_picked"):
            self.vessel_picked.emit(None)
        if self._model is not None:
            self.render()

    def _clear_highlight_actors(self):
        for actor in getattr(self, "_highlight_actors", []):
            if hasattr(self, "remove_actor"):
                self.remove_actor(actor, render=False)
        self._highlight_actors = []

    def pick_vessel_at_display(self, display_x: float, display_y: float):
        target = getattr(self, "_transformed_model", None) or self._model
        if target is None or "raio" not in target.cell_data:
            return None

        origin, direction = build_picking_ray_from_renderer(
            self.renderer,
            display_x,
            display_y,
        )
        radii = np.asarray(target.cell_data["raio"], dtype=float)
        effective_radii = _effective_tube_radii(
            radii,
            radius_scale=0.0025,
            thickness_scale=self._thickness_scale,
        )
        hit = cast_ray_against_arteries(origin, direction, target, effective_radii)
        self._picked_vessel = hit
        self._draw_picked_vessel()
        if hasattr(self, "vessel_picked"):
            self.vessel_picked.emit(hit)
        self.render()
        return hit

    def _draw_picked_vessel(self):
        self._clear_highlight_actors()
        hit = getattr(self, "_picked_vessel", None)
        if not hit:
            return

        tube = pv.Line(hit["start"], hit["end"]).tube(
            radius=max(hit["effective_radius"] * 1.35, 1e-5),
            n_sides=16,
            capping=True,
        )
        highlight_actor = self.add_mesh(
            tube,
            color="#ffca28",
            lighting=False,
            reset_camera=False,
        )
        ray_line = pv.Line(hit["ray_origin"], hit["hit_point"])
        ray_actor = self.add_mesh(
            ray_line,
            color="#ff5252",
            line_width=2.5,
            lighting=False,
            reset_camera=False,
        )
        self._highlight_actors = [highlight_actor, ray_actor]

    def set_light_drag_mode(self, active: bool):
        active = bool(active)
        if active == getattr(self, "_light_drag_mode", False):
            return
        self._light_drag_mode = active
        if not active:
            self._dragging_light = False
            self._last_light_drag_pos = None
        if hasattr(self, "setCursor"):
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if active
                else Qt.CursorShape.ArrowCursor
            )
        if hasattr(self, "light_drag_mode_changed"):
            self.light_drag_mode_changed.emit(active)

    def toggle_light_drag_mode(self):
        self.set_light_drag_mode(not getattr(self, "_light_drag_mode", False))

    def move_light_by_screen_delta(self, dx_pixels: float, dy_pixels: float):
        if self._model is None:
            return
        camera_right, camera_up, world_units_per_pixel = (
            self._camera_screen_basis_and_scale()
        )
        world_delta = (
            camera_right * float(dx_pixels) - camera_up * float(dy_pixels)
        ) * world_units_per_pixel
        target = getattr(self, "_transformed_model", None) or self._model
        distance = max(float(target.length), 1e-3)
        scale_unit = 0.45 * distance
        new_offset = tuple(
            float(np.clip(current + delta / scale_unit, -2.0, 2.0))
            for current, delta in zip(self._light_offset, world_delta)
        )
        self.set_light_position(*new_offset)
        if hasattr(self, "light_offset_changed"):
            self.light_offset_changed.emit(*new_offset)

    def eventFilter(self, watched, event):
        if (
            event.type() == QEvent.Type.KeyPress
            and not event.isAutoRepeat()
            and self._model is not None
            and self.isVisible()
        ):
            if event.key() == Qt.Key.Key_L:
                self.toggle_light_drag_mode()
                return True
            if (
                event.key() == Qt.Key.Key_Escape
                and getattr(self, "_light_drag_mode", False)
            ):
                self.set_light_drag_mode(False)
                return True
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event):
        if (
            getattr(self, "_light_drag_mode", False)
            and self._model is not None
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._dragging_light = True
            self._last_light_drag_pos = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return

        if (
            self._ray_casting_enabled
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._press_position = event.position()
        else:
            self._press_position = None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if (
            getattr(self, "_dragging_light", False)
            and getattr(self, "_light_drag_mode", False)
            and self._model is not None
            and self._last_light_drag_pos is not None
        ):
            delta = event.position() - self._last_light_drag_pos
            self._last_light_drag_pos = event.position()
            self.move_light_by_screen_delta(delta.x(), delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (
            getattr(self, "_dragging_light", False)
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self._dragging_light = False
            self._last_light_drag_pos = None
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if getattr(self, "_light_drag_mode", False)
                else Qt.CursorShape.ArrowCursor
            )
            event.accept()
            return

        press_pos = getattr(self, "_press_position", None)
        self._press_position = None
        super().mouseReleaseEvent(event)
        if (
            self._ray_casting_enabled
            and self._model is not None
            and press_pos is not None
            and event.button() == Qt.MouseButton.LeftButton
        ):
            delta = event.position() - press_pos
            if delta.manhattanLength() <= 4.0:
                dpr = float(self.devicePixelRatioF())
                disp_x = event.position().x() * dpr
                disp_y = (self.height() - event.position().y() - 1) * dpr
                self.pick_vessel_at_display(disp_x, disp_y)

    def get_visibility_stats(self):
        return self._visibility_stats

    def set_antialiasing(self, enabled):
        self._anti_aliasing_enabled = bool(enabled)
        self._apply_anti_aliasing()
        if self._model is not None:
            self.render()

    def _apply_anti_aliasing(self):
        set_anti_aliasing(self, self._anti_aliasing_enabled)

    def translate(self, x, y, z):
        if self._model is None:
            raise RuntimeError("Nenhum modelo 3D foi carregado.")
        distance = self._model.length
        self.set_transform_parameters(
            (
                self._translation[0] + x / distance,
                self._translation[1] + y / distance,
                self._translation[2] + z / distance,
            ),
            self._rotation,
            self._scale,
        )

    def translate_by_scene_scale(self, x, y, z):
        if self._model is None:
            raise RuntimeError("Nenhum modelo 3D foi carregado.")
        self.set_transform_parameters(
            (
                self._translation[0] + x * 0.1,
                self._translation[1] + y * 0.1,
                self._translation[2] + z * 0.1,
            ),
            self._rotation,
            self._scale,
        )

    def rotate(self, axis, angle_degrees):
        if self._model is None:
            raise RuntimeError("Nenhum modelo 3D foi carregado.")
        axes = {"x": 0, "y": 1, "z": 2}
        if axis not in axes:
            raise ValueError(f"Eixo de rotação não suportado: {axis}")
        rotation = list(self._rotation)
        rotation[axes[axis]] += angle_degrees
        self.set_transform_parameters(
            self._translation,
            rotation,
            self._scale,
        )

    def scale(self, factor):
        self.set_transform_parameters(
            self._translation,
            self._rotation,
            self._scale * factor,
        )

    def set_transform_parameters(self, translation, rotation, scale):
        if self._model is None:
            raise RuntimeError("Nenhum modelo 3D foi carregado.")

        scene_length = self._model.length
        center = np.asarray(self._model.center, dtype=float)
        transform = translation_matrix(
            *(distance * scene_length for distance in translation)
        )
        for axis, angle in zip(("x", "y", "z"), rotation):
            transform = (
                transform @ rotation_matrix(axis, angle, center)
            )
        transform = transform @ scale_matrix(scale, center)

        self._translation = tuple(float(value) for value in translation)
        self._rotation = tuple(float(value) for value in rotation)
        self._scale = float(scale)
        self._transform_matrix = transform
        self._render_model()

    def reset_transform(self):
        if self._model is None:
            raise RuntimeError("Nenhum modelo 3D foi carregado.")
        self._transform_matrix = np.eye(4)
        self._translation = (0.0, 0.0, 0.0)
        self._rotation = (0.0, 0.0, 0.0)
        self._scale = 1.0
        self._render_model(reset_camera=True)

    def set_camera_view(self, view):
        views = {
            "isometric": self.view_isometric,
            "top": self.view_xy,
            "front": self.view_xz,
            "side": self.view_yz,
        }
        if view not in views:
            raise ValueError(f"Vista de câmera não suportada: {view}")

        views[view]()
        self.reset_camera()
        if self._model is not None and (
            self._painters_enabled
            or not self._z_buffer_enabled
            or self._opacity < 1.0
        ):
            self._render_model()
        else:
            self._update_visibility_stats()
            self.render()

    def set_parallel_projection(self, enabled):
        if enabled:
            self.enable_parallel_projection()
        else:
            self.disable_parallel_projection()
        self.render()

    def wheelEvent(self, event):
        horizontal_delta = event.pixelDelta().x()
        if horizontal_delta == 0:
            horizontal_delta = event.angleDelta().x() / 3

        if self._model is not None and horizontal_delta:
            self._translate_horizontally(horizontal_delta)
            event.accept()
            return

        super().wheelEvent(event)

    def _camera_screen_basis_and_scale(self):
        camera = self.renderer.GetActiveCamera()
        camera_direction = np.asarray(
            camera.GetDirectionOfProjection(), dtype=float
        )
        dir_norm = float(np.linalg.norm(camera_direction))
        if dir_norm > 1e-12:
            camera_direction = camera_direction / dir_norm

        camera_up_hint = np.asarray(camera.GetViewUp(), dtype=float)
        camera_right = np.cross(camera_direction, camera_up_hint)
        right_norm = float(np.linalg.norm(camera_right))
        if right_norm > 1e-12:
            camera_right /= right_norm
        else:
            camera_right = np.array([1.0, 0.0, 0.0], dtype=float)

        camera_up = np.cross(camera_right, camera_direction)
        up_norm = float(np.linalg.norm(camera_up))
        if up_norm > 1e-12:
            camera_up /= up_norm

        viewport_height = max(1, self.height())
        if camera.GetParallelProjection():
            world_units_per_pixel = (
                2 * camera.GetParallelScale() / viewport_height
            )
        else:
            camera_distance = np.linalg.norm(
                np.asarray(camera.GetFocalPoint())
                - np.asarray(camera.GetPosition())
            )
            world_units_per_pixel = (
                2
                * camera_distance
                * np.tan(np.deg2rad(camera.GetViewAngle() / 2))
                / viewport_height
            )
        return camera_right, camera_up, float(world_units_per_pixel)

    def _translate_horizontally(self, pixel_delta):
        if self._model.length <= 0:
            raise RuntimeError("O modelo 3D não possui extensão para translação.")

        camera_right, _, world_units_per_pixel = (
            self._camera_screen_basis_and_scale()
        )
        world_delta = camera_right * pixel_delta * world_units_per_pixel
        translation = tuple(
            float(np.clip(current + delta / self._model.length, -1.0, 1.0))
            for current, delta in zip(self._translation, world_delta)
        )
        self.set_transform_parameters(
            translation,
            self._rotation,
            self._scale,
        )

    def _camera_pose(self):
        camera = getattr(self, "camera", None)
        if camera is None:
            return None, None
        position = np.asarray(camera.position, dtype=float)
        focal = np.asarray(camera.focal_point, dtype=float)
        direction = focal - position
        return position, direction

    def _on_camera_interaction_end(self, *_):
        if self._model is None:
            return
        if (
            self._painters_enabled
            or not self._z_buffer_enabled
            or self._opacity < 1.0
        ):
            self._render_model()
        else:
            self._update_visibility_stats()

    def _update_visibility_stats(self):
        mesh = getattr(self, "_rendered_mesh", None)
        cam_pos, _ = self._camera_pose()
        if mesh is None or cam_pos is None:
            return
        stats = compute_backface_visibility(mesh, cam_pos)
        self._visibility_stats = {
            "front_count": stats["front_count"],
            "back_count": stats["back_count"],
            "total_faces": stats["total_faces"],
            "backface_culling": self._backface_culling,
            "z_buffer_enabled": self._z_buffer_enabled,
            "painters_enabled": self._painters_enabled,
        }
        if hasattr(self, "visibility_stats_updated"):
            self.visibility_stats_updated.emit(self._visibility_stats)

    def _render_model(self, reset_camera=False):
        if self._model is None:
            return

        self.clear()
        self._apply_anti_aliasing()

        transformed_model = self._model.transform(
            self._transform_matrix,
            inplace=False,
        )
        base_key = (
            id(self._model),
            self._transform_matrix.tobytes(),
            float(self._thickness_scale),
            tuple(self._radius_filter),
        )
        if self._cached_base_key == base_key and self._transformed_model is not None:
            display_model = self._transformed_model
            prebuilt_mesh = self._cached_base_mesh
        else:
            display_model = filter_by_radius_fraction(
                transformed_model,
                self._radius_filter[0],
                self._radius_filter[1],
            )
            self._transformed_model = display_model
            prebuilt_mesh = None
        self._apply_lighting(transformed_model)

        cam_pos, cam_dir = self._camera_pose()
        mesh_sink = {}
        if display_model.n_lines > 0:
            self._arterial_actors = add_arterial_mesh(
                self,
                display_model,
                self._color_map,
                thickness_scale=self._thickness_scale,
                use_tubes=True,
                shading=self._shading,
                lighting=self._lighting_enabled,
                backface_culling=self._backface_culling,
                z_buffer_enabled=self._z_buffer_enabled,
                painters_enabled=self._painters_enabled,
                camera_position=cam_pos,
                camera_direction=cam_dir,
                opacity=self._opacity,
                ambient=self._ambient,
                diffuse=self._diffuse,
                specular=self._specular,
                specular_power=self._specular_power,
                texture_on_vessels=(self._texture_target == "vessels"),
                bilinear_filtering=self._bilinear_filtering,
                prebuilt_mesh=prebuilt_mesh,
                mesh_sink=mesh_sink,
            )
            self._rendered_mesh = mesh_sink.get("mesh")
            self._cached_base_mesh = mesh_sink.get("base_mesh")
            self._cached_base_key = base_key
            if self._highlight_major_vessels:
                major = extract_major_vessels(display_model, top_fraction=0.15)
                if major.n_lines > 0:
                    major_mesh = build_tubular_mesh(
                        major,
                        radius_scale=0.0031,
                        thickness_scale=self._thickness_scale,
                    )
                    self.add_mesh(
                        major_mesh,
                        color="#ff6d00",
                        lighting=self._lighting_enabled,
                        reset_camera=False,
                    )
        else:
            self._arterial_actors = []
            self._rendered_mesh = None
            self._cached_base_mesh = None
            self._cached_base_key = None

        self._apply_aux_texture_mesh(transformed_model)
        self._draw_picked_vessel()

        if reset_camera:
            self.reset_camera()

        self._update_visibility_stats()
        self.render()

    def _apply_aux_texture_mesh(self, model):
        if self._texture_target == "plane":
            plane, texture = build_reference_plane_for_model(
                model,
                bilinear=self._bilinear_filtering,
            )
            self.add_mesh(
                plane,
                texture=texture,
                lighting=self._lighting_enabled,
                reset_camera=False,
            )
        elif self._texture_target == "domain":
            domain, texture = build_perfusion_domain_for_model(
                model,
                bilinear=self._bilinear_filtering,
            )
            self.add_mesh(
                domain,
                texture=texture,
                opacity=0.35,
                lighting=self._lighting_enabled,
                reset_camera=False,
            )

    def _apply_lighting(self, model=None):
        if self._light is not None and hasattr(self, "renderer"):
            self.renderer.RemoveLight(self._light)
            self._light = None
        if self._light_marker_actor is not None and hasattr(self, "remove_actor"):
            self.remove_actor(self._light_marker_actor, render=False)
            self._light_marker_actor = None

        target = model if model is not None else self._model
        if target is None or not self._lighting_enabled:
            return

        center = np.asarray(target.center, dtype=float)
        distance = max(float(target.length), 1e-3)
        offset = np.asarray(self._light_offset, dtype=float)
        if float(np.linalg.norm(offset)) <= 1e-9:
            offset = np.array([0.0, 0.0, 1.0])
        light_position = center + (0.45 * distance) * offset
        light_dist = max(float(np.linalg.norm(light_position - center)), 1e-4)

        self._light = configure_light(
            self,
            position=light_position,
            intensity=self._light_intensity,
            light_type=self._light_type,
            focal_point=center,
            color="white",
            attenuation_values=(0.35, 0.0, 1.0 / (light_dist * light_dist)),
        )
        if self._show_light_marker:
            marker_mesh = pv.Sphere(
                radius=max(distance * 0.032, 1e-4),
                center=tuple(light_position),
                theta_resolution=14,
                phi_resolution=14,
            )
            self._light_marker_actor = self.add_mesh(
                marker_mesh,
                color="#ffd54f",
                lighting=False,
                reset_camera=False,
            )
            if self._light_marker_actor is not None and hasattr(
                self._light_marker_actor, "SetUseBounds"
            ):
                self._light_marker_actor.SetUseBounds(False)
