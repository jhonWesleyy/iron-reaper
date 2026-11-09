"""Arma do jogador: dispara um "hitscan" (raio instantâneo) contra inimigos."""

from __future__ import annotations

import math

from iron_reaper.config import WEAPON_DAMAGE, WEAPON_FIRE_COOLDOWN, WEAPON_RANGE
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.world.level import Level


class Weapon:
    """Arma "hitscan": ao disparar, verifica imediatamente qual inimigo foi
    atingido, sem precisar simular uma bala viajando pelo mundo (mais simples
    e perfeitamente adequado ao estilo arcade de Doom/Wolfenstein).
    """

    def __init__(self) -> None:
        self._cooldown_remaining: float = 0.0

    @property
    def can_fire(self) -> bool:
        return self._cooldown_remaining <= 0.0

    def update(self, delta_time: float) -> None:
        """Reduz o temporizador de recarga entre tiros."""
        self._cooldown_remaining = max(0.0, self._cooldown_remaining - delta_time)

    def fire(
        self, player: Player, enemies: list[Enemy], level: Level | None = None
    ) -> Enemy | None:
        """Tenta disparar; retorna o inimigo atingido (se houver).

        A lógica encontra, entre todos os inimigos vivos dentro do alcance e
        de um pequeno cone de tolerância em frente ao jogador, o mais
        próximo e mais alinhado com a mira — simulando um "hitscan" simples.
        Se `level` for informado, paredes entre o jogador e o alvo bloqueiam o tiro.
        """
        if not self.can_fire or player.ammo <= 0:
            return None

        self._cooldown_remaining = WEAPON_FIRE_COOLDOWN
        player.ammo -= 1

        target = self._find_target(player, enemies, level)
        if target is not None:
            target.take_damage(WEAPON_DAMAGE)
        return target

    @staticmethod
    def _find_target(
        player: Player, enemies: list[Enemy], level: Level | None = None
    ) -> Enemy | None:
        """Encontra o inimigo mais próximo dentro de um pequeno cone de mira."""
        aim_tolerance = 0.12  # radianos (~7 graus) de tolerância na mira
        best_target: Enemy | None = None
        best_distance = WEAPON_RANGE

        for enemy in enemies:
            if not enemy.is_alive:
                continue

            delta = enemy.position - player.position
            distance = delta.length()
            if distance > WEAPON_RANGE or distance >= best_distance:
                continue

            angle_to_enemy = math.atan2(delta.y, delta.x) - player.angle
            angle_to_enemy = (angle_to_enemy + math.pi) % (2 * math.pi) - math.pi

            if abs(angle_to_enemy) <= aim_tolerance:
                blocked = level is not None and not level.has_line_of_sight(
                    player.position, enemy.position
                )
                if blocked:
                    continue
                best_target = enemy
                best_distance = distance

        return best_target
