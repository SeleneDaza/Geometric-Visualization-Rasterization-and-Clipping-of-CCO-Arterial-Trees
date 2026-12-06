import numpy as np
import pyvista as pv


def build_tubular_mesh(model, sides=12, radius_scale=0.0025):
    if not isinstance(model, pv.PolyData):
        raise TypeError("O modelo deve ser um objeto pv.PolyData.")

    if model.n_lines == 0 or model.n_cells != model.n_lines:
        raise ValueError("O modelo deve conter somente segmentos de linha.")

    if "raio" not in model.cell_data:
        raise ValueError("O modelo não possui o atributo celular 'raio'.")

    if not isinstance(sides, int) or sides < 3:
        raise ValueError("O número de lados deve ser um inteiro >= 3.")

    if not np.isfinite(radius_scale) or radius_scale <= 0:
        raise ValueError("O fator de escala deve ser positivo.")

    radii = np.asarray(model.cell_data["raio"], dtype=float)

    if len(radii) != model.n_lines:
        raise ValueError("A quantidade de raios não corresponde às linhas.")

    if not np.all(np.isfinite(radii)) or np.any(radii <= 0):
        raise ValueError("Todos os raios devem ser positivos.")

    tubes = []

    for i in range(model.n_lines):
        cell = model.get_cell(i)
        point_ids = cell.point_ids

        if len(point_ids) != 2:
            raise ValueError(f"O segmento {i} não possui exatamente dois pontos.")

        start = model.points[point_ids[0]]
        end = model.points[point_ids[1]]

        if np.linalg.norm(end - start) == 0:
            continue

        segment = pv.Line(start, end)

        tube = segment.tube(
            radius=float(radii[i]) * radius_scale,
            n_sides=sides,
            capping=True,
        )

        tube.cell_data["raio"] = np.full(tube.n_cells, radii[i])
        tubes.append(tube)

    if not tubes:
        raise ValueError("Não foi possível gerar nenhum tubo.")

    mesh = pv.MultiBlock(tubes).combine(merge_points=False).triangulate()
    surface = mesh.extract_surface(algorithm="geometry")

    surface.point_data.remove("TubeNormals")

    return surface.compute_normals(
        cell_normals=True,
        point_normals=True,
        consistent_normals=True,
        auto_orient_normals=False,
    )