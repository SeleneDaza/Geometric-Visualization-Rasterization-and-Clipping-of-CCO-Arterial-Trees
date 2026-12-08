"""Ray Casting 3D para seleção interativa de vasos arteriais CCO."""

from __future__ import annotations

import numpy as np


def build_picking_ray(ndc_x: float, ndc_y: float, inverse_view_proj):
    """Constrói um raio P(t) = O + tD em espaço mundo a partir de coordenadas NDC."""
    inv_vp = np.asarray(inverse_view_proj, dtype=float)
    if inv_vp.shape != (4, 4):
        raise ValueError("A matriz inversa View-Projection deve ser 4x4.")

    near_clip = np.array([float(ndc_x), float(ndc_y), -1.0, 1.0], dtype=float)
    far_clip = np.array([float(ndc_x), float(ndc_y), 1.0, 1.0], dtype=float)

    near_h = inv_vp @ near_clip
    far_h = inv_vp @ far_clip
    if abs(near_h[3]) < 1e-12 or abs(far_h[3]) < 1e-12:
        raise ValueError("Projeção degenerada ao construir o raio.")

    origin = near_h[:3] / near_h[3]
    far_world = far_h[:3] / far_h[3]
    direction = far_world - origin
    norm = float(np.linalg.norm(direction))
    if norm <= 1e-12:
        raise ValueError("Direção de raio nula.")
    return origin, direction / norm


def build_picking_ray_from_renderer(renderer, display_x: float, display_y: float):
    """Constrói o raio P(t) = O + tD a partir das coordenadas de tela do renderizador VTK."""
    renderer.SetDisplayPoint(float(display_x), float(display_y), 0.0)
    renderer.DisplayToWorld()
    near_h = np.asarray(renderer.GetWorldPoint(), dtype=float)
    near_pt = near_h[:3] / (near_h[3] if abs(near_h[3]) > 1e-12 else 1.0)

    renderer.SetDisplayPoint(float(display_x), float(display_y), 1.0)
    renderer.DisplayToWorld()
    far_h = np.asarray(renderer.GetWorldPoint(), dtype=float)
    far_pt = far_h[:3] / (far_h[3] if abs(far_h[3]) > 1e-12 else 1.0)

    direction = far_pt - near_pt
    norm = float(np.linalg.norm(direction))
    if norm <= 1e-12:
        raise ValueError("Direção de raio nula.")
    return near_pt, direction / norm


def intersect_ray_cylinder(ray_origin, ray_dir, p0, p1, radius: float):
    """Testa a interseção do raio P(t) = O + tD (t > 0) com um cilindro finito com tampas.

    Retorna a menor distância paramétrica t > 0 ou None se não houver interseção.
    """
    o = np.asarray(ray_origin, dtype=float)
    d = np.asarray(ray_dir, dtype=float)
    d_norm = float(np.linalg.norm(d))
    if d_norm <= 1e-12:
        return None
    d = d / d_norm

    a = np.asarray(p0, dtype=float)
    b = np.asarray(p1, dtype=float)
    axis = b - a
    length = float(np.linalg.norm(axis))
    r = float(radius)
    if length <= 1e-12 or r <= 0.0:
        return None

    u = axis / length
    w = o - a

    d_dot_u = float(np.dot(d, u))
    w_dot_u = float(np.dot(w, u))
    d_perp = d - d_dot_u * u
    w_perp = w - w_dot_u * u

    qa = float(np.dot(d_perp, d_perp))
    qb = 2.0 * float(np.dot(d_perp, w_perp))
    qc = float(np.dot(w_perp, w_perp)) - r * r

    candidates = []
    if qa > 1e-12:
        disc = qb * qb - 4.0 * qa * qc
        if disc >= 0.0:
            sqrt_disc = float(np.sqrt(disc))
            for t in ((-qb - sqrt_disc) / (2.0 * qa), (-qb + sqrt_disc) / (2.0 * qa)):
                if t > 1e-7:
                    s = w_dot_u + t * d_dot_u
                    if 0.0 <= s <= length:
                        candidates.append(float(t))

    if abs(d_dot_u) > 1e-12:
        for cap_s, cap_center in ((0.0, a), (length, b)):
            t_cap = (cap_s - w_dot_u) / d_dot_u
            if t_cap > 1e-7:
                hit = o + t_cap * d
                if float(np.dot(hit - cap_center, hit - cap_center)) <= r * r:
                    candidates.append(float(t_cap))

    return min(candidates) if candidates else None


def cast_ray_against_arteries(ray_origin, ray_dir, model, effective_radii):
    """Lança um raio contra os segmentos cilíndricos do modelo CCO e retorna o acerto mais próximo."""
    o = np.asarray(ray_origin, dtype=float)
    d = np.asarray(ray_dir, dtype=float)
    d_norm = float(np.linalg.norm(d))
    if d_norm <= 1e-12 or model.n_lines == 0:
        return None
    d = d / d_norm

    points = np.asarray(model.points, dtype=float)
    radii_orig = (
        np.asarray(model.cell_data["raio"], dtype=float)
        if "raio" in model.cell_data
        else np.ones(model.n_lines, dtype=float)
    )
    eff = np.asarray(effective_radii, dtype=float)

    best_hit = None
    best_t = float("inf")
    for cell_id in range(model.n_lines):
        point_ids = model.get_cell(cell_id).point_ids
        if len(point_ids) != 2:
            continue
        p0 = points[point_ids[0]]
        p1 = points[point_ids[1]]
        t = intersect_ray_cylinder(o, d, p0, p1, float(eff[cell_id]))
        if t is not None and t < best_t:
            best_t = t
            hit_point = o + t * d
            best_hit = {
                "cell_id": int(cell_id),
                "t": float(t),
                "hit_point": tuple(float(v) for v in hit_point),
                "ray_origin": tuple(float(v) for v in o),
                "ray_dir": tuple(float(v) for v in d),
                "start": tuple(float(v) for v in p0),
                "end": tuple(float(v) for v in p1),
                "radius": float(radii_orig[cell_id]),
                "effective_radius": float(eff[cell_id]),
                "length": float(np.linalg.norm(p1 - p0)),
            }
    return best_hit
