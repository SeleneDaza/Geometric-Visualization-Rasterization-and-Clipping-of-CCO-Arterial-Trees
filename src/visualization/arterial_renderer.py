import numpy as np

from .geometry import build_tubular_mesh
from .textures import (
    build_vascular_texture,
    compute_planar_uv,
    create_pyvista_texture,
)

try:
    from lighting.shading import configure_shading
    from visibility.backface_culling import configure_backface_culling
    from visibility.painter import sort_polydata_by_depth
    from visibility.z_buffer import configure_z_buffer
except ImportError:
    from ..lighting.shading import configure_shading
    from ..visibility.backface_culling import configure_backface_culling
    from ..visibility.painter import sort_polydata_by_depth
    from ..visibility.z_buffer import configure_z_buffer


COLOR_MAPS = {
    "viridis": "viridis",
    "hsv": "hsv",
    "rgb": ["blue", "green", "red"],
}

_SHADING_MODELS = ("flat", "gouraud", "phong")
_WIDTHS = np.linspace(2.0, 7.0, 8)


def set_anti_aliasing(plotter, enabled):
    if enabled:
        plotter.enable_anti_aliasing("fxaa")
    else:
        plotter.disable_anti_aliasing()


def _compute_clim(values):
    minimum = float(values.min())
    maximum = float(values.max())
    if minimum == maximum:
        padding = max(abs(minimum) * 1e-6, 1e-12)
        return (minimum - padding, maximum + padding)
    return (minimum, maximum)


def _add_tubular_arterial_mesh(
    plotter,
    model,
    color_map,
    show_scalar_bar,
    thickness_scale,
    shading,
    lighting,
    radius_scale,
    backface_culling=False,
    z_buffer_enabled=True,
    painters_enabled=False,
    camera_position=None,
    camera_direction=None,
    opacity=1.0,
    ambient=0.15,
    diffuse=0.75,
    specular=0.55,
    specular_power=32.0,
    texture_on_vessels=False,
    bilinear_filtering=True,
    prebuilt_mesh=None,
    mesh_sink=None,
):
    if prebuilt_mesh is not None:
        base_mesh = prebuilt_mesh
    else:
        base_mesh = build_tubular_mesh(
            model,
            radius_scale=radius_scale,
            thickness_scale=thickness_scale,
        )
    if isinstance(mesh_sink, dict):
        mesh_sink["base_mesh"] = base_mesh

    mesh = base_mesh
    if camera_position is not None and (
        painters_enabled or not z_buffer_enabled or opacity < 1.0
    ):
        mesh = sort_polydata_by_depth(
            base_mesh,
            camera_position=camera_position,
            camera_direction=camera_direction,
            reverse=not painters_enabled,
        )
    if isinstance(mesh_sink, dict):
        mesh_sink["mesh"] = mesh

    if texture_on_vessels:
        mesh.active_texture_coordinates = compute_planar_uv(mesh.points)
        vessel_texture = create_pyvista_texture(
            build_vascular_texture(),
            bilinear=bilinear_filtering,
        )
        actor = plotter.add_mesh(
            mesh,
            texture=vessel_texture,
            show_scalar_bar=False,
            lighting=bool(lighting),
        )
    else:
        clim = _compute_clim(np.asarray(mesh.cell_data["raio"], dtype=float))
        actor = plotter.add_mesh(
            mesh,
            scalars="raio",
            cmap=COLOR_MAPS[color_map],
            clim=clim,
            show_scalar_bar=show_scalar_bar,
            lighting=bool(lighting),
        )
    configure_shading(
        actor,
        model=shading,
        ambient=ambient,
        diffuse=diffuse,
        specular=specular,
        specular_power=specular_power,
    )
    configure_backface_culling(actor, enabled=backface_culling)
    configure_z_buffer(
        plotter,
        enabled=z_buffer_enabled,
        actors=[actor],
        base_opacity=opacity,
    )
    return [actor]


def _add_line_arterial_mesh(
    plotter,
    model,
    radii,
    valid,
    color_map,
    show_scalar_bar,
    thickness_scale,
):
    finite_radii = radii[valid]
    minimum = float(finite_radii.min())
    maximum = float(finite_radii.max())
    spread = maximum - minimum

    normalized = np.full(radii.shape, 0.5)
    if spread > 0:
        normalized[valid] = (finite_radii - minimum) / spread

    bins = np.minimum(
        (normalized * len(_WIDTHS)).astype(int),
        len(_WIDTHS) - 1,
    )
    color_limits = _compute_clim(finite_radii)

    uniform_widths = np.full(len(_WIDTHS), 3.0)
    full_widths = np.linspace(1.0, 12.0, len(_WIDTHS))
    active_widths = (
        uniform_widths * max(0.0, 2.0 - thickness_scale)
        + full_widths * thickness_scale
    )
    active_widths = np.maximum(0.5, active_widths)

    actors = []
    for bin_index, line_width in enumerate(active_widths):
        selected = valid & (bins == bin_index)
        if not selected.any():
            continue
        segments = model.extract_cells(selected)
        actor = plotter.add_mesh(
            segments,
            scalars="raio",
            cmap=COLOR_MAPS[color_map],
            clim=color_limits,
            line_width=float(line_width),
            show_scalar_bar=False,
        )
        actors.append(actor)

    if show_scalar_bar and actors:
        mapper = getattr(actors[0], "mapper", None)
        if mapper is not None and hasattr(plotter, "add_scalar_bar"):
            plotter.add_scalar_bar(
                title="Raio dos vasos",
                mapper=mapper,
                interactive=False,
            )

    if not valid.all():
        actors.append(
            plotter.add_mesh(
                model.extract_cells(~valid),
                color="#1769aa",
                line_width=3,
            )
        )

    return actors


def add_arterial_mesh(
    plotter,
    model,
    color_map="viridis",
    show_scalar_bar=True,
    thickness_scale=1.0,
    use_tubes=False,
    shading="phong",
    lighting=True,
    radius_scale=0.0025,
    backface_culling=False,
    z_buffer_enabled=True,
    painters_enabled=False,
    camera_position=None,
    camera_direction=None,
    opacity=1.0,
    ambient=0.15,
    diffuse=0.75,
    specular=0.55,
    specular_power=32.0,
    texture_on_vessels=False,
    bilinear_filtering=True,
    prebuilt_mesh=None,
    mesh_sink=None,
):
    if color_map not in COLOR_MAPS:
        raise ValueError(f"Mapa de cores não suportado: {color_map}")

    if shading not in _SHADING_MODELS:
        raise ValueError(f"Modelo de sombreamento não suportado: {shading}")

    if "raio" not in model.cell_data:
        return [plotter.add_mesh(model, color="#1769aa", line_width=3)]

    radii = np.asarray(model.cell_data["raio"], dtype=float)
    if radii.size != model.n_cells:
        raise ValueError(
            "O atributo 'raio' deve conter um valor para cada segmento."
        )

    valid = np.isfinite(radii)
    if not valid.any():
        return [plotter.add_mesh(model, color="#1769aa", line_width=3)]

    if use_tubes:
        return _add_tubular_arterial_mesh(
            plotter,
            model,
            color_map,
            show_scalar_bar,
            thickness_scale,
            shading,
            lighting,
            radius_scale,
            backface_culling=backface_culling,
            z_buffer_enabled=z_buffer_enabled,
            painters_enabled=painters_enabled,
            camera_position=camera_position,
            camera_direction=camera_direction,
            opacity=opacity,
            ambient=ambient,
            diffuse=diffuse,
            specular=specular,
            specular_power=specular_power,
            texture_on_vessels=texture_on_vessels,
            bilinear_filtering=bilinear_filtering,
            prebuilt_mesh=prebuilt_mesh,
            mesh_sink=mesh_sink,
        )

    return _add_line_arterial_mesh(
        plotter,
        model,
        radii,
        valid,
        color_map,
        show_scalar_bar,
        thickness_scale,
    )
