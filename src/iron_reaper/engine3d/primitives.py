"""Geradores procedurais de geometria simples (sem malhas externas/arquivos).

Como o projeto evita usar assets de terceiros (para não ter qualquer
problema de direitos de imagem/IP), toda a geometria 3D — paredes, piso,
teto, inimigos e a arma — é construída a partir de primitivas geométricas
básicas (quads, caixas, cilindros), texturizadas ou coloridas por vértice.

Convenções:
    - Vértices "texturizados" têm o formato (posição[3], normal[3], uv[2]),
      total 8 floats por vértice — usados com o shader `LIT_TEXTURED`.
    - Vértices "coloridos" têm o formato (posição[3], normal[3], cor[3]),
      total 9 floats por vértice — usados com o shader `LIT_VERTEX_COLOR`.
    - Todas as funções retornam um `np.ndarray` de shape (N, componentes),
      pronto para ser concatenado (`np.vstack`) com outras primitivas antes
      de subir para a GPU em um único `Mesh`.
"""

from __future__ import annotations

import numpy as np

Vec3 = tuple[float, float, float]

# --- Primitivas texturizadas (posição, normal, uv) --------------------------


def quad_textured(
    corners: tuple[Vec3, Vec3, Vec3, Vec3],
    normal: Vec3,
    uv_size: tuple[float, float] = (1.0, 1.0),
) -> np.ndarray:
    """Cria um quad texturizado a partir de 4 cantos (ordem anti-horária).

    Args:
        corners: Quatro vértices (p0, p1, p2, p3) formando o quad, na ordem
            em que p0->p1->p2->p3->p0 percorre o contorno.
        normal: Vetor normal (mesmo para os 4 vértices — superfície plana).
        uv_size: Quantas vezes a textura deve repetir ao longo de (u, v),
            permitindo que texturas pequenas "azulejem" sobre superfícies
            grandes (ex.: uma parede de 4 unidades de largura usa uv_size
            (4.0, 1.0) para repetir a textura 4 vezes).
    """
    p0, p1, p2, p3 = corners
    su, sv = uv_size
    uvs = ((0.0, 0.0), (su, 0.0), (su, sv), (0.0, sv))

    def vertex(position: Vec3, uv: tuple[float, float]) -> list[float]:
        return [*position, *normal, *uv]

    triangle_a = [vertex(p0, uvs[0]), vertex(p1, uvs[1]), vertex(p2, uvs[2])]
    triangle_b = [vertex(p0, uvs[0]), vertex(p2, uvs[2]), vertex(p3, uvs[3])]
    return np.array(triangle_a + triangle_b, dtype="f4")


def floor_quad(x0: float, z0: float, x1: float, z1: float, y: float) -> np.ndarray:
    """Quad horizontal (piso) cobrindo o retângulo [x0,x1] por [z0,z1] em y."""
    corners = ((x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0))
    return quad_textured(corners, normal=(0.0, 1.0, 0.0), uv_size=(z1 - z0, x1 - x0))


def ceiling_quad(x0: float, z0: float, x1: float, z1: float, y: float) -> np.ndarray:
    """Quad horizontal voltado para baixo (teto)."""
    corners = ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))
    return quad_textured(corners, normal=(0.0, -1.0, 0.0), uv_size=(x1 - x0, z1 - z0))


def wall_quad_x(
    x: float, z0: float, z1: float, y0: float, y1: float, facing_positive_x: bool
) -> np.ndarray:
    """Parede vertical perpendicular ao eixo X (normal aponta em ±X)."""
    if facing_positive_x:
        corners = ((x, y0, z0), (x, y1, z0), (x, y1, z1), (x, y0, z1))
        normal: Vec3 = (1.0, 0.0, 0.0)
        uv_size = (y1 - y0, z1 - z0)
    else:
        corners = ((x, y0, z0), (x, y0, z1), (x, y1, z1), (x, y1, z0))
        normal = (-1.0, 0.0, 0.0)
        uv_size = (z1 - z0, y1 - y0)
    return quad_textured(corners, normal=normal, uv_size=uv_size)


def wall_quad_z(
    z: float, x0: float, x1: float, y0: float, y1: float, facing_positive_z: bool
) -> np.ndarray:
    """Parede vertical perpendicular ao eixo Z (normal aponta em ±Z)."""
    if facing_positive_z:
        corners = ((x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z))
        normal: Vec3 = (0.0, 0.0, 1.0)
        uv_size = (x1 - x0, y1 - y0)
    else:
        corners = ((x0, y0, z), (x0, y1, z), (x1, y1, z), (x1, y0, z))
        normal = (0.0, 0.0, -1.0)
        uv_size = (y1 - y0, x1 - x0)
    return quad_textured(corners, normal=normal, uv_size=uv_size)


# --- Primitivas com cor por vértice (posição, normal, cor) ------------------


def box_colored(half_extents: Vec3, color: Vec3, center: Vec3 = (0.0, 0.0, 0.0)) -> np.ndarray:
    """Caixa retangular sólida colorida, centrada em `center`.

    Usada para montar os "modelos" de baixo polígono do inimigo e da arma
    (torso, cabeça, cano da arma etc.) sem precisar de texturas.
    """
    hx, hy, hz = half_extents
    cx, cy, cz = center
    faces: list[tuple[Vec3, Vec3, Vec3, Vec3, Vec3]] = [
        (
            (cx - hx, cy - hy, cz + hz),
            (cx + hx, cy - hy, cz + hz),
            (cx + hx, cy + hy, cz + hz),
            (cx - hx, cy + hy, cz + hz),
            (0, 0, 1),
        ),
        (
            (cx + hx, cy - hy, cz - hz),
            (cx - hx, cy - hy, cz - hz),
            (cx - hx, cy + hy, cz - hz),
            (cx + hx, cy + hy, cz - hz),
            (0, 0, -1),
        ),
        (
            (cx + hx, cy - hy, cz + hz),
            (cx + hx, cy - hy, cz - hz),
            (cx + hx, cy + hy, cz - hz),
            (cx + hx, cy + hy, cz + hz),
            (1, 0, 0),
        ),
        (
            (cx - hx, cy - hy, cz - hz),
            (cx - hx, cy - hy, cz + hz),
            (cx - hx, cy + hy, cz + hz),
            (cx - hx, cy + hy, cz - hz),
            (-1, 0, 0),
        ),
        (
            (cx - hx, cy + hy, cz + hz),
            (cx + hx, cy + hy, cz + hz),
            (cx + hx, cy + hy, cz - hz),
            (cx - hx, cy + hy, cz - hz),
            (0, 1, 0),
        ),
        (
            (cx - hx, cy - hy, cz - hz),
            (cx + hx, cy - hy, cz - hz),
            (cx + hx, cy - hy, cz + hz),
            (cx - hx, cy - hy, cz + hz),
            (0, -1, 0),
        ),
    ]

    rows: list[list[float]] = []
    for p0, p1, p2, p3, normal in faces:
        for p in (p0, p1, p2, p0, p2, p3):
            rows.append([*p, *normal, *color])
    return np.array(rows, dtype="f4")


def cylinder_colored(
    radius: float,
    height: float,
    color: Vec3,
    center: Vec3 = (0.0, 0.0, 0.0),
    segments: int = 10,
    include_caps: bool = True,
) -> np.ndarray:
    """Cilindro colorido (sem textura), usado para membros do inimigo e cano da arma."""
    cx, cy, cz = center
    half_h = height / 2.0
    angles = np.linspace(0.0, 2.0 * np.pi, segments, endpoint=False)

    rows: list[list[float]] = []
    for i in range(segments):
        a0, a1 = angles[i], angles[(i + 1) % segments]
        x0, z0 = radius * np.cos(a0), radius * np.sin(a0)
        x1, z1 = radius * np.cos(a1), radius * np.sin(a1)

        n0 = (float(np.cos(a0)), 0.0, float(np.sin(a0)))
        n1 = (float(np.cos(a1)), 0.0, float(np.sin(a1)))

        top0 = (cx + x0, cy + half_h, cz + z0)
        top1 = (cx + x1, cy + half_h, cz + z1)
        bot0 = (cx + x0, cy - half_h, cz + z0)
        bot1 = (cx + x1, cy - half_h, cz + z1)

        # Face lateral (2 triângulos), com normais suavizadas por vértice.
        for p, n in ((bot0, n0), (bot1, n1), (top1, n1)):
            rows.append([*p, *n, *color])
        for p, n in ((bot0, n0), (top1, n1), (top0, n0)):
            rows.append([*p, *n, *color])

        if include_caps:
            top_center = (cx, cy + half_h, cz)
            bot_center = (cx, cy - half_h, cz)
            rows.append([*top_center, 0.0, 1.0, 0.0, *color])
            rows.append([*top0, 0.0, 1.0, 0.0, *color])
            rows.append([*top1, 0.0, 1.0, 0.0, *color])
            rows.append([*bot_center, 0.0, -1.0, 0.0, *color])
            rows.append([*bot1, 0.0, -1.0, 0.0, *color])
            rows.append([*bot0, 0.0, -1.0, 0.0, *color])

    return np.array(rows, dtype="f4")


def translate(vertices: np.ndarray, offset: Vec3) -> np.ndarray:
    """Translada apenas as colunas de posição (0:3) de um array de vértices.

    Permite montar uma malha composta (ex.: o robô inimigo) gerando cada
    parte na origem e depois posicionando-a no espaço local do objeto,
    sem duplicar a lógica de geração de geometria para cada offset.
    """
    result = vertices.copy()
    result[:, 0:3] += np.array(offset, dtype="f4")
    return result
