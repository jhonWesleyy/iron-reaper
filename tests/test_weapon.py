"""Testes da arma do jogador (entities.weapon)."""

from __future__ import annotations

from iron_reaper.config import WEAPON_FIRE_COOLDOWN
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.entities.weapon import Weapon


def test_fire_consumes_ammo() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)
    starting_ammo = player.ammo
    weapon = Weapon()

    weapon.fire(player, enemies=[])

    assert player.ammo == starting_ammo - 1


def test_fire_without_ammo_does_nothing() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)
    player.ammo = 0
    weapon = Weapon()

    result = weapon.fire(player, enemies=[])

    assert result is None


def test_fire_hits_enemy_directly_ahead() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)  # encarando leste (+x)
    enemy = Enemy(position=(5.0, 0.0))
    weapon = Weapon()

    target = weapon.fire(player, enemies=[enemy])

    assert target is enemy
    assert enemy.health < enemy.max_health


def test_fire_misses_enemy_outside_aim_cone() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)  # encarando leste
    enemy = Enemy(position=(0.0, 5.0))  # está ao sul, fora da mira
    weapon = Weapon()

    target = weapon.fire(player, enemies=[enemy])

    assert target is None
    assert enemy.health == enemy.max_health


def test_weapon_respects_fire_cooldown() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)
    enemy = Enemy(position=(5.0, 0.0))
    weapon = Weapon()

    weapon.fire(player, enemies=[enemy])
    ammo_after_first_shot = player.ammo
    weapon.fire(player, enemies=[enemy])  # ainda em cooldown, não deve disparar

    assert player.ammo == ammo_after_first_shot


def test_weapon_can_fire_again_after_cooldown_elapses() -> None:
    player = Player(start_position=(0.0, 0.0), start_angle=0.0)
    enemy = Enemy(position=(5.0, 0.0))
    weapon = Weapon()

    weapon.fire(player, enemies=[enemy])
    weapon.update(WEAPON_FIRE_COOLDOWN + 0.01)

    assert weapon.can_fire is True


def test_fire_is_blocked_by_wall_between_player_and_enemy() -> None:
    from iron_reaper.world.level import Level

    grid = [[1, 1, 1, 1, 1, 1, 1], [1, 0, 0, 1, 0, 0, 1], [1, 1, 1, 1, 1, 1, 1]]
    level = Level(grid)
    player = Player(start_position=(1.5, 1.5), start_angle=0.0)  # encarando leste
    enemy = Enemy(position=(5.5, 1.5))  # atrás da parede em x=3
    weapon = Weapon()

    assert weapon.fire(player, enemies=[enemy], level=level) is None
    assert enemy.health == enemy.max_health


def test_fire_hits_enemy_when_line_of_sight_is_clear() -> None:
    from iron_reaper.world.level import Level

    level = Level([[1] * 8, [1, 0, 0, 0, 0, 0, 0, 1], [1] * 8])
    player = Player(start_position=(1.5, 1.5), start_angle=0.0)
    enemy = Enemy(position=(5.5, 1.5))

    assert Weapon().fire(player, enemies=[enemy], level=level) is enemy
