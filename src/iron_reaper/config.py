"""Configuração global do jogo.

Centraliza todas as constantes ajustáveis (resolução, velocidades, cores,
parâmetros do motor de raycasting etc.) para que o restante do código nunca
precise usar "números mágicos" espalhados pelos arquivos.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

# --- Janela e renderização -------------------------------------------------

SCREEN_WIDTH: Final[int] = 1024
SCREEN_HEIGHT: Final[int] = 640
FPS: Final[int] = 60

# Resolução interna do raycaster (uma coluna por raio). Valores menores que
# SCREEN_WIDTH melhoram a performance, pois cada coluna é desenhada como uma
# faixa vertical escalada.
RENDER_COLUMNS: Final[int] = 320
HALF_RENDER_COLUMNS: Final[int] = RENDER_COLUMNS // 2

# Campo de visão (FOV) em radianos (~66 graus, padrão clássico de FPS 2.5D).
FOV: Final[float] = 1.152_92

MAX_RENDER_DISTANCE: Final[float] = 20.0

# --- Jogador -----------------------------------------------------------

PLAYER_MOVE_SPEED: Final[float] = 3.2  # unidades de mapa por segundo
PLAYER_ROTATE_SPEED: Final[float] = 2.4  # radianos por segundo
PLAYER_RADIUS: Final[float] = 0.25  # raio de colisão (evita atravessar paredes)
PLAYER_MAX_HEALTH: Final[int] = 100
PLAYER_START_AMMO: Final[int] = 50

# --- Inimigos ------------------------------------------------------------

ENEMY_MOVE_SPEED: Final[float] = 1.6
ENEMY_ATTACK_RANGE: Final[float] = 1.1
ENEMY_SIGHT_RANGE: Final[float] = 8.0
ENEMY_ATTACK_DAMAGE: Final[int] = 8
ENEMY_ATTACK_COOLDOWN: Final[float] = 1.0  # segundos entre ataques
ENEMY_MAX_HEALTH: Final[int] = 60
# Memória: depois de perder o jogador de vista, o inimigo vai até a última
# posição em que o viu e continua procurando por este tempo antes de desistir.
ENEMY_MEMORY_DURATION: Final[float] = 5.0  # segundos
# Distância (em tiles) a partir da qual um ponto do caminho conta como alcançado.
ENEMY_WAYPOINT_TOLERANCE: Final[float] = 0.05

# --- Armas -----------------------------------------------------------------

WEAPON_DAMAGE: Final[int] = 20
WEAPON_FIRE_COOLDOWN: Final[float] = 0.35  # segundos entre tiros
WEAPON_RANGE: Final[float] = 12.0

# --- Cores (RGB) -------------------------------------------------------


@dataclass(frozen=True, slots=True)
class Palette:
    """Paleta de cores usada na renderização e na interface."""

    sky: tuple[int, int, int] = (18, 18, 24)
    floor: tuple[int, int, int] = (40, 36, 34)
    wall_dark: tuple[int, int, int] = (90, 20, 24)
    wall_light: tuple[int, int, int] = (150, 32, 38)
    hud_background: tuple[int, int, int] = (12, 12, 14)
    hud_text: tuple[int, int, int] = (210, 200, 190)
    blood_red: tuple[int, int, int] = (168, 18, 26)
    steel: tuple[int, int, int] = (120, 124, 132)
    warning: tuple[int, int, int] = (224, 168, 32)


PALETTE: Final[Palette] = Palette()

# --- Áudio (compartilhado pelos dois motores) ------------------------------

AUDIO_SAMPLE_RATE: Final[int] = 44_100  # taxa pedida ao mixer (Hz)
AUDIO_BUFFER_SIZE: Final[int] = 512  # amostras; buffer pequeno = menos atraso no tiro
AUDIO_MASTER_VOLUME: Final[float] = 0.6  # 0.0 (mudo) a 1.0
AUDIO_PEAK_AMPLITUDE: Final[float] = 0.8  # pico de cada efeito (fração do máximo int16)
