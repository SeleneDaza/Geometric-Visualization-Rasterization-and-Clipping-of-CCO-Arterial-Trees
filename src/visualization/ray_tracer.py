"""Mini Ray Tracer recursivo para cena geométrica simplificada (esfera, plano, cilindros)."""

from __future__ import annotations

import time
import numpy as np

from lighting.shading import compute_phong_illumination
from visualization.ray_casting import intersect_ray_cylinder


def intersect_ray_sphere(ray_origin, ray_dir, center, radius: float):
    """Interseção analítica entre raio P(t) = O + tD (t > 0) e esfera."""
    o = np.asarray(ray_origin, dtype=float)
    d = np.asarray(ray_dir, dtype=float)
    c = np.asarray(center, dtype=float)
    oc = o - c

    b = 2.0 * float(np.dot(oc, d))
    c_term = float(np.dot(oc, oc)) - float(radius) ** 2
    disc = b * b - 4.0 * c_term
    if disc < 0.0:
        return None
    sqrt_disc = float(np.sqrt(disc))
    for t in ((-b - sqrt_disc) * 0.5, (-b + sqrt_disc) * 0.5):
        if t > 1e-5:
            return float(t)
    return None


def intersect_ray_plane(ray_origin, ray_dir, plane_point, plane_normal):
    """Interseção entre raio P(t) = O + tD (t > 0) e plano infinito."""
    o = np.asarray(ray_origin, dtype=float)
    d = np.asarray(ray_dir, dtype=float)
    p0 = np.asarray(plane_point, dtype=float)
    n = np.asarray(plane_normal, dtype=float)

    denom = float(np.dot(d, n))
    if abs(denom) < 1e-8:
        return None
    t = float(np.dot(p0 - o, n)) / denom
    return t if t > 1e-5 else None


def _cylinder_normal_at_point(point, p0, p1, radius: float):
    axis = p1 - p0
    length = float(np.linalg.norm(axis))
    u = axis / max(length, 1e-12)
    s = float(np.dot(point - p0, u))
    if s <= 1e-4:
        return -u
    if s >= length - 1e-4:
        return u
    proj = p0 + s * u
    radial = point - proj
    norm = float(np.linalg.norm(radial))
    return radial / norm if norm > 1e-12 else np.array([0.0, 1.0, 0.0])


def default_demo_scene():
    """Cena simplificada com esfera refletiva, plano quadriculado e bifurcação arterial."""
    return {
        "camera_pos": np.array([0.0, 1.15, 3.3], dtype=float),
        "camera_target": np.array([0.0, 0.25, 0.0], dtype=float),
        "light_pos": np.array([2.2, 3.0, 2.4], dtype=float),
        "light_intensity": 1.15,
        "background": np.array([0.09, 0.12, 0.18], dtype=float),
        "plane": {
            "point": np.array([0.0, -0.5, 0.0], dtype=float),
            "normal": np.array([0.0, 1.0, 0.0], dtype=float),
            "reflectivity": 0.22,
            "kd": 0.75,
            "ks": 0.15,
            "shininess": 16.0,
        },
        "spheres": [
            {
                "center": np.array([-0.65, 0.05, -0.15], dtype=float),
                "radius": 0.55,
                "color": np.array([0.16, 0.58, 0.88], dtype=float),
                "reflectivity": 0.55,
                "kd": 0.65,
                "ks": 0.75,
                "shininess": 64.0,
            }
        ],
        "cylinders": [
            {
                "p0": np.array([0.55, -0.5, 0.15], dtype=float),
                "p1": np.array([0.55, 0.45, -0.05], dtype=float),
                "radius": 0.22,
                "color": np.array([0.85, 0.22, 0.24], dtype=float),
                "reflectivity": 0.28,
                "kd": 0.75,
                "ks": 0.60,
                "shininess": 42.0,
            },
            {
                "p0": np.array([0.55, 0.45, -0.05], dtype=float),
                "p1": np.array([1.05, 1.05, -0.20], dtype=float),
                "radius": 0.14,
                "color": np.array([0.92, 0.45, 0.24], dtype=float),
                "reflectivity": 0.25,
                "kd": 0.75,
                "ks": 0.55,
                "shininess": 36.0,
            },
        ],
    }


def _find_closest_hit(origin, direction, scene):
    best_t = float("inf")
    best_hit = None

    for sphere in scene["spheres"]:
        t = intersect_ray_sphere(origin, direction, sphere["center"], sphere["radius"])
        if t is not None and t < best_t:
            best_t = t
            pt = origin + t * direction
            normal = (pt - sphere["center"]) / sphere["radius"]
            best_hit = {
                "t": t,
                "point": pt,
                "normal": normal,
                "color": sphere["color"],
                "reflectivity": sphere["reflectivity"],
                "kd": sphere["kd"],
                "ks": sphere["ks"],
                "shininess": sphere["shininess"],
            }

    for cyl in scene["cylinders"]:
        t = intersect_ray_cylinder(origin, direction, cyl["p0"], cyl["p1"], cyl["radius"])
        if t is not None and t < best_t:
            best_t = t
            pt = origin + t * direction
            normal = _cylinder_normal_at_point(pt, cyl["p0"], cyl["p1"], cyl["radius"])
            best_hit = {
                "t": t,
                "point": pt,
                "normal": normal,
                "color": cyl["color"],
                "reflectivity": cyl["reflectivity"],
                "kd": cyl["kd"],
                "ks": cyl["ks"],
                "shininess": cyl["shininess"],
            }

    plane = scene["plane"]
    t_plane = intersect_ray_plane(origin, direction, plane["point"], plane["normal"])
    if t_plane is not None and t_plane < best_t and t_plane < 35.0:
        pt = origin + t_plane * direction
        checker = (int(np.floor(pt[0] * 2.0)) + int(np.floor(pt[2] * 2.0))) % 2
        color = (
            np.array([0.85, 0.88, 0.92], dtype=float)
            if checker == 0
            else np.array([0.26, 0.32, 0.40], dtype=float)
        )
        best_hit = {
            "t": t_plane,
            "point": pt,
            "normal": plane["normal"],
            "color": color,
            "reflectivity": plane["reflectivity"],
            "kd": plane["kd"],
            "ks": plane["ks"],
            "shininess": plane["shininess"],
        }

    return best_hit


def _is_in_shadow(point, normal, light_pos, scene) -> bool:
    to_light = light_pos - point
    dist = float(np.linalg.norm(to_light))
    if dist <= 1e-8:
        return False
    light_dir = to_light / dist
    shadow_origin = point + normal * 1e-4
    blocker = _find_closest_hit(shadow_origin, light_dir, scene)
    return blocker is not None and blocker["t"] < dist - 1e-4


def trace_ray(
    origin,
    direction,
    scene,
    depth: int = 0,
    max_depth: int = 2,
    enable_shadows: bool = True,
    enable_reflections: bool = True,
    stats: dict | None = None,
) -> np.ndarray:
    """Traça um raio recursivamente combinando Phong local, sombras e reflexões."""
    if stats is not None:
        stats["total_rays"] += 1

    hit = _find_closest_hit(origin, direction, scene)
    if hit is None:
        return scene["background"].copy()

    pt = hit["point"]
    normal = hit["normal"]
    view_dir = -direction
    light_vec = scene["light_pos"] - pt
    light_dist = float(np.linalg.norm(light_vec))
    light_dir = light_vec / max(light_dist, 1e-12)

    in_shadow = False
    if enable_shadows:
        if stats is not None:
            stats["shadow_rays"] += 1
        in_shadow = _is_in_shadow(pt, normal, scene["light_pos"], scene)

    if in_shadow:
        local_color = 0.16 * hit["color"]
    else:
        phong = compute_phong_illumination(
            normal=normal,
            view_dir=view_dir,
            light_dir=light_dir,
            ka=0.16,
            kd=hit["kd"],
            ks=hit["ks"],
            shininess=hit["shininess"],
            light_intensity=scene["light_intensity"],
            surface_color=hit["color"],
        )
        local_color = np.asarray(phong["color"], dtype=float)

    refl = float(hit["reflectivity"])
    if enable_reflections and refl > 0.0 and depth < max_depth:
        if stats is not None:
            stats["reflection_rays"] += 1
        reflect_dir = direction - 2.0 * float(np.dot(direction, normal)) * normal
        reflect_dir /= max(float(np.linalg.norm(reflect_dir)), 1e-12)
        reflect_origin = pt + normal * 1e-4
        reflected_color = trace_ray(
            reflect_origin,
            reflect_dir,
            scene,
            depth=depth + 1,
            max_depth=max_depth,
            enable_shadows=enable_shadows,
            enable_reflections=enable_reflections,
            stats=stats,
        )
        local_color = (1.0 - refl) * local_color + refl * reflected_color

    return np.clip(local_color, 0.0, 1.0)


def render_ray_traced_image(
    width: int = 200,
    height: int = 140,
    mode: str = "ray_tracing",
    max_depth: int = 2,
    enable_shadows: bool = True,
    enable_reflections: bool = True,
    scene: dict | None = None,
):
    """Renderiza a cena em RGB uint8 comparando Ray Casting vs Ray Tracing."""
    if mode not in ("ray_casting", "ray_tracing"):
        raise ValueError(f"Modo inválido: {mode}")

    if mode == "ray_casting":
        use_shadows = False
        use_reflections = False
        depth_limit = 0
    else:
        use_shadows = bool(enable_shadows)
        use_reflections = bool(enable_reflections)
        depth_limit = int(max(0, max_depth))

    scene_data = scene if scene is not None else default_demo_scene()
    cam_pos = scene_data["camera_pos"]
    cam_target = scene_data["camera_target"]
    forward = cam_target - cam_pos
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.array([0.0, 1.0, 0.0], dtype=float))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)

    aspect = width / float(height)
    fov_scale = np.tan(np.deg2rad(48.0 * 0.5))
    image = np.zeros((height, width, 3), dtype=np.uint8)
    stats = {
        "primary_rays": width * height,
        "shadow_rays": 0,
        "reflection_rays": 0,
        "total_rays": 0,
        "elapsed_ms": 0.0,
    }

    t0 = time.perf_counter()
    for py in range(height):
        ndc_y = (1.0 - 2.0 * (py + 0.5) / height) * fov_scale
        for px in range(width):
            ndc_x = (2.0 * (px + 0.5) / width - 1.0) * aspect * fov_scale
            ray_dir = forward + ndc_x * right + ndc_y * up
            ray_dir /= np.linalg.norm(ray_dir)
            color = trace_ray(
                cam_pos,
                ray_dir,
                scene_data,
                depth=0,
                max_depth=depth_limit,
                enable_shadows=use_shadows,
                enable_reflections=use_reflections,
                stats=stats,
            )
            image[py, px] = (np.clip(color, 0.0, 1.0) * 255.0).astype(np.uint8)
    stats["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
    return image, stats
