"""Câmera livre em primeira pessoa (6 graus de liberdade de rotação).

Diferente do motor 2.5D (que só girava no plano horizontal), esta câmera
suporta `yaw` (giro horizontal) e `pitch` (olhar para cima/baixo), como em
um FPS 3D real. A posição horizontal reaproveita `iron_reaper.types.Vector2`
(eixo X do mundo 3D = `x`, eixo Z do mundo 3D = `y`) para que a mesma lógica
de colisão do motor 2.5D (`world.level.Level.can_move_to`) possa ser usada
sem modificações.
"""

from __future__ import annotations

import math

import numpy as np

from iron_reaper.config3d import FAR_PLANE, FOV_Y_DEGREES, NEAR_PLANE, PITCH_LIMIT_DEGREES
from iron_reaper.engine3d import math3d
from iron_reaper.types import Vector2

_PITCH_LIMIT_RAD: float = math.radians(PITCH_LIMIT_DEGREES)
_WORLD_UP: tuple[float, float, float] = (0.0, 1.0, 0.0)


class Camera:
    """Câmera em primeira pessoa com posição horizontal + altura fixa dos olhos.

    A rotação é armazenada como `yaw` (em torno do eixo Y) e `pitch` (olhar
    para cima/baixo), ambos em radianos. Em yaw=0/pitch=0, a câmera encara a
    direção -Z do mundo (convenção padrão do OpenGL).
    """

    def __init__(self, position: Vector2, eye_height: float, yaw: float = 0.0) -> None:
        self.position: Vector2 = position
        self.eye_height: float = eye_height
        self.yaw: float = yaw
        self.pitch: float = 0.0

    @property
    def eye_world_position(self) -> np.ndarray:
        """Posição 3D dos "olhos" da câmera no mundo, como array numpy (x, y, z)."""
        return np.array([self.position.x, self.eye_height, self.position.y], dtype="f4")

    @property
    def forward(self) -> np.ndarray:
        """Vetor unitário apontando para onde a câmera está olhando."""
        return np.array(
            [
                math.sin(self.yaw) * math.cos(self.pitch),
                math.sin(self.pitch),
                -math.cos(self.yaw) * math.cos(self.pitch),
            ],
            dtype="f4",
        )

    @property
    def forward_flat(self) -> Vector2:
        """Vetor de direção (apenas no plano XZ, ignorando o pitch) — usado
        para movimento, já que andar "para frente" não deve fazer o jogador
        subir/descer apenas por estar olhando para cima/baixo.
        """
        return Vector2(math.sin(self.yaw), -math.cos(self.yaw))

    @property
    def right_flat(self) -> Vector2:
        """Vetor perpendicular a `forward_flat`, usado para o strafe lateral."""
        forward = self.forward_flat
        return Vector2(forward.y, -forward.x)

    def rotate(self, delta_yaw: float, delta_pitch: float) -> None:
        """Aplica uma rotação relativa (tipicamente vinda do movimento do mouse)."""
        self.yaw = (self.yaw + delta_yaw) % (2.0 * math.pi)
        self.pitch = max(-_PITCH_LIMIT_RAD, min(_PITCH_LIMIT_RAD, self.pitch + delta_pitch))

    def view_matrix(self) -> math3d.Matrix4:
        """Constrói a matriz de view (look-at) a partir da posição/rotação atuais."""
        eye = self.eye_world_position
        target = eye + self.forward
        return math3d.look_at(eye, target, _WORLD_UP)

    @staticmethod
    def projection_matrix(aspect_ratio: float) -> math3d.Matrix4:
        """Constrói a matriz de projeção em perspectiva da câmera."""
        return math3d.perspective(FOV_Y_DEGREES, aspect_ratio, NEAR_PLANE, FAR_PLANE)
