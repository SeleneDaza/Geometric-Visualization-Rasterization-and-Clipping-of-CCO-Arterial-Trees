"""Métricas geométricas, filtro por intervalo de raio e destaque de vasos principais."""

from __future__ import annotations

import numpy as np
import pyvista as pv


def compute_vascular_metrics(model) -> dict:
    """Calcula métricas geométricas simples para uma árvore CCO em PolyData."""
    if not isinstance(model, pv.PolyData) or model.n_lines == 0:
        return {
            "segment_count": 0,
            "total_length": 0.0,
            "mean_length": 0.0,
            "estimated_volume": 0.0,
            "estimated_surface_area": 0.0,
            "min_radius": 0.0,
            "max_radius": 0.0,
            "mean_radius": 0.0,
            "bifurcations": 0,
            "terminals": 0,
        }

    points = np.asarray(model.points, dtype=float)
    radii = (
        np.asarray(model.cell_data["raio"], dtype=float)
        if "raio" in model.cell_data
        else np.ones(model.n_lines, dtype=float)
    )

    lengths = []
    degrees = np.zeros(model.n_points, dtype=int)
    for cell_id in range(model.n_lines):
        ids = model.get_cell(cell_id).point_ids
        if len(ids) < 2:
            continue
        p0 = points[ids[0]]
        p1 = points[ids[1]]
        lengths.append(float(np.linalg.norm(p1 - p0)))
        degrees[ids[0]] += 1
        degrees[ids[1]] += 1

    lengths_arr = np.asarray(lengths, dtype=float)
    valid_radii = radii[: len(lengths_arr)]
    total_length = float(lengths_arr.sum()) if lengths_arr.size else 0.0
    volume = (
        float(np.sum(np.pi * (valid_radii ** 2) * lengths_arr))
        if lengths_arr.size
        else 0.0
    )
    surface_area = (
        float(np.sum(2.0 * np.pi * valid_radii * lengths_arr))
        if lengths_arr.size
        else 0.0
    )
    bifurcations = int(np.count_nonzero(degrees >= 3))
    leaf_nodes = int(np.count_nonzero(degrees == 1))
    terminals = max(0, leaf_nodes - 1) if leaf_nodes > 1 else leaf_nodes

    return {
        "segment_count": int(len(lengths_arr)),
        "total_length": total_length,
        "mean_length": float(lengths_arr.mean()) if lengths_arr.size else 0.0,
        "estimated_volume": volume,
        "estimated_surface_area": surface_area,
        "min_radius": float(valid_radii.min()) if valid_radii.size else 0.0,
        "max_radius": float(valid_radii.max()) if valid_radii.size else 0.0,
        "mean_radius": float(valid_radii.mean()) if valid_radii.size else 0.0,
        "bifurcations": bifurcations,
        "terminals": terminals,
    }


def filter_by_radius_fraction(model, min_fraction: float = 0.0, max_fraction: float = 1.0):
    """Filtra segmentos de linha cujo raio esteja dentro da faixa normalizada [min_f, max_f]."""
    if "raio" not in model.cell_data or model.n_lines == 0:
        return model.copy()

    low_f = float(np.clip(min(min_fraction, max_fraction), 0.0, 1.0))
    high_f = float(np.clip(max(min_fraction, max_fraction), 0.0, 1.0))
    if low_f <= 0.0 and high_f >= 1.0:
        return model.copy()

    radii = np.asarray(model.cell_data["raio"], dtype=float)
    r_min = float(np.nanmin(radii))
    r_max = float(np.nanmax(radii))
    spread = r_max - r_min
    low_val = r_min + low_f * spread
    high_val = r_min + high_f * spread

    mask = (radii >= low_val - 1e-12) & (radii <= high_val + 1e-12)
    if not np.any(mask):
        return pv.PolyData()

    # Keep line topology cleanly via extract_cells -> PolyData
    selected_indices = np.flatnonzero(mask)
    points = np.asarray(model.points, dtype=float)
    lines = []
    for idx in selected_indices:
        ids = model.get_cell(int(idx)).point_ids
        lines.extend([len(ids), *ids])
    filtered = pv.PolyData(points.copy(), lines=np.asarray(lines, dtype=np.int64))
    for name, arr in model.cell_data.items():
        filtered.cell_data[name] = np.asarray(arr)[selected_indices]
    return filtered


def extract_major_vessels(model, top_fraction: float = 0.15):
    """Extrai o vaso raiz e os maiores vasos (top_fraction por raio)."""
    if "raio" not in model.cell_data or model.n_lines == 0:
        return pv.PolyData()

    radii = np.asarray(model.cell_data["raio"], dtype=float)
    k = max(1, int(np.ceil(len(radii) * float(np.clip(top_fraction, 0.01, 1.0)))))
    threshold = float(np.sort(radii)[-k])
    selected = np.flatnonzero(radii >= threshold - 1e-12)

    points = np.asarray(model.points, dtype=float)
    lines = []
    for idx in selected:
        ids = model.get_cell(int(idx)).point_ids
        lines.extend([len(ids), *ids])
    major = pv.PolyData(points.copy(), lines=np.asarray(lines, dtype=np.int64))
    major.cell_data["raio"] = radii[selected]
    return major
