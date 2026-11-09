"""Inimigo do motor 3D: IA de persegue, ataca e procura + malha procedural composta.

A máquina de estados (idle → perseguição → ataque → procura → morto) é
conceitualmente idêntica à do motor 2.5D (`entities.enemy.Enemy`), mas
reimplementada aqui usando as constantes de `config3d` para que os dois
motores possam ser balanceados de forma independente.
"""

from __future__ import annotations

import math

import numpy as np

from iron_reaper.config3d import (
    ENEMY_ATTACK_COOLDOWN,
    ENEMY_ATTACK_DAMAGE,
    ENEMY_ATTACK_RANGE,
    ENEMY_MAX_HEALTH,
    ENEMY_MEMORY_DURATION,
    ENEMY_MOVE_SPEED,
    ENEMY_RADIUS,
    ENEMY_SIGHT_RANGE,
    ENEMY_WAYPOINT_TOLERANCE,
    PALETTE_3D,
)
from iron_reaper.engine3d import math3d
from iron_reaper.engine3d.primitives import box_colored, cylinder_colored, translate
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.types import EntityState, Vector2
from iron_reaper.world.level import Level
from iron_reaper.world.navigation import find_path, tile_center, tile_of

# --- Geometria local do "Steel Reaper" --------------------------------------
#
# Construído inteiramente a partir de caixas e cilindros, montados em torno
# da origem (0, 0, 0) = centro da base do inimigo (altura dos "pés"). A
# malha é gerada apenas uma vez e reutilizada (via matriz de modelo) para
# desenhar todas as instâncias do inimigo no nível.

_LEG_HEIGHT = 0.7
_TORSO_HEIGHT = 0.8
_HEAD_SIZE = 0.28


def _build_enemy_mesh_vertices() -> np.ndarray:
    """Monta o array de vértices (posição, normal, cor) do inimigo, na origem."""
    steel = PALETTE_3D.steel_light
    steel_dark = PALETTE_3D.steel_dark
    eye = PALETTE_3D.eye_glow

    parts: list[np.ndarray] = []

    # Pernas (dois cilindros), pés na origem (y=0), topo em y=_LEG_HEIGHT.
    for side in (-1, 1):
        leg = cylinder_colored(
            radius=0.12, height=_LEG_HEIGHT, color=steel_dark, segments=8, include_caps=True
        )
        parts.append(translate(leg, (side * 0.18, _LEG_HEIGHT / 2, 0.0)))

    # Torso: caixa centrada acima das pernas.
    torso_center_y = _LEG_HEIGHT + _TORSO_HEIGHT / 2
    torso = box_colored(half_extents=(0.32, _TORSO_HEIGHT / 2, 0.2), color=steel)
    parts.append(translate(torso, (0.0, torso_center_y, 0.0)))

    # Braços (cilindros finos nas laterais do torso).
    arm_center_y = torso_center_y + 0.15
    for side in (-1, 1):
        arm = cylinder_colored(
            radius=0.08, height=0.65, color=steel_dark, segments=8, include_caps=True
        )
        parts.append(translate(arm, (side * 0.42, arm_center_y, 0.0)))

    # Cabeça: caixa pequena acima do torso.
    head_center_y = _LEG_HEIGHT + _TORSO_HEIGHT + _HEAD_SIZE / 2
    head = box_colored(half_extents=(_HEAD_SIZE / 2, _HEAD_SIZE / 2, _HEAD_SIZE / 2), color=steel)
    parts.append(translate(head, (0.0, head_center_y, 0.0)))

    # "Olhos" — pequenos cubos vermelhos emissivos na frente da cabeça
    # (servem tanto de detalhe visual quanto de indicador de direção).
    eye_y = head_center_y
    for side in (-1, 1):
        eye_box = box_colored(half_extents=(0.04, 0.04, 0.02), color=eye)
        parts.append(translate(eye_box, (side * 0.08, eye_y, _HEAD_SIZE / 2 + 0.01)))

    return np.vstack(parts)


# Gerado uma única vez no import do módulo: todas as instâncias de Enemy3D
# compartilham a mesma geometria local, posicionada via matriz de modelo.
ENEMY_LOCAL_VERTICES: np.ndarray = _build_enemy_mesh_vertices()
ENEMY_TOTAL_HEIGHT: float = _LEG_HEIGHT + _TORSO_HEIGHT + _HEAD_SIZE


class Enemy3D:
    """Inimigo com posição 3D, vida e uma máquina de estados de IA com memória.

    Mesmas transições de `entities.enemy.Enemy`: sem linha de visão, vai até a
    última posição em que viu o jogador (SEARCHING, pelo caminho da grade) e
    volta a IDLE após `ENEMY_MEMORY_DURATION` segundos sem revê-lo.
    """

    def __init__(self, position: tuple[float, float]) -> None:
        self.position: Vector2 = Vector2(*position)
        self.facing_yaw: float = 0.0
        self.health: int = ENEMY_MAX_HEALTH
        self.max_health: int = ENEMY_MAX_HEALTH
        self.state: EntityState = EntityState.IDLE
        self._attack_timer: float = 0.0
        self._bob_phase: float = 0.0
        # Memória do alvo (ver `Enemy`): `_search_path is None` = rota a calcular.
        self.last_seen_position: Vector2 | None = None
        self._memory_timer: float = 0.0
        self._search_path: list[Vector2] | None = None

    @property
    def is_alive(self) -> bool:
        return self.state != EntityState.DEAD

    def take_damage(self, amount: int) -> None:
        """Aplica dano ao inimigo; marca como morto quando a vida zera."""
        if not self.is_alive:
            return
        self.health = max(0, self.health - amount)
        self.state = EntityState.DEAD if self.health == 0 else EntityState.HURT

    def update(self, delta_time: float, player: Player3D, level: Level) -> int:
        """Atualiza a IA por um passo de simulação; retorna o dano causado."""
        if not self.is_alive:
            return 0

        self._bob_phase += delta_time * 6.0
        distance = self.position.distance_to(player.position)
        self._attack_timer = max(0.0, self._attack_timer - delta_time)

        # Só reage a quem enxerga (mesma regra do motor 2.5D): sem isto o inimigo
        # perseguia, atacava e até se virava para o jogador através das paredes.
        if distance > ENEMY_SIGHT_RANGE or not level.has_line_of_sight(
            self.position, player.position
        ):
            return self._search(delta_time, level)

        self._remember(player.position)
        self._face(player.position)

        if distance <= ENEMY_ATTACK_RANGE:
            self.state = EntityState.ATTACKING
            return self._try_attack()

        self.state = EntityState.CHASING
        self._chase(player, delta_time, level)
        return 0

    def _try_attack(self) -> int:
        if self._attack_timer > 0.0:
            return 0
        self._attack_timer = ENEMY_ATTACK_COOLDOWN
        return ENEMY_ATTACK_DAMAGE

    def _face(self, target: Vector2) -> None:
        """Vira o modelo para `target` (yaw 0 olha para -Z; ver convenções)."""
        delta = target - self.position
        if delta.length() > 1e-6:
            self.facing_yaw = math.atan2(delta.x, -delta.y)

    def _remember(self, position: Vector2) -> None:
        """Guarda onde o jogador está agora (cópia) e renova o tempo de procura."""
        self.last_seen_position = Vector2(position.x, position.y)
        self._memory_timer = ENEMY_MEMORY_DURATION
        self._search_path = None

    def _forget(self) -> None:
        self.last_seen_position = None
        self._memory_timer = 0.0
        self._search_path = None

    def _search(self, delta_time: float, level: Level) -> int:
        """Sem visão: segue até a última posição vista; desiste quando a memória expira."""
        if self.last_seen_position is None:
            self.state = EntityState.IDLE
            return 0

        self._memory_timer -= delta_time
        if self._memory_timer <= 0.0:
            self._forget()
            self.state = EntityState.IDLE
            return 0

        self.state = EntityState.SEARCHING
        if self._search_path is None:
            self._search_path = self._plan_route(self.last_seen_position, level)
        route = self._search_path
        while route and self.position.distance_to(route[0]) <= ENEMY_WAYPOINT_TOLERANCE:
            route.pop(0)
        if route:
            self._face(route[0])
            self._move_towards(route[0], delta_time, level)
        return 0

    def _plan_route(self, target: Vector2, level: Level) -> list[Vector2]:
        """Centros dos tiles intermediários e o alvo exato; vazio se não houver caminho."""
        tiles = find_path(level, tile_of(self.position), tile_of(target))
        if tiles is None:
            return []
        return [tile_center(tile) for tile in tiles[1:-1]] + [target]

    def _chase(self, player: Player3D, delta_time: float, level: Level) -> None:
        self._move_towards(player.position, delta_time, level)

    def _move_towards(self, target: Vector2, delta_time: float, level: Level) -> None:
        """Anda até `target` com colisão deslizante, sem passar do ponto."""
        direction = target - self.position
        length = direction.length()
        if length < 1e-6:
            return
        direction = direction * (1.0 / length)
        step = direction * min(ENEMY_MOVE_SPEED * delta_time, length)

        next_x = Vector2(self.position.x + step.x, self.position.y)
        if level.can_move_to(next_x, ENEMY_RADIUS):
            self.position.x = next_x.x

        next_y = Vector2(self.position.x, self.position.y + step.y)
        if level.can_move_to(next_y, ENEMY_RADIUS):
            self.position.y = next_y.y

    def model_matrix(self) -> math3d.Matrix4:
        """Matriz de modelo (posição + rotação + leve balanço ao andar)."""
        is_walking = self.state in (EntityState.CHASING, EntityState.SEARCHING)
        bob_offset = 0.04 * math.sin(self._bob_phase) if is_walking else 0.0
        translation = math3d.translation(self.position.x, bob_offset, self.position.y)
        rotation = math3d.rotation_y(self.facing_yaw)
        # Vetores-linha: gira em torno da origem do inimigo e depois o posiciona.
        return rotation @ translation
