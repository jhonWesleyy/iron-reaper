"""Dados estáticos dos níveis (mapas em grade no estilo Wolfenstein/Doom).

Cada nível é uma matriz de inteiros: 0 representa espaço livre e qualquer
valor >= 1 representa uma parede sólida (o valor numérico seleciona qual
cor/textura usar na renderização). Manter os mapas como dados simples
(listas de listas) facilita criar novos níveis sem tocar no motor.
"""

from __future__ import annotations

# Nível 1 — "Corredores de Ferro": labirinto introdutório com uma sala
# central e corredores ao redor.
LEVEL_1: list[list[int]] = [
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 0, 2, 2, 2, 0, 1, 1, 1, 1, 0, 2, 2, 2, 0, 1],
    [1, 0, 2, 0, 2, 0, 1, 0, 0, 1, 0, 2, 0, 2, 0, 1],
    [1, 0, 2, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 2, 0, 1],
    [1, 0, 2, 2, 2, 0, 1, 0, 0, 1, 0, 2, 2, 2, 0, 1],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1],
    [1, 1, 1, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 0, 3, 0, 1, 1, 0, 1, 1, 0, 1, 1, 0, 3, 0, 1],
    [1, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 1],
    [1, 1, 0, 0, 1, 0, 1, 1, 1, 1, 0, 1, 0, 0, 1, 1],
    [1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1, 1, 0, 1],
    [1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1],
]

# Posição inicial do jogador no Nível 1 (coordenadas de mapa, célula 4,4).
LEVEL_1_PLAYER_START: tuple[float, float] = (4.5, 4.5)
LEVEL_1_PLAYER_START_ANGLE: float = 0.0

# Posições iniciais dos inimigos no Nível 1.
LEVEL_1_ENEMY_SPAWNS: list[tuple[float, float]] = [
    (11.5, 4.5),
    (3.5, 11.5),
    (12.5, 11.5),
    (7.5, 7.5),
]
