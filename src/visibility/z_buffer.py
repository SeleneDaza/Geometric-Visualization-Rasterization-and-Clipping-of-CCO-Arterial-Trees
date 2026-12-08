"""Configuração e demonstração do algoritmo Z-Buffer (Depth Test)."""

from __future__ import annotations

import numpy as np

try:
    import vtkmodules.vtkRenderingOpenGL2 as _vtk_gl2
except ImportError:  # pragma: no cover - fallback when VTK OpenGL2 is absent
    _vtk_gl2 = None


def simulate_z_buffer_test(depth_buffer, color_buffer, fragments, enabled=True):
    """Software Z-Buffer test for educational comparison with/without Depth Test.

    Parameters
    ----------
    depth_buffer : np.ndarray
        2D float array initialized to +inf (or 1.0 in NDC). Modified in-place on a copy.
    color_buffer : np.ndarray
        3D array (H, W, C) holding framebuffer colors. Modified in-place on a copy.
    fragments : iterable of (x, y, z, color)
        Fragments to rasterize in sequence.
    enabled : bool
        When True, writes only if z < depth_buffer[y, x]. When False, overwrites
        unconditionally (last drawn fragment wins regardless of depth).
    """
    zbuf = np.array(depth_buffer, dtype=float, copy=True)
    cbuf = np.array(color_buffer, copy=True)
    height, width = zbuf.shape
    written = 0

    for x, y, z, color in fragments:
        xi = int(x)
        yi = int(y)
        if xi < 0 or xi >= width or yi < 0 or yi >= height:
            continue
        zf = float(z)
        if not enabled or zf < zbuf[yi, xi]:
            zbuf[yi, xi] = zf
            cbuf[yi, xi] = color
            written += 1

    return zbuf, cbuf, written


def ensure_ordered_translucent_pass(plotter):
    """Disable VTK's order-independent translucency so draw order and depth-write
    disabling take effect directly in OpenGL."""
    renderer = getattr(plotter, "renderer", None)
    if renderer is None or _vtk_gl2 is None:
        return False

    if hasattr(renderer, "SetUseDepthPeeling"):
        renderer.SetUseDepthPeeling(False)

    render_steps = _vtk_gl2.vtkRenderStepsPass()
    render_steps.SetTranslucentPass(_vtk_gl2.vtkTranslucentPass())
    if hasattr(renderer, "SetPass"):
        renderer.SetPass(render_steps)
    return True


def _iter_actors(plotter, actors=None):
    if actors is not None:
        return [actor for actor in actors if actor is not None]
    renderer = getattr(plotter, "renderer", None)
    if renderer is not None and hasattr(renderer, "GetActors"):
        collection = renderer.GetActors()
        collection.InitTraversal()
        found = []
        while (actor := collection.GetNextActor()) is not None:
            found.append(actor)
        return found
    actors_dict = getattr(plotter, "actors", None)
    if isinstance(actors_dict, dict):
        return list(actors_dict.values())
    return []


def configure_z_buffer(plotter, enabled=True, actors=None, base_opacity=1.0):
    """Configura o teste/escrita de profundidade do renderizador.

    When `enabled` is False and `base_opacity` is 1.0, forces actors through VTK's
    standard translucent pass (with depth-buffer writes disabled and opacity=0.996)
    so rendering order dictates occlusion instead of the Z-buffer.
    """
    ensure_ordered_translucent_pass(plotter)
    target_opacity = float(np.clip(base_opacity, 0.05, 1.0))
    if not enabled and target_opacity >= 1.0:
        target_opacity = 0.996

    updated = []
    for actor in _iter_actors(plotter, actors):
        prop = getattr(actor, "prop", None)
        if prop is not None and hasattr(prop, "opacity"):
            prop.opacity = target_opacity
            updated.append(actor)
        elif hasattr(actor, "GetProperty"):
            actor.GetProperty().SetOpacity(target_opacity)
            updated.append(actor)
    return updated
