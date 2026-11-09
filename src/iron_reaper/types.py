"""Tipos e estruturas de dados compartilhados pelo motor e pelas entidades.

Manter esses tipos em um único módulo evita importações circulares entre
`engine`, `entities` e `world`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum, auto


@dataclass(slots=True)
class Vector2:
    """Vetor 2D simples usado para posições e direções no mapa.

    Implementado manualmente (em vez de usar pygame.Vector2) para manter o
    motor de raycasting independente da camada de renderização e
    facilmente testável sem inicializar o pygame.
    """

    x: float
    y: float

    def __add__(self, other: Vector2) -> Vector2:
        return Vector2(self.x + other.x, self.y + other.y)

    def __sub__(self, other: Vector2) -> Vector2:
        return Vector2(self.x - other.x, self.y - other.y)

    def __mul__(self, scalar: float) -> Vector2:
        return Vector2(self.x * scalar, self.y * scalar)

    def length(self) -> float:
        """Retorna a magnitude (norma euclidiana) do vetor."""
        return math.hypot(self.x, self.y)

    def distance_to(self, other: Vector2) -> float:
        """Distância euclidiana entre este ponto e outro ponto."""
        return math.hypot(other.x - self.x, other.y - self.y)

    def as_tuple(self) -> tuple[float, float]:
        return (self.x, self.y)


class EntityState(Enum):
    """Estados possíveis de uma entidade viva (jogador ou inimigo)."""

    IDLE = auto()
    CHASING = auto()
    ATTACKING = auto()
    SEARCHING = auto()  # perdeu o jogador de vista e vai até onde o viu por último
    HURT = auto()
    DEAD = auto()


class GameMode(Enum):
    """Telas/estados de alto nível controlados pelo game loop principal."""

    MENU = auto()
    PLAYING = auto()
    PAUSED = auto()
    GAME_OVER = auto()
    VICTORY = auto()


@dataclass(slots=True)
class RayHit:
    """Resultado de uma colisão de raio contra uma parede no raycaster.

    Attributes:
        distance: Distância (corrigida do efeito "olho de peixe") até a parede.
        tile_value: Valor do tile atingido no mapa (define a textura/cor).
        side: 0 se a parede atingida é vertical (eixo X), 1 se horizontal (eixo Y).
        wall_x: Posição fracionária (0.0 a 1.0) onde o raio atingiu a parede,
            usada para mapear a coluna correta da textura.
    """

    distance: float
    tile_value: int
    side: int
    wall_x: float
