"""Testes da geometria procedural (engine3d.primitives, world3d.level_builder).

Estes testes validam apenas os arrays de vértices em CPU (numpy) — nenhum
contexto OpenGL é necessário, então rodam em qualquer ambiente, incluindo CI
sem GPU.
"""

from __future__ import annotations

import numpy as np

from iron_reaper.engine3d.primitives import (
    box_colored,
    ceiling_quad,
    cylinder_colored,
    floor_quad,
    translate,
    wall_quad_x,
    wall_quad_z,
)
from iron_reaper.world.level import Level
from iron_reaper.world3d.level_builder import build_level_geometry

_SIMPLE_ROOM: list[list[int]] = [
    [1, 1, 1, 1, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 0, 0, 0, 1],
    [1, 1, 1, 1, 1],
]


def test_quad_textured_has_six_vertices_with_eight_components() -> None:
    quad = floor_quad(0.0, 0.0, 1.0, 1.0, y=0.0)
    assert quad.shape == (6, 8)  # 2 triângulos x 3 vértices, posição+normal+uv


def test_floor_quad_normal_points_up() -> None:
    quad = floor_quad(0.0, 0.0, 2.0, 2.0, y=0.0)
    normals = quad[:, 3:6]
    assert np.allclose(normals, [0.0, 1.0, 0.0])


def test_ceiling_quad_normal_points_down() -> None:
    quad = ceiling_quad(0.0, 0.0, 2.0, 2.0, y=3.0)
    normals = quad[:, 3:6]
    assert np.allclose(normals, [0.0, -1.0, 0.0])


def test_wall_quad_x_normal_matches_facing_direction() -> None:
    positive = wall_quad_x(1.0, 0.0, 1.0, 0.0, 2.0, facing_positive_x=True)
    negative = wall_quad_x(1.0, 0.0, 1.0, 0.0, 2.0, facing_positive_x=False)
    assert np.allclose(positive[:, 3:6], [1.0, 0.0, 0.0])
    assert np.allclose(negative[:, 3:6], [-1.0, 0.0, 0.0])


def test_wall_quad_z_normal_matches_facing_direction() -> None:
    positive = wall_quad_z(1.0, 0.0, 1.0, 0.0, 2.0, facing_positive_z=True)
    negative = wall_quad_z(1.0, 0.0, 1.0, 0.0, 2.0, facing_positive_z=False)
    assert np.allclose(positive[:, 3:6], [0.0, 0.0, 1.0])
    assert np.allclose(negative[:, 3:6], [0.0, 0.0, -1.0])


def test_box_colored_has_36_vertices_with_nine_components() -> None:
    box = box_colored(half_extents=(0.5, 0.5, 0.5), color=(1.0, 0.0, 0.0))
    assert box.shape == (36, 9)  # 6 faces x 2 triângulos x 3 vértices


def test_cylinder_colored_vertex_count_scales_with_segments() -> None:
    with_caps = cylinder_colored(radius=0.2, height=1.0, color=(0.5, 0.5, 0.5), segments=8)
    without_caps = cylinder_colored(
        radius=0.2, height=1.0, color=(0.5, 0.5, 0.5), segments=8, include_caps=False
    )
    # Cada segmento: 6 vértices da lateral + (com tampas) 6 vértices extras.
    assert with_caps.shape[0] == 8 * 12
    assert without_caps.shape[0] == 8 * 6


def test_translate_only_changes_position_columns() -> None:
    box = box_colored(half_extents=(0.5, 0.5, 0.5), color=(0.2, 0.3, 0.4))
    moved = translate(box, (10.0, 20.0, 30.0))

    assert np.allclose(moved[:, 0] - box[:, 0], 10.0)
    assert np.allclose(moved[:, 1] - box[:, 1], 20.0)
    assert np.allclose(moved[:, 2] - box[:, 2], 30.0)
    # Normais e cores (colunas 3 em diante) não devem ser alteradas.
    assert np.allclose(moved[:, 3:], box[:, 3:])


def test_build_level_geometry_groups_by_material() -> None:
    level = Level(_SIMPLE_ROOM)
    geometry = build_level_geometry(level)

    assert "floor" in geometry
    assert "ceiling" in geometry
    assert 1 in geometry  # paredes de tile_value == 1

    # Todo array de geometria gerado deve usar o formato texturizado (8 componentes).
    for vertices in geometry.values():
        assert vertices.shape[1] == 8
        assert vertices.shape[0] % 3 == 0  # múltiplo de 3 (triângulos completos)


def test_build_level_geometry_does_not_emit_internal_wall_faces() -> None:
    """Um mapa totalmente sólido não deve gerar nenhuma face de parede
    (todas as faces fariam fronteira com outra parede, nunca com espaço livre).
    """
    solid_block = [[1, 1, 1], [1, 1, 1], [1, 1, 1]]
    level = Level(solid_block)

    geometry = build_level_geometry(level)

    assert "floor" not in geometry
    assert "ceiling" not in geometry
    assert 1 not in geometry
