"""Configuração das fontes de luz da cena 3D."""

from __future__ import annotations

import numpy as np
import pyvista as pv

LIGHT_TYPES = ("positional", "directional")


def configure_light(
    plotter,
    position,
    intensity=1.0,
    light_type="positional",
    focal_point=(0.0, 0.0, 0.0),
    color="white",
    cone_angle=75.0,
    attenuation_values=None,
):
    """Adiciona e configura uma fonte de luz pontual ou direcional."""
    if light_type not in LIGHT_TYPES:
        raise ValueError(f"Tipo de luz não suportado: {light_type}")

    pos = np.asarray(position, dtype=float)
    focal = np.asarray(focal_point, dtype=float)
    if pos.shape != (3,) or not np.all(np.isfinite(pos)):
        raise ValueError("A posição da luz deve ser um vetor 3D finito.")
    if focal.shape != (3,) or not np.all(np.isfinite(focal)):
        raise ValueError("O ponto focal da luz deve ser um vetor 3D finito.")
    if not np.isfinite(intensity) or intensity < 0:
        raise ValueError("A intensidade da luz deve ser não negativa.")

    light = pv.Light(
        light_type="scene light",
        position=tuple(pos),
        focal_point=tuple(focal),
        color=color,
        intensity=float(intensity),
        positional=(light_type == "positional"),
    )
    if light_type == "positional":
        light.cone_angle = float(cone_angle)
        if attenuation_values is not None:
            light.attenuation_values = tuple(float(v) for v in attenuation_values)

    if plotter is not None and hasattr(plotter, "add_light"):
        plotter.add_light(light)
    return light
