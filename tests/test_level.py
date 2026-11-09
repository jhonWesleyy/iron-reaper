"""Testes do nível e da lógica de colisão (world.level)."""

from __future__ import annotations

from iron_reaper.types import Vector2
from iron_reaper.world.level import Level

_SIMPLE_ROOM: list[list[int]] = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1],
]


def test_tile_at_returns_correct_value() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.tile_at(0, 0) == 1
    assert level.tile_at(2, 2) == 0


def test_tile_at_out_of_bounds_is_wall() -> None:
    """Qualquer coordenada fora da grade deve ser tratada como parede sólida."""
    level = Level(_SIMPLE_ROOM)
    assert level.tile_at(-1, 0) == 1
    assert level.tile_at(99, 99) == 1


def test_is_wall_matches_tile_value() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.is_wall(0.5, 0.5) is True
    assert level.is_wall(2.5, 2.5) is False


def test_can_move_to_open_space() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.can_move_to(Vector2(2.5, 2.5), radius=0.25) is True


def test_can_move_to_rejects_position_inside_wall() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.can_move_to(Vector2(0.5, 0.5), radius=0.25) is False


def test_can_move_to_rejects_when_too_close_to_wall() -> None:
    """Mesmo com o centro em espaço livre, um raio grande pode "encostar" na parede."""
    level = Level(_SIMPLE_ROOM)
    # Centro em x=1.1 (livre), mas radius=0.2 colide com a parede em x=1.
    assert level.can_move_to(Vector2(1.1, 2.5), radius=0.2) is False


def test_line_of_sight_clear_in_open_room() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.has_line_of_sight(Vector2(1.5, 1.5), Vector2(3.5, 3.5))


def test_line_of_sight_blocked_by_wall() -> None:
    grid = [
        [1, 1, 1, 1, 1],
        [1, 0, 0, 0, 1],
        [1, 1, 1, 0, 1],  # divisória com passagem só na direita
        [1, 0, 0, 0, 1],
        [1, 1, 1, 1, 1],
    ]
    level = Level(grid)
    assert not level.has_line_of_sight(Vector2(1.5, 1.5), Vector2(1.5, 3.5))
    assert level.has_line_of_sight(Vector2(3.5, 1.5), Vector2(3.5, 3.5))


def test_line_of_sight_same_point_is_clear() -> None:
    level = Level(_SIMPLE_ROOM)
    assert level.has_line_of_sight(Vector2(2.5, 2.5), Vector2(2.5, 2.5))
