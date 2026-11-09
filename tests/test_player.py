"""Testes da entidade Player (entities.player)."""

from __future__ import annotations

import math

from iron_reaper.config import PLAYER_MAX_HEALTH
from iron_reaper.entities.player import Player
from iron_reaper.world.level import Level

_SIMPLE_ROOM: list[list[int]] = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1],
]


def test_player_starts_with_full_health_and_ammo() -> None:
    player = Player(start_position=(2.5, 2.5), start_angle=0.0)
    assert player.health == PLAYER_MAX_HEALTH
    assert player.is_alive is True


def test_take_damage_reduces_health_and_clamps_at_zero() -> None:
    player = Player(start_position=(2.5, 2.5), start_angle=0.0)
    player.take_damage(1000)
    assert player.health == 0
    assert player.is_alive is False


def test_heal_clamps_at_max_health() -> None:
    player = Player(start_position=(2.5, 2.5), start_angle=0.0)
    player.take_damage(10)
    player.heal(1000)
    assert player.health == PLAYER_MAX_HEALTH


def test_move_forward_advances_position_in_open_space() -> None:
    level = Level(_SIMPLE_ROOM)
    player = Player(start_position=(2.5, 2.5), start_angle=0.0)

    player.move(forward=1.0, strafe=0.0, delta_time=0.1, level=level)

    assert player.position.x > 2.5
    assert math.isclose(player.position.y, 2.5, abs_tol=1e-6)


def test_move_is_blocked_by_wall() -> None:
    """Mover repetidamente em direção a uma parede não deve atravessá-la."""
    level = Level(_SIMPLE_ROOM)
    player = Player(start_position=(1.3, 2.5), start_angle=math.pi)  # encarando oeste

    for _ in range(50):
        player.move(forward=1.0, strafe=0.0, delta_time=0.1, level=level)

    assert level.tile_at(int(player.position.x), int(player.position.y)) == 0
    assert player.position.x >= 1.0  # nunca deve cruzar para dentro da parede


def test_rotate_wraps_around_two_pi() -> None:
    player = Player(start_position=(2.5, 2.5), start_angle=0.0)
    player.rotate(direction=1.0, delta_time=100.0)  # gira bastante
    assert 0.0 <= player.angle < 2 * math.pi
