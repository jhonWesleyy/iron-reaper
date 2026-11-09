"""Constrói a geometria 3D do nível a partir do mesmo grid 2D usado no motor
de raycasting original (`world.level.Level` / `world.map_data`).

Reaproveitar o grid existente significa que qualquer mapa desenhado para o
motor 2.5D funciona automaticamente no motor 3D, e que a lógica de colisão
(`Level.can_move_to`) é compartilhada entre os dois motores sem duplicação.

Sistema de coordenadas 3D adotado:
    - O eixo X do mundo 3D corresponde à coluna (x) do grid 2D.
    - O eixo Z do mundo 3D corresponde à linha (y) do grid 2D.
    - O eixo Y do mundo 3D é a altura (vertical), inexistente no grid 2D:
      o piso de toda célula livre fica em y=0 e o teto em y=WALL_HEIGHT.

Apenas as faces de parede que fazem fronteira com uma célula livre (ou com
o exterior do mapa) são geradas — faces entre duas células sólidas nunca
seriam visíveis, então gerá-las desperdiçaria triângulos.
"""

from __future__ import annotations

import numpy as np

from iron_reaper.config3d import WALL_HEIGHT
from iron_reaper.engine3d.primitives import ceiling_quad, floor_quad, wall_quad_x, wall_quad_z
from iron_reaper.world.level import Level

# Deslocamentos dos 4 vizinhos cardeais e a direção/orientação da face de
# parede correspondente, usados para decidir quais faces emitir.
_NEIGHBOR_OFFSETS: list[tuple[int, int]] = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def build_level_geometry(level: Level) -> dict[int | str, np.ndarray]:
    """Gera a geometria do nível, agrupada por "material".

    Returns:
        Um dicionário cujas chaves são o `tile_value` (para grupos de
        parede) ou as strings `"floor"` / `"ceiling"`, e cujos valores são
        arrays de vértices no formato texturizado (posição, normal, uv),
        prontos para serem enviados a um `Mesh`.
    """
    wall_groups: dict[int, list[np.ndarray]] = {}
    floor_parts: list[np.ndarray] = []
    ceiling_parts: list[np.ndarray] = []

    for row in range(level.height):
        for col in range(level.width):
            tile_value = level.tile_at(col, row)

            if tile_value == 0:
                floor_parts.append(floor_quad(col, row, col + 1, row + 1, y=0.0))
                ceiling_parts.append(ceiling_quad(col, row, col + 1, row + 1, y=WALL_HEIGHT))
                continue

            # É uma célula sólida: emite uma face para cada lado que faça
            # fronteira com uma célula livre (incluindo "fora do mapa").
            for dx, dy in _NEIGHBOR_OFFSETS:
                neighbor_col, neighbor_row = col + dx, row + dy
                if level.tile_at(neighbor_col, neighbor_row) != 0:
                    continue  # vizinho também é parede: face interna, não desenha

                face = _wall_face_for_direction(col, row, dx, dy)
                wall_groups.setdefault(tile_value, []).append(face)

    result: dict[int | str, np.ndarray] = {}
    for tile_value, parts in wall_groups.items():
        result[tile_value] = np.vstack(parts)
    if floor_parts:
        result["floor"] = np.vstack(floor_parts)
    if ceiling_parts:
        result["ceiling"] = np.vstack(ceiling_parts)
    return result


def _wall_face_for_direction(col: int, row: int, dx: int, dy: int) -> np.ndarray:
    """Gera o quad de parede no lado (dx, dy) da célula (col, row)."""
    if dx == 1:  # vizinho a leste (x crescente) é livre → face leste
        return wall_quad_x(col + 1, row, row + 1, 0.0, WALL_HEIGHT, facing_positive_x=True)
    if dx == -1:  # vizinho a oeste é livre → face oeste
        return wall_quad_x(col, row, row + 1, 0.0, WALL_HEIGHT, facing_positive_x=False)
    if dy == 1:  # vizinho ao sul (z crescente) é livre → face sul
        return wall_quad_z(row + 1, col, col + 1, 0.0, WALL_HEIGHT, facing_positive_z=True)
    # dy == -1: vizinho ao norte é livre → face norte
    return wall_quad_z(row, col, col + 1, 0.0, WALL_HEIGHT, facing_positive_z=False)
