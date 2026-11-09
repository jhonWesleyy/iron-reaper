"""Matematica de matrizes 4x4 para o motor 3D (apenas NumPy).

Substitui a biblioteca `pyrr`, que esta sem manutencao desde 2022 e emite
avisos de depreciacao com NumPy 2.5+ (e quebrara quando a API for removida).

Convencao (a mesma do `pyrr`, para manter o comportamento identico):
    - Matrizes sao armazenadas em ordem de linhas e usadas com *vetores-linha*:
      ``v' = v @ M``. A translacao fica na **ultima linha**.
    - Enviadas ao OpenGL como bytes row-major, o driver as le como
      column-major, o que equivale a transposta, ou seja, a convencao usual de
      vetores-coluna dos shaders (``gl_Position = P * V * M * v``).
    - Compor transformacoes: a ordem de aplicacao e da esquerda para a direita.
      ``rotation_y(a) @ translation(x, y, z)`` primeiro gira em torno da
      origem do objeto e depois o move para (x, y, z). Inverter a ordem faz o
      objeto orbitar a origem do mundo.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
import numpy.typing as npt

Matrix4 = npt.NDArray[np.float64]
Vector3Like = Sequence[float] | npt.NDArray[np.floating]


def identity() -> Matrix4:
    """Matriz identidade 4x4."""
    return np.eye(4, dtype=np.float64)


def translation(x: float, y: float, z: float) -> Matrix4:
    """Matriz de translacao (deslocamento na ultima linha)."""
    matrix = identity()
    matrix[3, 0:3] = (x, y, z)
    return matrix


def rotation_x(theta: float) -> Matrix4:
    """Rotacao de `theta` radianos em torno do eixo X."""
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    matrix = identity()
    matrix[1, 1], matrix[1, 2] = cos_t, -sin_t
    matrix[2, 1], matrix[2, 2] = sin_t, cos_t
    return matrix


def rotation_y(theta: float) -> Matrix4:
    """Rotacao de `theta` radianos em torno do eixo Y."""
    cos_t, sin_t = math.cos(theta), math.sin(theta)
    matrix = identity()
    matrix[0, 0], matrix[0, 2] = cos_t, sin_t
    matrix[2, 0], matrix[2, 2] = -sin_t, cos_t
    return matrix


def _normalize(vector: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    length = float(np.linalg.norm(vector))
    if length < 1e-12:
        raise ValueError("Nao e possivel normalizar um vetor de comprimento zero.")
    result: npt.NDArray[np.float64] = vector / length
    return result


def look_at(eye: Vector3Like, target: Vector3Like, up: Vector3Like) -> Matrix4:
    """Matriz de view (camera olhando de `eye` para `target`), padrao OpenGL.

    A camera olha para -Z no espaco da view. `up` nao pode ser paralelo a
    direcao do olhar (por isso o pitch da camera e limitado a +/-89 graus).
    """
    eye_v = np.asarray(eye, dtype=np.float64)
    forward = _normalize(np.asarray(target, dtype=np.float64) - eye_v)
    side = _normalize(np.cross(forward, np.asarray(up, dtype=np.float64)))
    true_up = _normalize(np.cross(side, forward))

    matrix = identity()
    matrix[0:3, 0] = side
    matrix[0:3, 1] = true_up
    matrix[0:3, 2] = -forward
    matrix[3, 0] = -float(np.dot(side, eye_v))
    matrix[3, 1] = -float(np.dot(true_up, eye_v))
    matrix[3, 2] = float(np.dot(forward, eye_v))
    return matrix


def perspective(fovy_degrees: float, aspect: float, near: float, far: float) -> Matrix4:
    """Matriz de projecao em perspectiva (equivalente ao gluPerspective)."""
    if near <= 0.0 or far <= near:
        raise ValueError("Exige-se 0 < near < far.")
    top = near * math.tan(math.radians(fovy_degrees) / 2.0)
    right = top * aspect

    matrix = np.zeros((4, 4), dtype=np.float64)
    matrix[0, 0] = near / right
    matrix[1, 1] = near / top
    matrix[2, 2] = -(far + near) / (far - near)
    matrix[2, 3] = -1.0
    matrix[3, 2] = -2.0 * far * near / (far - near)
    return matrix
