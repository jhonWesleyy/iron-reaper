"""Testes da câmera livre em primeira pessoa (entities3d.camera)."""

from __future__ import annotations

import math

import numpy as np

from iron_reaper.entities3d.camera import Camera
from iron_reaper.types import Vector2


def test_forward_at_zero_rotation_points_into_screen() -> None:
    """Em yaw=0/pitch=0, a câmera deve olhar para -Z (convenção do OpenGL)."""
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7)
    forward = camera.forward
    assert np.allclose(forward, [0.0, 0.0, -1.0], atol=1e-5)


def test_rotate_updates_yaw_and_wraps_around_two_pi() -> None:
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7)
    camera.rotate(delta_yaw=100.0, delta_pitch=0.0)
    assert 0.0 <= camera.yaw < 2 * math.pi


def test_rotate_clamps_pitch_to_limit() -> None:
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7)
    camera.rotate(delta_yaw=0.0, delta_pitch=100.0)  # tenta olhar muito para cima
    assert camera.pitch < math.pi / 2  # nunca deve passar de ~90 graus

    camera.rotate(delta_yaw=0.0, delta_pitch=-200.0)  # agora muito para baixo
    assert camera.pitch > -math.pi / 2


def test_forward_flat_ignores_pitch() -> None:
    """O vetor de movimento horizontal não deve mudar só porque o jogador olhou para baixo."""
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7)
    flat_before = camera.forward_flat
    camera.rotate(delta_yaw=0.0, delta_pitch=0.5)
    flat_after = camera.forward_flat
    assert math.isclose(flat_before.x, flat_after.x, abs_tol=1e-6)
    assert math.isclose(flat_before.y, flat_after.y, abs_tol=1e-6)


def test_right_flat_is_perpendicular_to_forward_flat() -> None:
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7, yaw=0.7)
    forward = camera.forward_flat
    right = camera.right_flat
    dot_product = forward.x * right.x + forward.y * right.y
    assert math.isclose(dot_product, 0.0, abs_tol=1e-6)


def test_eye_world_position_uses_eye_height() -> None:
    camera = Camera(position=Vector2(3.0, 5.0), eye_height=1.7)
    eye = camera.eye_world_position
    assert np.allclose(eye, [3.0, 1.7, 5.0])


def test_view_and_projection_matrices_have_correct_shape() -> None:
    camera = Camera(position=Vector2(0.0, 0.0), eye_height=1.7)
    view = camera.view_matrix()
    projection = camera.projection_matrix(aspect_ratio=16 / 9)
    assert np.array(view).shape == (4, 4)
    assert np.array(projection).shape == (4, 4)
