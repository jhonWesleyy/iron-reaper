"""Arma do motor 3D: hitscan real (raio 3D) + modelo de arma em primeira pessoa.

Diferente do motor 2.5D (que usa um cone de mira em um único plano), aqui o
tiro é um raio que sai do olho do jogador na direção `forward` 3D da câmera
(incluindo o `pitch`) e é testado contra a caixa de acerto de cada inimigo, do
chão ao topo da cabeça. Assim, acertar a cabeça, o torso ou as pernas conta, e
mirar acima da cabeça ou ao lado do corpo erra.
"""

from __future__ import annotations

import math

import numpy as np

from iron_reaper.config3d import (
    ENEMY_HITBOX_HALF_WIDTH,
    HIT_MARKER_DURATION,
    MUZZLE_FLASH_DURATION,
    PALETTE_3D,
    WEAPON_DAMAGE,
    WEAPON_FIRE_COOLDOWN,
    WEAPON_RANGE,
)
from iron_reaper.engine3d import math3d
from iron_reaper.engine3d.primitives import box_colored, cylinder_colored, translate
from iron_reaper.entities3d.enemy3d import ENEMY_TOTAL_HEIGHT, Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level

# Componentes do raio menores que isto contam como paralelos ao plano da caixa.
_PARALLEL_EPSILON: float = 1e-9

# Deslocamento do modelo da arma relativo à câmera, em espaço da câmera
# (direita, cima, frente) — posição clássica de viewmodel de FPS: levemente
# à direita e abaixo do centro da tela, e à frente da câmera ao longo do
# vetor `forward` (por isso o componente "frente" é positivo).
_VIEWMODEL_OFFSET: tuple[float, float, float] = (0.32, -0.28, 0.55)


def _build_gun_mesh_vertices() -> np.ndarray:
    """Monta a geometria local (espaço do objeto) do modelo da arma."""
    metal = PALETTE_3D.gun_metal
    grip = PALETTE_3D.gun_grip

    parts: list[np.ndarray] = []
    body = box_colored(half_extents=(0.045, 0.06, 0.16), color=metal)
    parts.append(translate(body, (0.0, 0.0, 0.0)))

    barrel = cylinder_colored(radius=0.02, height=0.22, color=metal, segments=10)
    barrel_rotated = barrel.copy()
    # Gira o cilindro (que nasce "de pé", alinhado ao eixo Y) para alinhá-lo
    # ao eixo Z, apontando para frente do jogador.
    barrel_rotated[:, [1, 2]] = barrel_rotated[:, [2, 1]]
    parts.append(translate(barrel_rotated, (0.0, 0.01, -0.28)))

    handle = box_colored(half_extents=(0.035, 0.09, 0.04), color=grip)
    parts.append(translate(handle, (0.0, -0.11, 0.08)))

    return np.vstack(parts)


GUN_LOCAL_VERTICES: np.ndarray = _build_gun_mesh_vertices()


class Weapon3D:
    """Arma hitscan com cooldown, modelo visual e efeito de disparo (muzzle flash)."""

    def __init__(self) -> None:
        self._cooldown_remaining: float = 0.0
        self._muzzle_flash_remaining: float = 0.0
        self._hit_marker_remaining: float = 0.0

    @property
    def can_fire(self) -> bool:
        return self._cooldown_remaining <= 0.0

    @property
    def is_flashing(self) -> bool:
        """Indica se o efeito visual de clarão do disparo ainda está ativo."""
        return self._muzzle_flash_remaining > 0.0

    @property
    def is_showing_hit_marker(self) -> bool:
        """Indica se a mira deve aparecer em destaque: o último tiro acertou há pouco."""
        return self._hit_marker_remaining > 0.0

    def update(self, delta_time: float) -> None:
        self._cooldown_remaining = max(0.0, self._cooldown_remaining - delta_time)
        self._muzzle_flash_remaining = max(0.0, self._muzzle_flash_remaining - delta_time)
        self._hit_marker_remaining = max(0.0, self._hit_marker_remaining - delta_time)

    def fire(
        self, player: Player3D, enemies: list[Enemy3D], level: Level | None = None
    ) -> Enemy3D | None:
        """Tenta disparar; retorna o inimigo atingido (se houver).

        Se `level` for informado, paredes entre o jogador e o alvo bloqueiam o tiro.
        """
        if not self.can_fire or player.ammo <= 0:
            return None

        self._cooldown_remaining = WEAPON_FIRE_COOLDOWN
        self._muzzle_flash_remaining = MUZZLE_FLASH_DURATION
        player.ammo -= 1

        target = self._find_target(player, enemies, level)
        if target is not None:
            target.take_damage(WEAPON_DAMAGE)
            self._hit_marker_remaining = HIT_MARKER_DURATION
        return target

    @staticmethod
    def _find_target(
        player: Player3D, enemies: list[Enemy3D], level: Level | None = None
    ) -> Enemy3D | None:
        """Encontra o inimigo mais próximo cuja caixa de acerto o raio da mira atravessa."""
        eye = player.camera.eye_world_position.astype(np.float64)
        forward = player.camera.forward.astype(np.float64)
        direction = forward / max(float(np.linalg.norm(forward)), 1e-6)

        best_target: Enemy3D | None = None
        best_distance = WEAPON_RANGE

        for enemy in enemies:
            if not enemy.is_alive:
                continue

            box_min = np.array(
                [
                    enemy.position.x - ENEMY_HITBOX_HALF_WIDTH,
                    0.0,
                    enemy.position.y - ENEMY_HITBOX_HALF_WIDTH,
                ]
            )
            box_max = np.array(
                [
                    enemy.position.x + ENEMY_HITBOX_HALF_WIDTH,
                    ENEMY_TOTAL_HEIGHT,
                    enemy.position.y + ENEMY_HITBOX_HALF_WIDTH,
                ]
            )
            distance = _ray_box_entry_distance(eye, direction, box_min, box_max)
            if distance is None or distance > best_distance:
                continue

            if level is not None:
                # Paredes entre o olho e o ponto atingido (no plano do mapa) bloqueiam.
                hit_point = eye + direction * distance
                if not level.has_line_of_sight(
                    Vector2(float(eye[0]), float(eye[2])),
                    Vector2(float(hit_point[0]), float(hit_point[2])),
                ):
                    continue

            best_target = enemy
            best_distance = distance

        return best_target

    def viewmodel_matrix(self, player: Player3D) -> math3d.Matrix4:
        """Matriz de modelo do viewmodel: sempre "colado" à câmera do jogador."""
        camera = player.camera
        right = np.cross(camera.forward, np.array([0.0, 1.0, 0.0], dtype="f4"))
        right_norm = right / max(float(np.linalg.norm(right)), 1e-6)
        up = np.cross(right_norm, camera.forward)

        dx, dy, dz = _VIEWMODEL_OFFSET
        offset = right_norm * dx + up * dy + camera.forward * dz
        position = camera.eye_world_position + offset

        # Vetores-linha (esquerda -> direita): pitch local, depois yaw, depois translacao.
        rotation = math3d.rotation_x(-camera.pitch) @ math3d.rotation_y(camera.yaw)
        translation = math3d.translation(float(position[0]), float(position[1]), float(position[2]))
        return rotation @ translation


def _ray_box_entry_distance(
    origin: np.ndarray, direction: np.ndarray, box_min: np.ndarray, box_max: np.ndarray
) -> float | None:
    """Distância ao longo do raio até entrar numa caixa alinhada aos eixos (ou None).

    Método das "fatias" (slabs): para cada eixo, calcula o intervalo do raio
    dentro das duas faces paralelas; a interseção dos três intervalos é o trecho
    dentro da caixa. Se a origem já estiver dentro, a distância é 0.
    """
    t_near = 0.0
    t_far = math.inf
    for axis in range(3):
        start = float(origin[axis])
        step = float(direction[axis])
        low, high = float(box_min[axis]), float(box_max[axis])
        if abs(step) < _PARALLEL_EPSILON:
            if start < low or start > high:
                return None  # paralelo ao eixo e fora da fatia: nunca entra
            continue
        t_low, t_high = (low - start) / step, (high - start) / step
        if t_low > t_high:
            t_low, t_high = t_high, t_low
        t_near = max(t_near, t_low)
        t_far = min(t_far, t_high)
        if t_near > t_far:
            return None
    return t_near
