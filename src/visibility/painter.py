"""Implementação da ordenação de objetos pelo algoritmo do Pintor."""

from __future__ import annotations

import numpy as np
import pyvista as pv


def _extract_center(obj):
    if isinstance(obj, dict):
        for key in ("center", "centroid", "position"):
            if key in obj:
                return np.asarray(obj[key], dtype=float)
    if isinstance(obj, (tuple, list)) and len(obj) == 2:
        candidate = np.asarray(obj[1], dtype=float)
        if candidate.shape == (3,):
            return candidate
    if hasattr(obj, "center"):
        return np.asarray(obj.center, dtype=float)
    raise ValueError(
        "Cada objeto deve fornecer 'center', 'centroid', 'position' ou tupla (obj, pos)."
    )


def _compute_depths(centers, camera_position, camera_direction=None):
    cam = np.asarray(camera_position, dtype=float)
    if cam.shape != (3,) or not np.all(np.isfinite(cam)):
        raise ValueError("A posição da câmera deve ser um vetor 3D finito.")

    if centers.size == 0:
        return np.empty(0, dtype=float)

    offsets = centers - cam
    if camera_direction is not None:
        direction = np.asarray(camera_direction, dtype=float)
        norm = float(np.linalg.norm(direction))
        if norm > 1e-12:
            return offsets @ (direction / norm)
    return np.linalg.norm(offsets, axis=1)


def sort_by_depth(objects, camera_position, camera_direction=None, reverse=False):
    """Ordena objetos de acordo com sua profundidade em relação à câmera.

    Por padrão ordena de trás para frente (far-to-near), conforme o Algoritmo
    do Pintor. Quando `reverse=True`, ordena de frente para trás (útil para
    demonstrar falhas de visibilidade sem Z-Buffer).
    """
    items = list(objects)
    if len(items) <= 1:
        return items

    centers = np.vstack([_extract_center(obj) for obj in items])
    depths = _compute_depths(centers, camera_position, camera_direction)
    order = np.argsort(depths if reverse else -depths, kind="mergesort")
    return [items[int(index)] for index in order]


def sort_polydata_by_depth(
    mesh,
    camera_position,
    camera_direction=None,
    reverse=False,
):
    """Reordena as células de um PolyData por profundidade (far-to-near por padrão)."""
    if not isinstance(mesh, pv.PolyData):
        raise TypeError("A malha deve ser um objeto pv.PolyData.")

    if mesh.n_cells <= 1:
        return mesh.copy()

    points = np.asarray(mesh.points, dtype=float)
    if getattr(mesh, "is_all_triangles", False):
        faces = np.asarray(mesh.faces, dtype=np.int64).reshape(-1, 4)
        centers = points[faces[:, 1:]].mean(axis=1)
        depths = _compute_depths(centers, camera_position, camera_direction)
        order = np.argsort(depths if reverse else -depths, kind="mergesort")

        sorted_mesh = pv.PolyData(points.copy(), faces[order].ravel())
        for name, array in mesh.point_data.items():
            sorted_mesh.point_data[name] = np.asarray(array).copy()
        for name, array in mesh.cell_data.items():
            sorted_mesh.cell_data[name] = np.asarray(array)[order]
        return sorted_mesh

    centers = np.asarray(mesh.cell_centers().points, dtype=float)
    depths = _compute_depths(centers, camera_position, camera_direction)
    order = np.argsort(depths if reverse else -depths, kind="mergesort")
    return mesh.extract_cells(order)
