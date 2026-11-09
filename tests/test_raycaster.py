"""Testes do motor de raycasting (engine.raycaster)."""

from __future__ import annotations

import math

from iron_reaper.engine.raycaster import cast_rays_for_frame, cast_single_ray
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level

# Sala simples 5x5 com paredes na borda — suficiente para testar o DDA sem
# depender dos mapas reais do jogo (que podem mudar).
_SIMPLE_ROOM: list[list[int]] = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1],
]


def test_ray_hits_east_wall() -> None:
    """Um raio apontado para leste, do centro da sala, deve bater na parede direita."""
    level = Level(_SIMPLE_ROOM)
    origin = Vector2(2.5, 2.5)

    hit = cast_single_ray(level, origin, angle=0.0)

    # A parede leste está em x=4, então a distância esperada é 4 - 2.5 = 1.5.
    assert math.isclose(hit.distance, 1.5, rel_tol=1e-3)
    assert hit.tile_value == 1


def test_ray_hits_south_wall() -> None:
    """Um raio apontado para sul (ângulo pi/2) deve bater na parede inferior."""
    level = Level(_SIMPLE_ROOM)
    origin = Vector2(2.5, 2.5)

    hit = cast_single_ray(level, origin, angle=math.pi / 2)

    assert math.isclose(hit.distance, 1.5, rel_tol=1e-3)


def test_ray_distance_increases_further_from_wall() -> None:
    """Quanto mais perto da parede o observador estiver, menor a distância detectada."""
    level = Level(_SIMPLE_ROOM)

    near = cast_single_ray(level, Vector2(3.5, 2.5), angle=0.0)
    far = cast_single_ray(level, Vector2(1.5, 2.5), angle=0.0)

    assert near.distance < far.distance


def test_cast_rays_for_frame_yields_render_columns() -> None:
    """O gerador de raios de um frame deve produzir exatamente uma coluna por raio."""
    from iron_reaper.config import RENDER_COLUMNS

    level = Level(_SIMPLE_ROOM)
    hits = list(cast_rays_for_frame(level, Vector2(2.5, 2.5), facing_angle=0.0))

    assert len(hits) == RENDER_COLUMNS
    # As colunas devem vir em ordem crescente, da esquerda para a direita.
    assert [column for column, _ in hits] == list(range(RENDER_COLUMNS))
