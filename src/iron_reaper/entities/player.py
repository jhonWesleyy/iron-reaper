"""Entidade do jogador: posição, rotação, vida, munição e movimento."""

from __future__ import annotations

import math

from iron_reaper.config import (
    PLAYER_MAX_HEALTH,
    PLAYER_MOVE_SPEED,
    PLAYER_RADIUS,
    PLAYER_ROTATE_SPEED,
    PLAYER_START_AMMO,
)
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level


class Player:
    """Representa o jogador: posição/ângulo no mundo e seu estado vital."""

    def __init__(self, start_position: tuple[float, float], start_angle: float) -> None:
        self.position: Vector2 = Vector2(*start_position)
        self.angle: float = start_angle
        self.health: int = PLAYER_MAX_HEALTH
        self.ammo: int = PLAYER_START_AMMO
        self.score: int = 0

    @property
    def is_alive(self) -> bool:
        return self.health > 0

    def take_damage(self, amount: int) -> None:
        """Aplica dano ao jogador, sem deixar a vida ficar negativa."""
        self.health = max(0, self.health - amount)

    def heal(self, amount: int) -> None:
        """Restaura vida do jogador, respeitando o limite máximo."""
        self.health = min(PLAYER_MAX_HEALTH, self.health + amount)

    def rotate(self, direction: float, delta_time: float) -> None:
        """Gira o jogador a uma taxa constante. `direction`: -1 (esquerda) a 1 (direita)."""
        self.rotate_by(direction * PLAYER_ROTATE_SPEED * delta_time)

    def rotate_by(self, radians: float) -> None:
        """Gira o jogador por um deslocamento angular bruto (ex.: vindo do mouse)."""
        self.angle = (self.angle + radians) % (2 * math.pi)

    def move(self, forward: float, strafe: float, delta_time: float, level: Level) -> None:
        """Move o jogador para frente/trás e/ou lateralmente, com colisão.

        Args:
            forward: -1.0 (recuar) a 1.0 (avançar).
            strafe: -1.0 (esquerda) a 1.0 (direita).
            delta_time: Tempo desde o último frame, em segundos (para
                movimento independente de FPS).
            level: Nível atual, usado para checar colisão com paredes.
        """
        direction = Vector2(math.cos(self.angle), math.sin(self.angle))
        # Vetor perpendicular à direção do olhar, usado para o strafe lateral.
        perpendicular = Vector2(-direction.y, direction.x)

        movement = direction * forward + perpendicular * strafe
        move_length = movement.length()
        if move_length > 1e-9:
            # Normaliza para que mover na diagonal não seja mais rápido.
            movement = movement * (1.0 / move_length)

        step = movement * (PLAYER_MOVE_SPEED * delta_time)

        # Testa cada eixo separadamente, permitindo "deslizar" ao longo de
        # paredes em vez de travar completamente ao colidir na diagonal.
        next_x = Vector2(self.position.x + step.x, self.position.y)
        if level.can_move_to(next_x, PLAYER_RADIUS):
            self.position.x = next_x.x

        next_y = Vector2(self.position.x, self.position.y + step.y)
        if level.can_move_to(next_y, PLAYER_RADIUS):
            self.position.y = next_y.y
