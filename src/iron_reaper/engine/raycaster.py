"""Motor de raycasting (DDA — Digital Differential Analysis).

Esta é a técnica clássica usada por Wolfenstein 3D para simular um mundo 3D
a partir de um mapa 2D: para cada coluna da tela, lançamos um raio a partir
do jogador e avançamos célula por célula até encontrar uma parede. A
distância encontrada é então usada para desenhar uma faixa vertical cuja
altura é inversamente proporcional à distância (perspectiva).
"""

from __future__ import annotations

import math
from collections.abc import Iterator

from iron_reaper.config import FOV, HALF_RENDER_COLUMNS, MAX_RENDER_DISTANCE, RENDER_COLUMNS
from iron_reaper.types import RayHit, Vector2
from iron_reaper.world.level import Level


def cast_single_ray(level: Level, origin: Vector2, angle: float) -> RayHit:
    """Lança um único raio a partir de `origin` na direção `angle`.

    Usa o algoritmo DDA: avança o raio sempre para o próximo limite de
    célula (horizontal ou vertical), o que é mais rápido e preciso do que
    avançar em pequenos passos fixos.

    Args:
        level: Nível atual, usado para consultar quais células são paredes.
        origin: Posição do observador (jogador) em coordenadas de mapa.
        angle: Direção do raio em radianos.

    Returns:
        Um RayHit com a distância até a parede atingida e metadados dela.
    """
    ray_dir = Vector2(math.cos(angle), math.sin(angle))

    map_x, map_y = int(origin.x), int(origin.y)

    # Evita divisão por zero quando o raio é perfeitamente horizontal/vertical.
    delta_dist_x = abs(1.0 / ray_dir.x) if ray_dir.x != 0 else float("inf")
    delta_dist_y = abs(1.0 / ray_dir.y) if ray_dir.y != 0 else float("inf")

    if ray_dir.x < 0:
        step_x = -1
        side_dist_x = (origin.x - map_x) * delta_dist_x
    else:
        step_x = 1
        side_dist_x = (map_x + 1.0 - origin.x) * delta_dist_x

    if ray_dir.y < 0:
        step_y = -1
        side_dist_y = (origin.y - map_y) * delta_dist_y
    else:
        step_y = 1
        side_dist_y = (map_y + 1.0 - origin.y) * delta_dist_y

    side = 0  # 0 = colidiu com parede vertical, 1 = colidiu com parede horizontal
    tile_value = 1
    max_steps = int(MAX_RENDER_DISTANCE * 2) + level.width + level.height

    for _ in range(max_steps):
        if side_dist_x < side_dist_y:
            side_dist_x += delta_dist_x
            map_x += step_x
            side = 0
        else:
            side_dist_y += delta_dist_y
            map_y += step_y
            side = 1

        tile_value = level.tile_at(map_x, map_y)
        if tile_value != 0:
            break

    # Distância perpendicular (sem o efeito "olho de peixe" que apareceria
    # se usássemos a distância euclidiana direta).
    if side == 0:
        perp_distance = (map_x - origin.x + (1 - step_x) / 2) / ray_dir.x
        wall_x = origin.y + perp_distance * ray_dir.y
    else:
        perp_distance = (map_y - origin.y + (1 - step_y) / 2) / ray_dir.y
        wall_x = origin.x + perp_distance * ray_dir.x

    wall_x -= math.floor(wall_x)
    perp_distance = max(perp_distance, 1e-6)

    return RayHit(distance=perp_distance, tile_value=tile_value, side=side, wall_x=wall_x)


def cast_rays_for_frame(
    level: Level, origin: Vector2, facing_angle: float
) -> Iterator[tuple[int, RayHit]]:
    """Gera, para cada coluna da tela, o RayHit correspondente.

    Itera de `-RENDER_COLUMNS/2` até `+RENDER_COLUMNS/2` para distribuir os
    raios uniformemente dentro do campo de visão (FOV) configurado.

    Yields:
        Tuplas (índice_da_coluna, RayHit) na ordem da esquerda para a direita.
    """
    for column in range(RENDER_COLUMNS):
        # Mapeia a coluna [0, RENDER_COLUMNS) para um deslocamento angular
        # dentro do campo de visão, centrado na direção que o jogador encara.
        camera_offset = (column - HALF_RENDER_COLUMNS) / RENDER_COLUMNS
        ray_angle = facing_angle + camera_offset * FOV
        yield column, cast_single_ray(level, origin, ray_angle)
