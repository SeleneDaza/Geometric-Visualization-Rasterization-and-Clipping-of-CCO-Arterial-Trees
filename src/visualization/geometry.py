import pyvista as pv


def build_tubular_mesh(model, sides=12, radius_scale=1.0):
    """
    Constrói uma malha tubular 3D a partir dos segmentos de vasos.

    Args:
        model: PolyData contendo linhas e o atributo celular 'raio'.
        sides: Número de lados de cada tubo.
        radius_scale: Fator de escala dos raios.

    Returns:
        Uma malha PyVista representando os vasos em 3D.
    """
    raise NotImplementedError("Implementação pendente.")
