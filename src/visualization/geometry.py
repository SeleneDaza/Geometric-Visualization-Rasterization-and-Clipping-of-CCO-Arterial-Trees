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


def _extract_segment_endpoints(model, effective_radii, original_radii):
    """Extract (p0, p1, eff_r, orig_r) arrays for all line segments."""
    connectivity = np.asarray(model.lines, dtype=np.int64)
    points = np.asarray(model.points, dtype=float)

    if connectivity.size == model.n_lines * 3 and np.all(connectivity[::3] == 2):
        pairs = connectivity.reshape(-1, 3)[:, 1:]
        return (
            points[pairs[:, 0]],
            points[pairs[:, 1]],
            effective_radii,
            original_radii,
        )

    starts = []
    ends = []
    eff_list = []
    orig_list = []
    offset = 0
    cell_index = 0
    while offset < connectivity.size:
        count = int(connectivity[offset])
        if count < 2:
            raise ValueError(
                f"O segmento {cell_index} não possui ao menos dois pontos."
            )
        ids = connectivity[offset + 1 : offset + 1 + count]
        for a, b in zip(ids[:-1], ids[1:]):
            starts.append(points[a])
            ends.append(points[b])
            eff_list.append(effective_radii[cell_index])
            orig_list.append(original_radii[cell_index])
        offset += count + 1
        cell_index += 1

    return (
        np.asarray(starts, dtype=float),
        np.asarray(ends, dtype=float),
        np.asarray(eff_list, dtype=float),
        np.asarray(orig_list, dtype=float),
    )


def build_tubular_mesh(
    model,
    sides=12,
    radius_scale=0.0025,
    thickness_scale=1.0,
):
    """Generate a vectorized triangulated tubular surface mesh with consistent normals."""
    radii = _validate_tubular_inputs(
        model,
        sides,
        radius_scale,
        thickness_scale,
    )
    effective_radii = _effective_tube_radii(radii, radius_scale, thickness_scale)
    p0, p1, eff_r, orig_r = _extract_segment_endpoints(
        model, effective_radii, radii
    )

    axis = p1 - p0
    lengths = np.linalg.norm(axis, axis=1)
    valid = lengths > 0.0
    if not np.any(valid):
        raise ValueError("Não foi possível gerar nenhum tubo.")

    p0 = p0[valid]
    p1 = p1[valid]
    axis = axis[valid]
    lengths = lengths[valid]
    eff_r = eff_r[valid]
    orig_r = orig_r[valid]

    u = axis / lengths[:, None]
    ref = np.where(
        (np.abs(u[:, 0]) < 0.9)[:, None],
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 1.0, 0.0]),
    )
    b1 = np.cross(u, ref)
    b1 /= np.linalg.norm(b1, axis=1, keepdims=True)
    b2 = np.cross(u, b1)

    angles = np.linspace(0.0, 2.0 * np.pi, sides, endpoint=False)
    cos_a = np.cos(angles)[None, :, None]
    sin_a = np.sin(angles)[None, :, None]

    offsets = eff_r[:, None, None] * (
        cos_a * b1[:, None, :] + sin_a * b2[:, None, :]
    )
    ring0 = p0[:, None, :] + offsets
    ring1 = p1[:, None, :] + offsets
    verts = np.concatenate(
        [ring0, ring1, p0[:, None, :], p1[:, None, :]],
        axis=1,
    ).reshape(-1, 3)

    seg_count = len(p0)
    stride = 2 * sides + 2
    base = (np.arange(seg_count, dtype=np.int64) * stride)[:, None]
    j = np.arange(sides, dtype=np.int64)[None, :]
    jn = (j + 1) % sides
    c0 = np.broadcast_to(base + 2 * sides, (seg_count, sides))
    c1 = np.broadcast_to(base + 2 * sides + 1, (seg_count, sides))

    t_side1 = np.stack([base + j, base + jn, base + sides + j], axis=-1)
    t_side2 = np.stack(
        [base + jn, base + sides + jn, base + sides + j], axis=-1
    )
    t_cap0 = np.stack([c0, base + jn, base + j], axis=-1)
    t_cap1 = np.stack([c1, base + sides + j, base + sides + jn], axis=-1)

    tris = np.concatenate(
        [t_side1, t_side2, t_cap0, t_cap1], axis=1
    ).reshape(-1, 3)
    faces = np.column_stack(
        [np.full(len(tris), 3, dtype=np.int64), tris]
    ).ravel()

    surface = pv.PolyData(verts, faces)
    surface.cell_data["raio"] = np.repeat(orig_r, 4 * sides)
    return surface.compute_normals(
        cell_normals=True,
        point_normals=True,
        consistent_normals=True,
        auto_orient_normals=False,
    )
