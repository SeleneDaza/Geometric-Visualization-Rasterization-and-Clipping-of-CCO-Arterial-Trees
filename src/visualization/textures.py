"""Mapeamento de textura 3D, coordenadas UV e filtragem bilinear."""

from __future__ import annotations

import numpy as np
import pyvista as pv

TEXTURE_TARGETS = ("none", "plane", "domain", "vessels")


def build_reference_grid_texture(size: int = 32, cells: int = 8) -> np.ndarray:
    """Gera uma textura procedural em grade/xadrez de baixa resolução para evidenciar
    a diferença entre amostragem nearest-neighbor e bilinear filtering."""
    if size < 4 or cells < 1:
        raise ValueError("Parâmetros de textura inválidos.")

    image = np.zeros((size, size, 3), dtype=np.uint8)
    step = max(1, size // cells)
    for y in range(size):
        for x in range(size):
            is_border = (x % step == 0) or (y % step == 0)
            checker = ((x // step) + (y // step)) % 2 == 0
            if is_border:
                image[y, x] = [34, 98, 160]
            elif checker:
                image[y, x] = [235, 242, 250]
            else:
                image[y, x] = [184, 206, 228]
    return image


def build_vascular_texture(size: int = 32) -> np.ndarray:
    """Gera uma textura procedural estriada para aplicação direta em vasos."""
    if size < 4:
        raise ValueError("O tamanho da textura deve ser >= 4.")

    u = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False)
    v = np.linspace(0.0, 2.0 * np.pi, size, endpoint=False)
    uu, vv = np.meshgrid(u, v)
    wave = 0.5 + 0.5 * np.sin(4.0 * uu) * np.cos(2.0 * vv)

    r = np.clip(170 + 75 * wave, 0, 255).astype(np.uint8)
    g = np.clip(45 + 70 * (1.0 - wave), 0, 255).astype(np.uint8)
    b = np.clip(60 + 80 * wave, 0, 255).astype(np.uint8)
    return np.stack([r, g, b], axis=-1)


def sample_nearest(image: np.ndarray, u: float, v: float) -> tuple[float, ...]:
    """Amostragem de textura por vizinho mais próximo (nearest-neighbor)."""
    h, w = image.shape[:2]
    x = int(np.clip(round(float(u) * (w - 1)), 0, w - 1))
    y = int(np.clip(round(float(v) * (h - 1)), 0, h - 1))
    return tuple(float(c) for c in image[y, x])


def sample_bilinear(image: np.ndarray, u: float, v: float) -> tuple[float, ...]:
    """Amostragem de textura por interpolação bilinear em (u, v) in [0, 1]."""
    h, w = image.shape[:2]
    fx = float(np.clip(u, 0.0, 1.0)) * (w - 1)
    fy = float(np.clip(v, 0.0, 1.0)) * (h - 1)

    x0 = int(np.floor(fx))
    y0 = int(np.floor(fy))
    x1 = min(x0 + 1, w - 1)
    y1 = min(y0 + 1, h - 1)

    dx = fx - x0
    dy = fy - y0

    c00 = image[y0, x0].astype(float)
    c10 = image[y0, x1].astype(float)
    c01 = image[y1, x0].astype(float)
    c11 = image[y1, x1].astype(float)

    top = c00 * (1.0 - dx) + c10 * dx
    bottom = c01 * (1.0 - dx) + c11 * dx
    interpolated = top * (1.0 - dy) + bottom * dy
    return tuple(float(c) for c in interpolated)


def compute_planar_uv(points, bounds=None) -> np.ndarray:
    """Calcula coordenadas UV normalizadas a partir da projeção planar (X, Y)."""
    pts = np.asarray(points, dtype=float)
    if pts.size == 0:
        return np.empty((0, 2), dtype=float)

    if bounds is None:
        xmin, xmax = float(pts[:, 0].min()), float(pts[:, 0].max())
        ymin, ymax = float(pts[:, 1].min()), float(pts[:, 1].max())
    else:
        xmin, xmax, ymin, ymax = bounds[:4]

    span_x = max(xmax - xmin, 1e-12)
    span_y = max(ymax - ymin, 1e-12)
    u = np.clip((pts[:, 0] - xmin) / span_x, 0.0, 1.0)
    v = np.clip((pts[:, 1] - ymin) / span_y, 0.0, 1.0)
    return np.column_stack([u, v])


def compute_spherical_uv(points, center=(0.0, 0.0, 0.0)) -> np.ndarray:
    """Calcula coordenadas UV esféricas (azimute u, elevação v) ao redor do centro."""
    pts = np.asarray(points, dtype=float) - np.asarray(center, dtype=float)
    if pts.size == 0:
        return np.empty((0, 2), dtype=float)

    radii = np.linalg.norm(pts, axis=1)
    safe_r = np.where(radii > 1e-12, radii, 1.0)
    theta = np.arctan2(pts[:, 1], pts[:, 0])
    phi = np.arccos(np.clip(pts[:, 2] / safe_r, -1.0, 1.0))
    u = (theta + np.pi) / (2.0 * np.pi)
    v = phi / np.pi
    return np.column_stack([u, v])


def create_pyvista_texture(image: np.ndarray, bilinear: bool = True) -> pv.Texture:
    """Cria uma textura PyVista configurada com interpolação bilinear ou nearest."""
    texture = pv.Texture(np.asarray(image, dtype=np.uint8))
    texture.interpolate = bool(bilinear)
    return texture


def build_reference_plane_for_model(model, bilinear: bool = True):
    """Constrói um plano de referência texturizado abaixo da caixa delimitadora."""
    bounds = model.bounds
    cx, cy, _ = model.center
    span = max(bounds[1] - bounds[0], bounds[3] - bounds[2], model.length * 0.5, 1e-3)
    size = span * 1.4
    z_floor = bounds[4] - span * 0.12

    plane = pv.Plane(
        center=(cx, cy, z_floor),
        direction=(0.0, 0.0, 1.0),
        i_size=size,
        j_size=size,
        i_resolution=16,
        j_resolution=16,
    )
    plane.active_texture_coordinates = compute_planar_uv(plane.points)
    texture = create_pyvista_texture(build_reference_grid_texture(), bilinear=bilinear)
    return plane, texture


def build_perfusion_domain_for_model(model, bilinear: bool = True):
    """Constrói uma esfera auxiliar do domínio de perfusão com mapeamento UV esférico."""
    center = tuple(float(c) for c in model.center)
    radius = max(float(model.length) * 0.55, 1e-3)
    sphere = pv.Sphere(
        radius=radius,
        center=center,
        theta_resolution=32,
        phi_resolution=24,
    )
    sphere.active_texture_coordinates = compute_spherical_uv(sphere.points, center=center)
    texture = create_pyvista_texture(build_reference_grid_texture(), bilinear=bilinear)
    return sphere, texture
