"""Testes de integridade dos dados do Nível 1 (mapa, início do jogador e spawns)."""

from __future__ import annotations

import math
from collections import deque

from iron_reaper.entities3d.camera import Camera
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import (
    LEVEL_1,
    LEVEL_1_ENEMY_SPAWNS,
    LEVEL_1_PLAYER_START,
    LEVEL_1_PLAYER_START_ANGLE,
)


def _reachable_tiles(level: Level, start: tuple[float, float]) -> set[tuple[int, int]]:
    origin = (int(start[0]), int(start[1]))
    seen = {origin}
    queue = deque([origin])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (x + dx, y + dy)
            if neighbor not in seen and not level.is_wall(*neighbor):
                seen.add(neighbor)
                queue.append(neighbor)
    return seen


def test_player_start_is_in_open_space() -> None:
    level = Level(LEVEL_1)
    assert not level.is_wall(*LEVEL_1_PLAYER_START)


def test_every_enemy_spawns_in_open_space() -> None:
    level = Level(LEVEL_1)
    for spawn in LEVEL_1_ENEMY_SPAWNS:
        assert not level.is_wall(*spawn), f"spawn {spawn} está dentro de uma parede"


def test_every_enemy_is_reachable_from_player_start() -> None:
    """Se um inimigo estiver isolado, a vitória (matar todos) seria impossível."""
    level = Level(LEVEL_1)
    reachable = _reachable_tiles(level, LEVEL_1_PLAYER_START)
    for spawn in LEVEL_1_ENEMY_SPAWNS:
        assert (int(spawn[0]), int(spawn[1])) in reachable, f"spawn {spawn} inalcançável"


def test_3d_start_yaw_matches_2d_start_angle() -> None:
    """A conversão 2D -> 3D deve olhar na mesma direção (0 = leste = +x)."""
    from iron_reaper.game3d import _PLAYER_START_YAW

    camera = Camera(Vector2(*LEVEL_1_PLAYER_START), eye_height=1.7, yaw=_PLAYER_START_YAW)
    flat = camera.forward_flat
    assert math.isclose(flat.x, math.cos(LEVEL_1_PLAYER_START_ANGLE), abs_tol=1e-9)
    assert math.isclose(flat.y, math.sin(LEVEL_1_PLAYER_START_ANGLE), abs_tol=1e-9)
