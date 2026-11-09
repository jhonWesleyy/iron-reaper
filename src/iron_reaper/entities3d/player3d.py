"""Jogador do motor 3D: câmera livre + vida/munição/pontuação + movimento.

O movimento reaproveita a mesma estratégia de colisão "testa cada eixo
separadamente" do motor 2.5D (`entities.player.Player.move`), mas a direção
do movimento agora vem da câmera (yaw), permitindo olhar para cima/baixo
livremente sem que isso afete a movimentação horizontal.
"""

from __future__ import annotations

from iron_reaper.config3d import (
    PLAYER_EYE_HEIGHT,
    PLAYER_MAX_HEALTH,
    PLAYER_MOVE_SPEED,
    PLAYER_RADIUS,
)
from iron_reaper.entities3d.camera import Camera
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level


class Player3D:
    """Representa o jogador no motor 3D: posição (via câmera), vida e munição."""

    def __init__(self, start_position: tuple[float, float], start_yaw: float = 0.0) -> None:
        self.camera: Camera = Camera(
            position=Vector2(*start_position), eye_height=PLAYER_EYE_HEIGHT, yaw=start_yaw
        )
        self.health: int = PLAYER_MAX_HEALTH
        self.ammo: int = 0
        self.score: int = 0

    @property
    def is_alive(self) -> bool:
        return self.health > 0

    @property
    def position(self) -> Vector2:
        """Posição horizontal (plano XZ) do jogador, delegada à câmera."""
        return self.camera.position

    def take_damage(self, amount: int) -> None:
        self.health = max(0, self.health - amount)

    def heal(self, amount: int) -> None:
        self.health = min(PLAYER_MAX_HEALTH, self.health + amount)

    def look(self, delta_yaw: float, delta_pitch: float) -> None:
        """Gira a câmera (tipicamente a partir do delta de movimento do mouse)."""
        self.camera.rotate(delta_yaw, delta_pitch)

    def move(self, forward: float, strafe: float, delta_time: float, level: Level) -> None:
        """Move o jogador no plano horizontal, com colisão deslizante por eixo.

        Args:
            forward: -1.0 (recuar) a 1.0 (avançar), relativo à direção da câmera.
            strafe: -1.0 (esquerda) a 1.0 (direita), relativo à direção da câmera.
            delta_time: Tempo desde o último frame, em segundos.
            level: Nível atual, para consulta de colisão.
        """
        forward_dir = self.camera.forward_flat
        right_dir = self.camera.right_flat

        move_x = forward_dir.x * forward + right_dir.x * strafe
        move_y = forward_dir.y * forward + right_dir.y * strafe
        length = (move_x**2 + move_y**2) ** 0.5
        if length > 1e-9:
            move_x /= length
            move_y /= length

        step_x = move_x * PLAYER_MOVE_SPEED * delta_time
        step_y = move_y * PLAYER_MOVE_SPEED * delta_time

        position = self.camera.position
        next_x = Vector2(position.x + step_x, position.y)
        if level.can_move_to(next_x, PLAYER_RADIUS):
            position.x = next_x.x

        next_y = Vector2(position.x, position.y + step_y)
        if level.can_move_to(next_y, PLAYER_RADIUS):
            position.y = next_y.y
