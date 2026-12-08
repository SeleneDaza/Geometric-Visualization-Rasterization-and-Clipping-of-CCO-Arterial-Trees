"""Composição alfa (Alpha Blending) e presets de transparência 3D."""

from __future__ import annotations

import numpy as np

OPACITY_PRESETS = (
    ("Opaco (1.00)", 1.0),
    ("Translúcido (0.60)", 0.60),
    ("Transparente (0.25)", 0.25),
)


def validate_opacity(opacity: float) -> float:
    value = float(opacity)
    if not np.isfinite(value) or value < 0.05 or value > 1.0:
        raise ValueError("A opacidade deve estar no intervalo [0.05, 1.0].")
    return value


def alpha_composite(src_color, src_alpha: float, dst_color):
    """Equação clássica de composição alfa (operador Over):
    C_out = alpha * C_src + (1 - alpha) * C_dst.
    """
    alpha = float(np.clip(src_alpha, 0.0, 1.0))
    src = np.asarray(src_color, dtype=float)
    dst = np.asarray(dst_color, dtype=float)
    if src.shape != dst.shape:
        raise ValueError("As cores de origem e destino devem ter o mesmo formato.")
    return tuple(float(c) for c in (alpha * src + (1.0 - alpha) * dst))


def compose_layers(layers, background=(0.0, 0.0, 0.0)):
    """Compõe sequencialmente uma lista ordenada (back-to-front) de (cor, alpha)."""
    current = np.asarray(background, dtype=float)
    for color, alpha in layers:
        current = np.asarray(alpha_composite(color, alpha, current), dtype=float)
    return tuple(float(c) for c in current)
