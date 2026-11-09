"""Testes do jogador do motor 3D (entities3d.player3d)."""

from __future__ import annotations

import math

from iron_reaper.config3d import PLAYER_MAX_HEALTH
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.world.level import Level

_SIMPLE_ROOM: list[list[int]] = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1],
]


def test_player_starts_with_full_health() -> None:
    player = Player3D(start_position=(2.5, 2.5))
    assert player.health == PLAYER_MAX_HEALTH
    assert player.is_alive is True


def test_take_damage_and_heal_clamp_correctly() -> None:
    player = Player3D(start_position=(2.5, 2.5))
    player.take_damage(1000)
    assert player.health == 0
    assert player.is_alive is False

    player.heal(1000)
    assert player.health == PLAYER_MAX_HEALTH


def test_move_forward_advances_in_open_space() -> None:
    level = Level(_SIMPLE_ROOM)
    player = Player3D(start_position=(2.5, 2.5), start_yaw=0.0)

    player.move(forward=1.0, strafe=0.0, delta_time=0.1, level=level)

    # yaw=0 -> forward_flat = (sin(0), -cos(0)) = (0, -1): avança em -Z (y do mapa).
    assert player.position.y < 2.5
    assert math.isclose(player.position.x, 2.5, abs_tol=1e-6)


def test_move_is_blocked_by_wall() -> None:
    level = Level(_SIMPLE_ROOM)
    player = Player3D(start_position=(2.5, 1.3), start_yaw=0.0)  # encarando -Z (norte)

    for _ in range(50):
        player.move(forward=1.0, strafe=0.0, delta_time=0.1, level=level)

    assert level.tile_at(int(player.position.x), int(player.position.y)) == 0
    assert player.position.y >= 1.0


def test_look_rotates_camera() -> None:
    player = Player3D(start_position=(2.5, 2.5))
    player.look(delta_yaw=0.3, delta_pitch=0.1)
    assert math.isclose(player.camera.yaw, 0.3, abs_tol=1e-6)
    assert math.isclose(player.camera.pitch, 0.1, abs_tol=1e-6)
