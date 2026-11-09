"""Navegação em grade: caminho mais curto entre tiles livres (BFS).

Usada pela IA para ir até a última posição em que viu o jogador contornando
paredes, em vez de andar em linha reta e "grudar" nelas. Fica em `world/`
porque só depende da grade do `Level`; não conhece inimigos nem o jogador.

Por que BFS e não A*: com movimento em 4 direções e custo 1 por tile, a BFS
já devolve o caminho mais curto, sem heurística para manter. Os mapas atuais
têm 16x16 tiles (no máximo 256 nós), então o custo é desprezível. Se surgirem
mapas muito maiores ou custos por tile (lama, portas), trocar por A*.
"""

from __future__ import annotations

from collections import deque

from iron_reaper.types import Vector2
from iron_reaper.world.level import Level

Tile = tuple[int, int]

# Somente vizinhos ortogonais: andar na diagonal cortaria a quina de paredes,
# onde a colisão circular do inimigo travaria.
_NEIGHBOR_OFFSETS: tuple[Tile, ...] = ((1, 0), (-1, 0), (0, 1), (0, -1))


def tile_of(position: Vector2) -> Tile:
    """Tile (coluna, linha) que contém a posição contínua `position`."""
    return int(position.x), int(position.y)


def tile_center(tile: Tile) -> Vector2:
    """Centro do tile em coordenadas de mapa: o ponto mais seguro para passar."""
    return Vector2(tile[0] + 0.5, tile[1] + 0.5)


def find_path(level: Level, start: Tile, goal: Tile) -> list[Tile] | None:
    """Caminho mais curto de `start` até `goal`, andando só por tiles livres.

    Returns:
        A lista de tiles do caminho, incluindo `start` e `goal` (`[start]` se
        forem o mesmo tile), ou `None` se `start`/`goal` forem parede ou se
        não houver caminho (ex.: tile isolado por paredes).
    """
    if level.tile_at(*start) != 0 or level.tile_at(*goal) != 0:
        return None

    came_from: dict[Tile, Tile | None] = {start: None}
    frontier: deque[Tile] = deque([start])
    while frontier:
        current = frontier.popleft()
        if current == goal:
            return _rebuild_path(came_from, goal)
        for dx, dy in _NEIGHBOR_OFFSETS:
            neighbor = (current[0] + dx, current[1] + dy)
            if neighbor not in came_from and level.tile_at(*neighbor) == 0:
                came_from[neighbor] = current
                frontier.append(neighbor)
    return None


def _rebuild_path(came_from: dict[Tile, Tile | None], goal: Tile) -> list[Tile]:
    path: list[Tile] = []
    node: Tile | None = goal
    while node is not None:
        path.append(node)
        node = came_from[node]
    path.reverse()
    return path
