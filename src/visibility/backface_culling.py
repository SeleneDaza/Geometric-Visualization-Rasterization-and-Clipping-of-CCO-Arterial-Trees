"""Implementação e configuração de Back-Face Culling."""

from __future__ import annotations

import numpy as np


def _face_centroids_and_normals(mesh):
    """Return face centroids and unit outward normals for a triangulated PolyData."""
    points = np.asarray(mesh.points, dtype=float)
    if mesh.n_cells == 0 or points.size == 0:
        return np.empty((0, 3), dtype=float), np.empty((0, 3), dtype=float)

    if getattr(mesh, "is_all_triangles", False):
        triangles = np.asarray(mesh.faces, dtype=np.int64).reshape(-1, 4)[:, 1:]
        v0 = points[triangles[:, 0]]
        v1 = points[triangles[:, 1]]
        v2 = points[triangles[:, 2]]
        centroids = (v0 + v1 + v2) / 3.0
        raw_normals = np.cross(v1 - v0, v2 - v0)
    else:
        centroids = np.asarray(mesh.cell_centers().points, dtype=float)
        if "Normals" in mesh.cell_data:
            raw_normals = np.asarray(mesh.cell_data["Normals"], dtype=float)
        else:
            raw_normals = np.asarray(
                mesh.compute_normals(cell_normals=True, point_normals=False).cell_normals,
                dtype=float,
            )

    norms = np.linalg.norm(raw_normals, axis=1, keepdims=True)
    safe_norms = np.where(norms > 1e-12, norms, 1.0)
    unit_normals = raw_normals / safe_norms
    return centroids, unit_normals


def compute_backface_visibility(mesh, camera_position):
    """Evaluate front/back face classification using the sign of N · V.

    Here N is the outward face normal and V = normalize(camera_position - centroid)
    points from the surface toward the viewer. Faces with N · V > 0 are front-facing.
    """
    cam = np.asarray(camera_position, dtype=float)
    if cam.shape != (3,) or not np.all(np.isfinite(cam)):
        raise ValueError("A posição da câmera deve ser um vetor 3D finito.")

    centroids, normals = _face_centroids_and_normals(mesh)
    if len(centroids) == 0:
        empty = np.empty(0, dtype=float)
        return {
            "dots": empty,
            "front_mask": np.empty(0, dtype=bool),
            "front_count": 0,
            "back_count": 0,
            "total_faces": 0,
        }

    view_vectors = cam - centroids
    view_norms = np.linalg.norm(view_vectors, axis=1, keepdims=True)
    safe_view_norms = np.where(view_norms > 1e-12, view_norms, 1.0)
    unit_view = view_vectors / safe_view_norms

    dots = np.einsum("ij,ij->i", normals, unit_view)
    front_mask = dots > 0.0
    front_count = int(np.count_nonzero(front_mask))
    total_faces = int(dots.size)
    return {
        "dots": dots,
        "front_mask": front_mask,
        "front_count": front_count,
        "back_count": total_faces - front_count,
        "total_faces": total_faces,
    }


def _iter_target_actors(target):
    if target is None:
        return []
    if hasattr(target, "prop"):
        return [target]
    renderer = getattr(target, "renderer", None)
    if renderer is not None and hasattr(renderer, "GetActors"):
        collection = renderer.GetActors()
        collection.InitTraversal()
        actors = []
        while (actor := collection.GetNextActor()) is not None:
            actors.append(actor)
        return actors
    actors_dict = getattr(target, "actors", None)
    if isinstance(actors_dict, dict):
        return list(actors_dict.values())
    return []


def configure_backface_culling(plotter, enabled=True):
    """Configura a remoção de faces voltadas para longe da câmera."""
    mode = "back" if enabled else "none"
    flag = 1 if enabled else 0
    configured = []
    for actor in _iter_target_actors(plotter):
        prop = getattr(actor, "prop", None)
        if prop is not None and hasattr(prop, "culling"):
            prop.culling = mode
            configured.append(actor)
        elif hasattr(actor, "GetProperty"):
            actor.GetProperty().SetBackfaceCulling(flag)
            configured.append(actor)
    return configured
