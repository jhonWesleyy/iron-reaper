"""Testes da arma do motor 3D (entities3d.weapon3d)."""

from __future__ import annotations

import math

import numpy as np

from iron_reaper.config3d import WEAPON_FIRE_COOLDOWN
from iron_reaper.entities3d.enemy3d import ENEMY_TOTAL_HEIGHT, Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.entities3d.weapon3d import Weapon3D


def _aim_at_enemy_center(player: Player3D, enemy: Enemy3D) -> None:
    """Ajusta o pitch da câmera para apontar para o centro do inimigo.

    Com a caixa de acerto (0.4.0) a mira nivelada também acerta; os testes que
    usam este helper mantêm a mira no centro para isolar o que testam (parede,
    alcance) de detalhes da altura.
    """
    eye = player.camera.eye_world_position
    target_center = np.array(
        [enemy.position.x, ENEMY_TOTAL_HEIGHT * 0.5, enemy.position.y], dtype="f4"
    )
    to_target = target_center - eye
    horizontal_distance = math.hypot(float(to_target[0]), float(to_target[2]))
    player.camera.pitch = math.atan2(float(to_target[1]), horizontal_distance)


def test_fire_consumes_ammo() -> None:
    player = Player3D(start_position=(0.0, 0.0))
    player.ammo = 10
    weapon = Weapon3D()

    weapon.fire(player, enemies=[])

    assert player.ammo == 9


def test_fire_without_ammo_does_nothing() -> None:
    player = Player3D(start_position=(0.0, 0.0))
    player.ammo = 0
    weapon = Weapon3D()

    assert weapon.fire(player, enemies=[]) is None


def test_fire_hits_enemy_directly_ahead() -> None:
    player = Player3D(start_position=(0.0, 0.0), start_yaw=0.0)
    player.ammo = 5
    # yaw=0 -> forward = (0, 0, -1); o inimigo precisa estar nessa direção.
    # position.y do Enemy3D mapeia para o eixo Z do mundo, então um inimigo
    # "na frente" do jogador em yaw=0 deve ter y menor que o do jogador.
    enemy = Enemy3D(position=(0.0, -5.0))
    weapon = Weapon3D()
    _aim_at_enemy_center(player, enemy)

    target = weapon.fire(player, enemies=[enemy])

    assert target is enemy
    assert enemy.health < enemy.max_health


def test_fire_misses_enemy_outside_aim_cone() -> None:
    player = Player3D(start_position=(0.0, 0.0), start_yaw=0.0)
    player.ammo = 5
    enemy = Enemy3D(position=(5.0, 0.0))  # ao lado, fora do cone de mira
    weapon = Weapon3D()

    target = weapon.fire(player, enemies=[enemy])

    assert target is None
    assert enemy.health == enemy.max_health


def test_weapon_respects_fire_cooldown() -> None:
    player = Player3D(start_position=(0.0, 0.0), start_yaw=0.0)
    player.ammo = 5
    enemy = Enemy3D(position=(0.0, -5.0))
    weapon = Weapon3D()

    weapon.fire(player, enemies=[enemy])
    ammo_after_first_shot = player.ammo
    weapon.fire(player, enemies=[enemy])  # ainda em cooldown

    assert player.ammo == ammo_after_first_shot


def test_weapon_can_fire_again_after_cooldown_elapses() -> None:
    weapon = Weapon3D()
    player = Player3D(start_position=(0.0, 0.0))
    player.ammo = 5

    weapon.fire(player, enemies=[])
    weapon.update(WEAPON_FIRE_COOLDOWN + 0.01)

    assert weapon.can_fire is True


def test_muzzle_flash_expires_after_duration() -> None:
    weapon = Weapon3D()
    player = Player3D(start_position=(0.0, 0.0))
    player.ammo = 5

    weapon.fire(player, enemies=[])
    assert weapon.is_flashing is True

    weapon.update(1.0)  # bem mais que MUZZLE_FLASH_DURATION
    assert weapon.is_flashing is False


def test_fire_is_blocked_by_wall_between_player_and_enemy() -> None:
    from iron_reaper.world.level import Level

    grid = [
        [1, 1, 1, 1, 1],
        [1, 0, 0, 0, 1],
        [1, 1, 1, 1, 1],  # parede entre os dois
        [1, 0, 0, 0, 1],
        [1, 1, 1, 1, 1],
    ]
    level = Level(grid)
    player = Player3D(start_position=(2.5, 3.5), start_yaw=0.0)  # olha para -Z
    player.ammo = 5
    enemy = Enemy3D(position=(2.5, 1.5))
    _aim_at_enemy_center(player, enemy)

    # Sem o nível o tiro atravessaria; com o nível a parede o bloqueia.
    assert Weapon3D().fire(player, enemies=[enemy], level=level) is None
    assert enemy.health == enemy.max_health


def test_fire_hits_through_open_space_with_level() -> None:
    from iron_reaper.world.level import Level

    level = Level([[1] * 5, [1, 0, 0, 0, 1], [1, 0, 0, 0, 1], [1, 0, 0, 0, 1], [1] * 5])
    player = Player3D(start_position=(2.5, 3.5), start_yaw=0.0)
    player.ammo = 5
    enemy = Enemy3D(position=(2.5, 1.5))
    _aim_at_enemy_center(player, enemy)

    assert Weapon3D().fire(player, enemies=[enemy], level=level) is enemy


def _player_looking_east(position: tuple[float, float]) -> Player3D:
    """Jogador olhando para +X (yaw = π/2) com a câmera nivelada (pitch 0)."""
    player = Player3D(start_position=position, start_yaw=math.pi / 2)
    player.ammo = 5
    return player


def test_fire_hits_enemy_when_aiming_level_at_head_height() -> None:
    # Regressão: com mira nivelada (o natural), o tiro errava qualquer inimigo a
    # menos de ~12 tiles, porque só valia um cone de 4° em torno da cintura.
    player = _player_looking_east((2.5, 10.0))
    enemy = Enemy3D(position=(5.5, 10.0))  # 3 tiles à frente

    assert Weapon3D().fire(player, enemies=[enemy]) is enemy


def test_fire_hits_enemy_legs_at_close_range() -> None:
    # Regressão: mirar nas pernas de perto (fora do cone em torno do centro) errava.
    player = _player_looking_east((2.5, 10.0))
    enemy = Enemy3D(position=(4.5, 10.0))
    eye_height = float(player.camera.eye_world_position[1])
    player.camera.pitch = math.atan2(0.3 - eye_height, 2.0)  # mira a 0,3 do chão

    assert Weapon3D().fire(player, enemies=[enemy]) is enemy


def test_fire_misses_when_aiming_above_enemy_head() -> None:
    player = _player_looking_east((2.5, 10.0))
    enemy = Enemy3D(position=(5.5, 10.0))
    eye_height = float(player.camera.eye_world_position[1])
    player.camera.pitch = math.atan2(ENEMY_TOTAL_HEIGHT + 0.4 - eye_height, 3.0)

    assert Weapon3D().fire(player, enemies=[enemy]) is None


def test_fire_misses_when_aiming_beside_enemy() -> None:
    player = _player_looking_east((2.5, 10.0))
    enemy = Enemy3D(position=(5.5, 11.2))  # 1,2 tile para o lado, mira reta

    assert Weapon3D().fire(player, enemies=[enemy]) is None


def test_fire_hits_nearest_of_two_aligned_enemies() -> None:
    player = _player_looking_east((2.5, 10.0))
    far = Enemy3D(position=(8.5, 10.0))
    near = Enemy3D(position=(5.5, 10.0))

    assert Weapon3D().fire(player, enemies=[far, near]) is near


def test_hit_marker_shows_only_after_a_hit_and_expires() -> None:
    player = _player_looking_east((2.5, 10.0))
    weapon = Weapon3D()

    weapon.fire(player, enemies=[])  # tiro no vazio
    assert weapon.is_showing_hit_marker is False

    weapon.update(1.0)
    weapon.fire(player, enemies=[Enemy3D(position=(5.5, 10.0))])
    assert weapon.is_showing_hit_marker is True

    weapon.update(1.0)
    assert weapon.is_showing_hit_marker is False
