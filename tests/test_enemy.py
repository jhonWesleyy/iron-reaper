"""Testes da entidade Enemy (entities.enemy)."""

from __future__ import annotations

from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.types import EntityState
from iron_reaper.world.level import Level

_OPEN_FIELD: list[list[int]] = [[1] * 20] + [[1] + [0] * 18 + [1] for _ in range(18)] + [[1] * 20]

# Campo aberto 20x20 dividido ao meio por uma parede contínua na coluna x=10.
_SPLIT_FIELD: list[list[int]] = [
    [1 if x in (0, 10, 19) or y in (0, 19) else 0 for x in range(20)] for y in range(20)
]


def test_enemy_starts_idle_and_alive() -> None:
    enemy = Enemy(position=(10.0, 10.0))
    assert enemy.state == EntityState.IDLE
    assert enemy.is_alive is True


def test_take_damage_until_death() -> None:
    enemy = Enemy(position=(10.0, 10.0))
    enemy.take_damage(enemy.max_health)
    assert enemy.health == 0
    assert enemy.is_alive is False
    assert enemy.state == EntityState.DEAD


def test_take_damage_after_death_is_noop() -> None:
    enemy = Enemy(position=(10.0, 10.0))
    enemy.take_damage(enemy.max_health)
    enemy.take_damage(50)  # não deve causar erro nem health negativo
    assert enemy.health == 0


def test_enemy_chases_player_within_sight_range() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy(position=(10.0, 10.0))
    player = Player(start_position=(11.0, 10.0), start_angle=0.0)  # 1 unidade de distância

    initial_distance = enemy.position.distance_to(player.position)
    enemy.update(delta_time=0.5, player=player, level=level)
    new_distance = enemy.position.distance_to(player.position)

    assert enemy.state in (EntityState.CHASING, EntityState.ATTACKING)
    assert new_distance <= initial_distance


def test_enemy_attacks_when_in_range_and_respects_cooldown() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy(position=(10.0, 10.0))
    player = Player(start_position=(10.5, 10.0), start_angle=0.0)  # bem próximo

    first_damage = enemy.update(delta_time=0.1, player=player, level=level)
    second_damage_immediately = enemy.update(delta_time=0.1, player=player, level=level)

    assert first_damage > 0
    assert second_damage_immediately == 0  # ainda em cooldown


def test_enemy_stays_idle_when_player_is_far_away() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy(position=(2.0, 2.0))
    player = Player(start_position=(17.0, 17.0), start_angle=0.0)

    enemy.update(delta_time=0.5, player=player, level=level)

    assert enemy.state == EntityState.IDLE


def test_enemy_does_not_chase_player_behind_wall() -> None:
    # Regressão: antes, o inimigo perseguia o jogador através da parede.
    level = Level(_SPLIT_FIELD)
    enemy = Enemy(position=(7.5, 5.5))
    # 6 tiles: dentro do raio de visão, mas atrás da parede.
    player = Player(start_position=(13.5, 5.5), start_angle=0.0)

    enemy.update(delta_time=0.5, player=player, level=level)

    assert enemy.state == EntityState.IDLE
    assert (enemy.position.x, enemy.position.y) == (7.5, 5.5)


def test_enemy_does_not_attack_through_wall() -> None:
    # Regressão: distância menor que o alcance de ataque, mas com parede no meio.
    level = Level(_SPLIT_FIELD)
    enemy = Enemy(position=(9.95, 5.5))
    player = Player(start_position=(11.02, 5.5), start_angle=0.0)

    damage = enemy.update(delta_time=0.1, player=player, level=level)

    assert damage == 0
    assert enemy.state == EntityState.IDLE
