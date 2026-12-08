"""Módulo de remoção de superfícies escondidas (visibilidade 3D)."""

from .backface_culling import compute_backface_visibility, configure_backface_culling
from .painter import sort_by_depth, sort_polydata_by_depth
from .z_buffer import (
    configure_z_buffer,
    ensure_ordered_translucent_pass,
    simulate_z_buffer_test,
)

__all__ = [
    "compute_backface_visibility",
    "configure_backface_culling",
    "configure_z_buffer",
    "ensure_ordered_translucent_pass",
    "simulate_z_buffer_test",
    "sort_by_depth",
    "sort_polydata_by_depth",
]
