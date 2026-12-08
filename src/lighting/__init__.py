"""Módulo de fontes de luz e modelos de iluminação/sombreamento."""

from .lights import LIGHT_TYPES, configure_light
from .shading import SHADING_MODELS, compute_phong_illumination, configure_shading

__all__ = [
    "LIGHT_TYPES",
    "SHADING_MODELS",
    "compute_phong_illumination",
    "configure_light",
    "configure_shading",
]
