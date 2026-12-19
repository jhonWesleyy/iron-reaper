"""Configuração específica do motor 3D ("Iron Reaper 3D").

Mantida separada de `config.py` (motor 2.5D de raycasting original) para que
os dois motores evoluam de forma independente, mesmo compartilhando os
mesmos dados de mapa (`world.map_data`) e a mesma lógica de colisão
(`world.level.Level`).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# --- Janela e câmera ---------------------------------------------------

SCREEN_WIDTH: Final[int] = 1024
SCREEN_HEIGHT: Final[int] = 640
FPS: Final[int] = 60

FOV_Y_DEGREES: Final[float] = 70.0
NEAR_PLANE: Final[float] = 0.05
FAR_PLANE: Final[float] = 60.0

MOUSE_SENSITIVITY: Final[float] = 0.0022
PITCH_LIMIT_DEGREES: Final[float] = 89.0  # evita "virar de cabeça pra baixo"

# --- Geometria do mundo --------------------------------------------------

WALL_HEIGHT: Final[float] = 3.0
PLAYER_EYE_HEIGHT: Final[float] = 1.7  # altura dos "olhos" relativa ao piso (y=0)
ENEMY_HEIGHT: Final[float] = 1.9  # altura total do modelo do inimigo

# Resolução das texturas procedurais (potência de 2 para mipmaps eficientes).
TEXTURE_SIZE: Final[int] = 256

# --- Jogador -------------------------------------------------------------

PLAYER_MOVE_SPEED: Final[float] = 3.4
PLAYER_RADIUS: Final[float] = 0.25
PLAYER_MAX_HEALTH: Final[int] = 100
PLAYER_START_AMMO: Final[int] = 50

# --- Inimigos --------------------------------------------------------------

ENEMY_MOVE_SPEED: Final[float] = 1.7
ENEMY_RADIUS: Final[float] = 0.3
ENEMY_ATTACK_RANGE: Final[float] = 1.2
ENEMY_SIGHT_RANGE: Final[float] = 9.0
ENEMY_ATTACK_DAMAGE: Final[int] = 8
ENEMY_ATTACK_COOLDOWN: Final[float] = 1.0
ENEMY_MAX_HEALTH: Final[int] = 60
# Memória: depois de perder o jogador de vista, o inimigo vai até a última
# posição em que o viu e continua procurando por este tempo antes de desistir.
ENEMY_MEMORY_DURATION: Final[float] = 5.0  # segundos
# Distância (em tiles) a partir da qual um ponto do caminho conta como alcançado.
ENEMY_WAYPOINT_TOLERANCE: Final[float] = 0.05

# --- Arma -------------------------------------------------------------------

WEAPON_DAMAGE: Final[int] = 20
WEAPON_FIRE_COOLDOWN: Final[float] = 0.35
WEAPON_RANGE: Final[float] = 14.0
# Meia-largura (em tiles) da caixa de acerto do inimigo no plano XZ. A altura da
# caixa vai do chão ao topo da cabeça. Cobre torso e braços do modelo procedural.
ENEMY_HITBOX_HALF_WIDTH: Final[float] = 0.35
# Tempo em que a mira fica vermelha depois de um tiro que acertou.
HIT_MARKER_DURATION: Final[float] = 0.15
MUZZLE_FLASH_DURATION: Final[float] = 0.06

# --- Iluminação e atmosfera -------------------------------------------------


@dataclass(frozen=True, slots=True)
class LightingSettings:
    """Parâmetros do modelo de iluminação usado no shader principal.

    O jogo simula uma única fonte de luz pontual (uma lanterna/farol
    acoplada ao jogador) somada a uma pequena luz ambiente, além de neblina
    exponencial por distância para dar profundidade atmosférica às salas.
    """

    ambient: float = 0.20
    point_light_color: tuple[float, float, float] = (1.0, 0.93, 0.78)
    point_light_intensity: float = 1.6
    point_light_attenuation: float = 1.1  # quanto maior, mais rápida a queda
    fog_color: tuple[float, float, float] = (0.04, 0.035, 0.05)
    fog_density: float = 0.085


LIGHTING: Final[LightingSettings] = LightingSettings()


@dataclass(frozen=True, slots=True)
class Palette3D:
    """Cores usadas em geometria sem textura (inimigos, arma, HUD)."""

    steel_dark: tuple[float, float, float] = (0.22, 0.23, 0.26)
    steel_light: tuple[float, float, float] = (0.45, 0.47, 0.52)
    rust_accent: tuple[float, float, float] = (0.42, 0.18, 0.10)
    eye_glow: tuple[float, float, float] = (0.95, 0.12, 0.10)
    gun_metal: tuple[float, float, float] = (0.12, 0.12, 0.14)
    gun_grip: tuple[float, float, float] = (0.30, 0.22, 0.16)
    hud_text: tuple[int, int, int] = (224, 216, 206)
    hud_warning: tuple[int, int, int] = (224, 168, 32)
    health_bar_back: tuple[int, int, int] = (40, 8, 8)
    health_bar_fill: tuple[int, int, int] = (200, 30, 30)


PALETTE_3D: Final[Palette3D] = Palette3D()
