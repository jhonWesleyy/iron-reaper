"""Testes da matemática de matrizes 4x4 (engine3d.math3d)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from iron_reaper.engine3d import math3d


def _apply(point: tuple[float, float, float], matrix: math3d.Matrix4) -> np.ndarray:
    """Aplica a matriz a um ponto usando a convenção de vetores-linha."""
    return np.array([*point, 1.0]) @ matrix


def test_identity_leaves_points_unchanged() -> None:
    assert np.allclose(_apply((1.0, 2.0, 3.0), math3d.identity())[:3], [1.0, 2.0, 3.0])


def test_translation_moves_points_and_lives_in_last_row() -> None:
    matrix = math3d.translation(4.0, 5.0, 6.0)
    assert np.allclose(matrix[3, :3], [4.0, 5.0, 6.0])
    assert np.allclose(_apply((1.0, 1.0, 1.0), matrix)[:3], [5.0, 6.0, 7.0])


def test_rotation_y_quarter_turn_maps_x_to_z() -> None:
    # Convenção de vetores-linha (herdada do pyrr): v @ M.
    result = _apply((1.0, 0.0, 0.0), math3d.rotation_y(math.pi / 2))
    assert np.allclose(result[:3], [0.0, 0.0, 1.0], atol=1e-12)


def test_rotation_x_quarter_turn_maps_y_to_minus_z() -> None:
    result = _apply((0.0, 1.0, 0.0), math3d.rotation_x(math.pi / 2))
    assert np.allclose(result[:3], [0.0, 0.0, -1.0], atol=1e-12)


def test_compose_rotation_then_translation_keeps_object_at_its_position() -> None:
    """Girar em torno da origem do objeto e depois movê-lo (ordem usada nos inimigos)."""
    model = math3d.rotation_y(1.234) @ math3d.translation(4.0, 0.0, 6.0)
    assert np.allclose(_apply((0.0, 0.0, 0.0), model)[:3], [4.0, 0.0, 6.0])
    # O inverso (translação e depois rotação) faria o objeto orbitar a origem.
    wrong = math3d.translation(4.0, 0.0, 6.0) @ math3d.rotation_y(1.234)
    assert not np.allclose(_apply((0.0, 0.0, 0.0), wrong)[:3], [4.0, 0.0, 6.0])


def test_look_at_places_target_in_front_of_camera() -> None:
    eye, target = (3.0, 1.7, 5.0), (3.0, 1.7, 2.0)
    view = math3d.look_at(eye, target, (0.0, 1.0, 0.0))
    assert np.allclose(_apply(eye, view)[:3], [0.0, 0.0, 0.0], atol=1e-12)
    # A câmera olha para -Z no espaço da view.
    assert np.allclose(_apply(target, view)[:3], [0.0, 0.0, -3.0], atol=1e-12)


def test_look_at_rejects_degenerate_direction() -> None:
    with pytest.raises(ValueError):
        math3d.look_at((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 1.0, 0.0))


def test_perspective_maps_near_and_far_planes_to_ndc_range() -> None:
    proj = math3d.perspective(70.0, 1.6, 0.05, 60.0)
    near = _apply((0.0, 0.0, -0.05), proj)
    far = _apply((0.0, 0.0, -60.0), proj)
    assert near[2] / near[3] == pytest.approx(-1.0)
    assert far[2] / far[3] == pytest.approx(1.0)


def test_perspective_rejects_invalid_planes() -> None:
    with pytest.raises(ValueError):
        math3d.perspective(70.0, 1.0, 0.0, 10.0)
    with pytest.raises(ValueError):
        math3d.perspective(70.0, 1.0, 5.0, 1.0)
