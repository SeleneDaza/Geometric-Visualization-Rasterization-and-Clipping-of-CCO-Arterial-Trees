import numpy as np
import pyvista as pv


def _validate_tubular_inputs(model, sides, radius_scale, thickness_scale):
    """Validate inputs for tubular mesh generation and return cell radii."""
    if not isinstance(model, pv.PolyData):
        raise TypeError("O modelo deve ser um objeto pv.PolyData.")

    if model.n_lines == 0 or model.n_cells != model.n_lines:
        raise ValueError("O modelo deve conter somente segmentos de linha.")

    if "raio" not in model.cell_data:
        raise ValueError("O modelo não possui o atributo celular 'raio'.")

    if not isinstance(sides, int) or isinstance(sides, bool) or sides < 3:
        raise ValueError("O número de lados deve ser um inteiro >= 3.")

    if not np.isfinite(radius_scale) or radius_scale <= 0:
        raise ValueError("O fator de escala deve ser positivo.")

    if not np.isfinite(thickness_scale) or thickness_scale < 0:
        raise ValueError("A escala de espessura não pode ser negativa.")

    radii = np.asarray(model.cell_data["raio"], dtype=float)
    if len(radii) != model.n_lines:
        raise ValueError("A quantidade de raios não corresponde às linhas.")

    if not np.all(np.isfinite(radii)) or np.any(radii <= 0):
        raise ValueError("Todos os raios devem ser positivos.")

    return radii


def _effective_tube_radii(radii, radius_scale, thickness_scale):
    """Compute positive tube radii scaled around the mean vessel radius."""
    mean_radius = float(np.mean(radii))
    return (
        mean_radius
        * np.power(radii / mean_radius, float(thickness_scale))
        * float(radius_scale)
    )


def _build_segment_tube(model, cell_index, tube_radius, original_radius, sides):
    """Build a capped tubular PolyData for a single line segment."""
    point_ids = model.get_cell(cell_index).point_ids
    if len(point_ids) != 2:
        raise ValueError(f"O segmento {cell_index} não possui exatamente dois pontos.")

    start = model.points[point_ids[0]]
    end = model.points[point_ids[1]]
    if np.linalg.norm(end - start) == 0:
        return None

    tube = pv.Line(start, end).tube(
        radius=float(tube_radius),
        n_sides=sides,
        capping=True,
    )
    tube.cell_data["raio"] = np.full(tube.n_cells, original_radius)
    return tube


def build_tubular_mesh(
    model,
    sides=12,
    radius_scale=0.0025,
    thickness_scale=1.0,
):
    """Generate a triangulated tubular surface mesh with consistent normals."""
    radii = _validate_tubular_inputs(
        model,
        sides,
        radius_scale,
        thickness_scale,
    )
    effective_radii = _effective_tube_radii(radii, radius_scale, thickness_scale)

    tubes = [
        tube
        for i in range(model.n_lines)
        if (
            tube := _build_segment_tube(
                model,
                i,
                effective_radii[i],
                radii[i],
                sides,
            )
        )
        is not None
    ]

    if not tubes:
        raise ValueError("Não foi possível gerar nenhum tubo.")

    mesh = pv.MultiBlock(tubes).combine(merge_points=False).triangulate()
    surface = mesh.extract_surface(algorithm="geometry")

    if "TubeNormals" in surface.point_data:
        surface.point_data.remove("TubeNormals")

    return surface.compute_normals(
        cell_normals=True,
        point_normals=True,
        consistent_normals=True,
        auto_orient_normals=False,
    )
