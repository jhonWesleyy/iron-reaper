"""Testes do inimigo do motor 3D (entities3d.enemy3d)."""

from __future__ import annotations

import numpy as np

from iron_reaper.config3d import ENEMY_MEMORY_DURATION
from iron_reaper.entities3d.enemy3d import Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.types import EntityState, Vector2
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


# --- Memória e procura (perdeu o jogador de vista) ---------------------------

# Parede na coluna x=10 com uma única abertura em (10, 6), e um "bolso" em
# (1, 1) cercado de paredes onde o jogador pode se esconder de qualquer ponto.
_POCKET_TILES = ((2, 1), (1, 2), (2, 2))
_GAP_FIELD: list[list[int]] = [
    [
        1 if x in (0, 19) or y in (0, 19) or (x == 10 and y != 6) or (x, y) in _POCKET_TILES else 0
        for x in range(20)
    ]
    for y in range(20)
]
_HIDDEN_SPOT = (1.5, 1.5)
_STEP = 1.0 / 60.0


def _state_of(enemy: Enemy3D) -> EntityState:
    # Lido por função: o mypy estreita `enemy.state` após um assert e acusaria
    # "comparação impossível" nas checagens seguintes, que mudam com o update.
    return enemy.state


def _simulate(enemy: Enemy3D, player: Player3D, level: Level, seconds: float) -> None:
    for _ in range(round(seconds / _STEP)):
        enemy.update(delta_time=_STEP, player=player, level=level)


def _lose_sight(enemy: Enemy3D, level: Level) -> tuple[Player3D, tuple[float, float]]:
    """Faz o inimigo ver o jogador uma vez e depois o esconde; devolve (jogador, onde foi visto)."""
    seen_at = (8.0, 5.5)
    player = Player3D(start_position=seen_at)
    enemy.update(delta_time=_STEP, player=player, level=level)
    assert _state_of(enemy) == EntityState.CHASING
    # Muda a posição do MESMO objeto: a memória precisa ser uma cópia.
    player.position.x, player.position.y = _HIDDEN_SPOT
    return player, seen_at


def test_enemy_goes_to_last_seen_position_after_losing_sight() -> None:
    level = Level(_GAP_FIELD)
    enemy = Enemy3D(position=(4.5, 5.5))
    player, seen_at = _lose_sight(enemy, level)

    _simulate(enemy, player, level, seconds=3.0)

    assert _state_of(enemy) == EntityState.SEARCHING
    assert enemy.last_seen_position is not None
    assert enemy.last_seen_position.as_tuple() == seen_at
    assert enemy.position.distance_to(Vector2(*seen_at)) < 0.1


def test_enemy_gives_up_after_memory_duration() -> None:
    level = Level(_GAP_FIELD)
    enemy = Enemy3D(position=(4.5, 5.5))
    player, _ = _lose_sight(enemy, level)

    _simulate(enemy, player, level, seconds=ENEMY_MEMORY_DURATION - 0.1)
    assert _state_of(enemy) == EntityState.SEARCHING

    _simulate(enemy, player, level, seconds=0.2)
    assert _state_of(enemy) == EntityState.IDLE
    assert enemy.last_seen_position is None

    resting_place = enemy.position.as_tuple()
    _simulate(enemy, player, level, seconds=1.0)
    assert _state_of(enemy) == EntityState.IDLE
    assert enemy.position.as_tuple() == resting_place


def test_enemy_resumes_chase_when_it_sees_player_again() -> None:
    level = Level(_GAP_FIELD)
    enemy = Enemy3D(position=(4.5, 5.5))
    player, _ = _lose_sight(enemy, level)
    _simulate(enemy, player, level, seconds=1.0)
    assert _state_of(enemy) == EntityState.SEARCHING

    player.position.x, player.position.y = (7.5, 8.5)  # volta a ficar à vista
    enemy.update(delta_time=_STEP, player=player, level=level)

    assert _state_of(enemy) == EntityState.CHASING
    assert enemy.last_seen_position is not None
    assert enemy.last_seen_position.as_tuple() == (7.5, 8.5)


def test_search_follows_grid_path_around_wall() -> None:
    level = Level(_GAP_FIELD)
    enemy = Enemy3D(position=(13.5, 5.5))
    player = Player3D(start_position=(11.5, 5.5))
    enemy.update(delta_time=_STEP, player=player, level=level)
    player.position.x, player.position.y = _HIDDEN_SPOT
    # O inimigo é levado para o outro lado da parede: a linha reta até onde viu
    # o jogador cruza a parede, então só chega lá pela abertura em (10, 6).
    enemy.position = Vector2(8.5, 5.5)
    target = Vector2(11.5, 5.5)

    visited: set[tuple[int, int]] = set()
    for _ in range(round(4.0 / _STEP)):
        enemy.update(delta_time=_STEP, player=player, level=level)
        visited.add((int(enemy.position.x), int(enemy.position.y)))
        assert not level.is_wall(enemy.position.x, enemy.position.y)

    assert (10, 6) in visited
    assert enemy.position.distance_to(target) < 0.1
    assert _state_of(enemy) == EntityState.SEARCHING
