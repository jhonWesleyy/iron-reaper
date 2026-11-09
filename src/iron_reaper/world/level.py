"""Representação de um nível jogável e suas operações de colisão."""

from __future__ import annotations

import math

from iron_reaper.types import Vector2

# Passo de amostragem (em tiles) da checagem de linha de visão. Paredes têm 1 tile
# de espessura, então 0.1 nunca "pula" uma parede sem detectá-la.
_LOS_STEP = 0.1


class Level:
    """Encapsula a grade (grid) de um nível e as consultas de colisão.

    A grade é a única fonte de verdade sobre onde existem paredes; tanto o
    motor de raycasting (para desenhar) quanto as entidades (para se
    moverem) consultam esta classe em vez de acessar listas cruas.
    """

    def __init__(self, grid: list[list[int]]) -> None:
        self.grid: list[list[int]] = grid
        self.height: int = len(grid)
        self.width: int = len(grid[0]) if grid else 0

    def tile_at(self, x: int, y: int) -> int:
        """Retorna o valor do tile na célula (x, y); fora do mapa conta como parede."""
        if 0 <= y < self.height and 0 <= x < self.width:
            return self.grid[y][x]
        return 1  # fora dos limites é tratado como parede sólida

    def is_wall(self, x: float, y: float) -> bool:
        """Verifica se a coordenada de mapa (contínua) cai sobre uma parede."""
        return self.tile_at(int(x), int(y)) != 0

    def has_line_of_sight(self, start: Vector2, end: Vector2) -> bool:
        """Retorna True se nenhuma parede bloqueia o segmento entre `start` e `end`.

        Amostra o segmento em passos de `_LOS_STEP` tiles. Usado pelo hitscan
        da arma para que tiros não atravessem paredes.
        """
        dx, dy = end.x - start.x, end.y - start.y
        steps = max(1, math.ceil(math.hypot(dx, dy) / _LOS_STEP))
        return all(
            not self.is_wall(start.x + dx * i / steps, start.y + dy * i / steps)
            for i in range(1, steps)
        )

    def can_move_to(self, position: Vector2, radius: float) -> bool:
        """Checa colisão de um círculo de `radius` ao redor de `position`.

        Testamos os quatro pontos cardeais ao redor do centro para evitar que
        o jogador "encoste" a quina da hitbox dentro de uma parede ao
        deslizar por um corredor estreito.
        """
        offsets = (
            (radius, 0.0),
            (-radius, 0.0),
            (0.0, radius),
            (0.0, -radius),
        )
        return all(not self.is_wall(position.x + dx, position.y + dy) for dx, dy in offsets)
