"""Entidade inimiga: um esqueleto blindado com IA simples de persegue-e-ataca."""

from __future__ import annotations

from iron_reaper.config import (
    ENEMY_ATTACK_COOLDOWN,
    ENEMY_ATTACK_DAMAGE,
    ENEMY_ATTACK_RANGE,
    ENEMY_MAX_HEALTH,
    ENEMY_MOVE_SPEED,
    ENEMY_SIGHT_RANGE,
    PALETTE,
)
from iron_reaper.entities.player import Player
from iron_reaper.types import EntityState, Vector2
from iron_reaper.world.level import Level

# Raio de colisão usado para impedir que o inimigo atravesse paredes,
# análogo ao PLAYER_RADIUS mas um pouco maior (o inimigo é "mais robusto").
_ENEMY_RADIUS: float = 0.3


class Enemy:
    """Um inimigo (esqueleto de aço / 'Steel Reaper') com IA reativa simples.

    Máquina de estados:
        IDLE → CHASING: ativado quando o jogador está no raio de visão e
            nenhuma parede bloqueia a linha de visão.
        CHASING → ATTACKING: ativado quando o jogador visível está em alcance de ataque.
        CHASING/ATTACKING → IDLE: ao perder a linha de visão (ainda sem memória
            da última posição nem pathfinding).
        Qualquer estado → DEAD: ativado quando a vida chega a zero.
    """

    def __init__(self, position: tuple[float, float]) -> None:
        self.position: Vector2 = Vector2(*position)
        self.health: int = ENEMY_MAX_HEALTH
        self.max_health: int = ENEMY_MAX_HEALTH
        self.state: EntityState = EntityState.IDLE
        self.color: tuple[int, int, int] = PALETTE.steel
        self._attack_timer: float = 0.0

    @property
    def is_alive(self) -> bool:
        return self.state != EntityState.DEAD

    def take_damage(self, amount: int) -> None:
        """Aplica dano ao inimigo; marca como morto quando a vida zera."""
        if not self.is_alive:
            return
        self.health = max(0, self.health - amount)
        if self.health == 0:
            self.state = EntityState.DEAD
        else:
            self.state = EntityState.HURT

    def update(self, delta_time: float, player: Player, level: Level) -> int:
        """Atualiza a IA do inimigo por um passo de simulação.

        Returns:
            A quantidade de dano causada ao jogador neste frame (0 se nenhum
            ataque ocorreu). O chamador é responsável por aplicar esse dano
            via `player.take_damage(...)`.
        """
        if not self.is_alive:
            return 0

        distance = self.position.distance_to(player.position)
        self._attack_timer = max(0.0, self._attack_timer - delta_time)

        # Só reage a quem enxerga: sem isto o inimigo perseguia e atacava através
        # das paredes. A distância é testada antes por ser bem mais barata.
        if distance > ENEMY_SIGHT_RANGE or not level.has_line_of_sight(
            self.position, player.position
        ):
            self.state = EntityState.IDLE
            return 0

        if distance <= ENEMY_ATTACK_RANGE:
            self.state = EntityState.ATTACKING
            return self._try_attack()

        self.state = EntityState.CHASING
        self._chase(player, delta_time, level)
        return 0

    def _try_attack(self) -> int:
        """Executa um ataque corpo a corpo se o cooldown tiver expirado."""
        if self._attack_timer > 0.0:
            return 0
        self._attack_timer = ENEMY_ATTACK_COOLDOWN
        return ENEMY_ATTACK_DAMAGE

    def _chase(self, player: Player, delta_time: float, level: Level) -> None:
        """Move o inimigo em linha reta na direção do jogador, com colisão."""
        direction = player.position - self.position
        length = direction.length()
        if length < 1e-6:
            return
        direction = direction * (1.0 / length)
        step = direction * (ENEMY_MOVE_SPEED * delta_time)

        next_x = Vector2(self.position.x + step.x, self.position.y)
        if level.can_move_to(next_x, _ENEMY_RADIUS):
            self.position.x = next_x.x

        next_y = Vector2(self.position.x, self.position.y + step.y)
        if level.can_move_to(next_y, _ENEMY_RADIUS):
            self.position.y = next_y.y
