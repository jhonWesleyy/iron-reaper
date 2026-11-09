"""Testes da navegação em grade (world.navigation)."""

from __future__ import annotations

from itertools import pairwise

from iron_reaper.types import Vector2
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import LEVEL_1, LEVEL_1_ENEMY_SPAWNS, LEVEL_1_PLAYER_START
from iron_reaper.world.navigation import Tile, find_path, tile_center, tile_of

# Sala 7x5 com uma parede vertical na coluna 3 aberta só embaixo (linha 3):
# a linha reta de (1,1) a (5,1) está bloqueada e o caminho precisa descer.
_WALL_WITH_GAP: list[list[int]] = [
    [1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 1, 0, 0, 1],
    [1, 0, 0, 1, 0, 0, 1],
    [1, 0, 0, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1],
]

# O tile (5,2) é livre, mas cercado de paredes por todos os lados.
_ISOLATED_TILE: list[list[int]] = [
    [1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1, 1, 1],
    [1, 0, 0, 0, 1, 0, 1],
    [1, 0, 0, 0, 1, 1, 1],
    [1, 1, 1, 1, 1, 1, 1],
]


def _is_orthogonal_walk(path: list[Tile]) -> bool:
    return all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in pairwise(path))


def test_path_goes_around_wall() -> None:
    level = Level(_WALL_WITH_GAP)
    path = find_path(level, (1, 1), (5, 1))

    assert path is not None
    assert path[0] == (1, 1)
    assert path[-1] == (5, 1)
    assert all(level.tile_at(*tile) == 0 for tile in path)
    assert (3, 3) in path  # passa pela única abertura
    assert _is_orthogonal_walk(path)
    # Caminho mais curto: 4 para a direita + 2 para baixo + 2 para cima = 8 passos.
    assert len(path) == 9


def test_no_path_to_isolated_tile() -> None:
    level = Level(_ISOLATED_TILE)
    assert level.tile_at(5, 2) == 0
    assert find_path(level, (1, 1), (5, 2)) is None


def test_no_path_when_goal_or_start_is_wall() -> None:
    level = Level(_WALL_WITH_GAP)
    assert find_path(level, (1, 1), (3, 1)) is None
    assert find_path(level, (3, 1), (1, 1)) is None


def test_path_to_same_tile_is_just_that_tile() -> None:
    level = Level(_WALL_WITH_GAP)
    assert find_path(level, (2, 2), (2, 2)) == [(2, 2)]


def test_every_level_1_spawn_has_path_to_player_start() -> None:
    level = Level(LEVEL_1)
    start = tile_of(Vector2(*LEVEL_1_PLAYER_START))
    for spawn in LEVEL_1_ENEMY_SPAWNS:
        path = find_path(level, tile_of(Vector2(*spawn)), start)
        assert path is not None, spawn
        assert _is_orthogonal_walk(path)


def test_tile_helpers_round_trip() -> None:
    assert tile_of(Vector2(3.9, 7.1)) == (3, 7)
    center = tile_center((3, 7))
    assert (center.x, center.y) == (3.5, 7.5)
