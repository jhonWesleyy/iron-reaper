"""Testes do inimigo do motor 3D (entities3d.enemy3d)."""

from __future__ import annotations

import numpy as np

from iron_reaper.entities3d.enemy3d import Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.types import EntityState
from iron_reaper.world.level import Level

_OPEN_FIELD: list[list[int]] = [[1] * 20] + [[1] + [0] * 18 + [1] for _ in range(18)] + [[1] * 20]

# Campo aberto 20x20 dividido ao meio por uma parede contínua na coluna x=10.
_SPLIT_FIELD: list[list[int]] = [
    [1 if x in (0, 10, 19) or y in (0, 19) else 0 for x in range(20)] for y in range(20)
]


def test_enemy_starts_idle_and_alive() -> None:
    enemy = Enemy3D(position=(10.0, 10.0))
    assert enemy.state == EntityState.IDLE
    assert enemy.is_alive is True


def test_take_damage_until_death() -> None:
    enemy = Enemy3D(position=(10.0, 10.0))
    enemy.take_damage(enemy.max_health)
    assert enemy.health == 0
    assert enemy.is_alive is False
    assert enemy.state == EntityState.DEAD


def test_take_damage_after_death_is_noop() -> None:
    enemy = Enemy3D(position=(10.0, 10.0))
    enemy.take_damage(enemy.max_health)
    enemy.take_damage(50)
    assert enemy.health == 0


def test_enemy_chases_player_within_sight_range() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy3D(position=(10.0, 10.0))
    player = Player3D(start_position=(11.0, 10.0))

    initial_distance = enemy.position.distance_to(player.position)
    enemy.update(delta_time=0.5, player=player, level=level)
    new_distance = enemy.position.distance_to(player.position)

    assert enemy.state in (EntityState.CHASING, EntityState.ATTACKING)
    assert new_distance <= initial_distance


def test_enemy_attacks_when_in_range_and_respects_cooldown() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy3D(position=(10.0, 10.0))
    player = Player3D(start_position=(10.5, 10.0))

    first_damage = enemy.update(delta_time=0.1, player=player, level=level)
    second_damage = enemy.update(delta_time=0.1, player=player, level=level)

    assert first_damage > 0
    assert second_damage == 0  # ainda em cooldown


def test_enemy_stays_idle_when_player_is_far_away() -> None:
    level = Level(_OPEN_FIELD)
    enemy = Enemy3D(position=(2.0, 2.0))
    player = Player3D(start_position=(17.0, 17.0))

    enemy.update(delta_time=0.5, player=player, level=level)

    assert enemy.state == EntityState.IDLE


def test_model_matrix_places_enemy_at_its_world_position() -> None:
    enemy = Enemy3D(position=(4.0, 6.0))
    matrix = np.array(enemy.model_matrix())
    # A linha de translação da matriz (vetores-linha) fica na última linha.
    translation = matrix[3, :3]
    assert np.allclose(translation, [4.0, 0.0, 6.0], atol=1e-5)


def test_model_matrix_with_rotation_keeps_enemy_at_world_position() -> None:
    enemy = Enemy3D(position=(4.0, 6.0))
    enemy.facing_yaw = 1.3
    matrix = np.array(enemy.model_matrix())
    assert np.allclose(matrix[3, :3], [4.0, 0.0, 6.0], atol=1e-6)


def test_enemy_does_not_chase_player_behind_wall() -> None:
    # Regressão: antes, o inimigo perseguia o jogador através da parede.
    level = Level(_SPLIT_FIELD)
    enemy = Enemy3D(position=(7.5, 5.5))
    # 6 tiles: dentro do raio de visão, mas atrás da parede.
    player = Player3D(start_position=(13.5, 5.5))

    enemy.update(delta_time=0.5, player=player, level=level)

    assert enemy.state == EntityState.IDLE
    assert (enemy.position.x, enemy.position.y) == (7.5, 5.5)


def test_enemy_does_not_attack_through_wall() -> None:
    # Regressão: distância menor que o alcance de ataque, mas com parede no meio.
    level = Level(_SPLIT_FIELD)
    enemy = Enemy3D(position=(9.95, 5.5))
    player = Player3D(start_position=(11.02, 5.5))

    damage = enemy.update(delta_time=0.1, player=player, level=level)

    assert damage == 0
    assert enemy.state == EntityState.IDLE
