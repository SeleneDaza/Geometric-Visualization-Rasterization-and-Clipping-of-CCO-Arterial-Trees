"""Configuração dos modelos de sombreamento e iluminação local (Phong)."""

from __future__ import annotations

import numpy as np

SHADING_MODELS = ("flat", "gouraud", "phong")


def compute_phong_illumination(
    normal,
    view_dir,
    light_dir,
    ka=0.15,
    kd=0.75,
    ks=0.55,
    shininess=32.0,
    light_intensity=1.0,
    surface_color=(1.0, 1.0, 1.0),
    light_color=(1.0, 1.0, 1.0),
):
    """Calcula a cor resultante pelo modelo de reflexão de Phong (ambiente + difusa + especular)."""
    n = np.asarray(normal, dtype=float)
    v = np.asarray(view_dir, dtype=float)
    l = np.asarray(light_dir, dtype=float)
    n_norm = float(np.linalg.norm(n))
    v_norm = float(np.linalg.norm(v))
    l_norm = float(np.linalg.norm(l))
    if n_norm <= 1e-12 or v_norm <= 1e-12 or l_norm <= 1e-12:
        raise ValueError("Os vetores normal, visão e luz devem ser não nulos.")

    n = n / n_norm
    v = v / v_norm
    l = l / l_norm

    base = np.asarray(surface_color, dtype=float)
    lcol = np.asarray(light_color, dtype=float) * float(light_intensity)

    ambient_term = float(ka) * base
    n_dot_l = max(0.0, float(np.dot(n, l)))
    diffuse_term = float(kd) * n_dot_l * base * lcol

    specular_term = np.zeros(3, dtype=float)
    if n_dot_l > 0.0 and ks > 0.0:
        reflection = 2.0 * n_dot_l * n - l
        r_dot_v = max(0.0, float(np.dot(reflection, v)))
        specular_term = float(ks) * (r_dot_v ** float(shininess)) * lcol

    total = np.clip(ambient_term + diffuse_term + specular_term, 0.0, 1.0)
    return {
        "color": tuple(float(c) for c in total),
        "ambient": tuple(float(c) for c in ambient_term),
        "diffuse": tuple(float(c) for c in diffuse_term),
        "specular": tuple(float(c) for c in specular_term),
        "n_dot_l": n_dot_l,
    }


def configure_shading(
    actor,
    model="phong",
    ambient=0.15,
    diffuse=0.75,
    specular=0.55,
    specular_power=32.0,
):
    """Configura o modelo de sombreamento e coeficientes de material da superfície."""
    if model not in SHADING_MODELS:
        raise ValueError(f"Modelo de sombreamento não suportado: {model}")

    if actor is None:
        return None

    prop = getattr(actor, "prop", None)
    if prop is not None:
        prop.interpolation = model
        prop.ambient = float(np.clip(ambient, 0.0, 1.0))
        prop.diffuse = float(np.clip(diffuse, 0.0, 1.0))
        prop.specular = float(np.clip(specular, 0.0, 1.0))
        prop.specular_power = float(max(1.0, specular_power))
    elif hasattr(actor, "GetProperty"):
        vtk_prop = actor.GetProperty()
        modes = {
            "flat": vtk_prop.SetInterpolationToFlat,
            "gouraud": vtk_prop.SetInterpolationToGouraud,
            "phong": vtk_prop.SetInterpolationToPhong,
        }
        modes[model]()
        vtk_prop.SetAmbient(float(np.clip(ambient, 0.0, 1.0)))
        vtk_prop.SetDiffuse(float(np.clip(diffuse, 0.0, 1.0)))
        vtk_prop.SetSpecular(float(np.clip(specular, 0.0, 1.0)))
        vtk_prop.SetSpecularPower(float(max(1.0, specular_power)))
    return actor
