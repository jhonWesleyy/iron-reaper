"""Renderizador: traduz os resultados do raycaster em pixels na tela.

Mantemos a lógica de "o que desenhar" (este módulo) separada de "onde estão
as paredes" (engine.raycaster + world.level), o que permite testar o
raycaster isoladamente, sem precisar inicializar uma janela do pygame.
"""

from __future__ import annotations

import math

import pygame

from iron_reaper.config import (
    MAX_RENDER_DISTANCE,
    PALETTE,
    RENDER_COLUMNS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from iron_reaper.engine.raycaster import cast_rays_for_frame
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.types import Vector2
from iron_reaper.world.level import Level

# Largura de cada coluna desenhada na tela (escalada a partir da resolução
# interna do raycaster para a resolução real da janela).
_COLUMN_WIDTH: float = SCREEN_WIDTH / RENDER_COLUMNS


def _shade_color(color: tuple[int, int, int], distance: float) -> tuple[int, int, int]:
    """Escurece uma cor com base na distância, simulando atenuação de luz."""
    falloff = max(0.25, 1.0 - (distance / MAX_RENDER_DISTANCE))
    return (
        int(color[0] * falloff),
        int(color[1] * falloff),
        int(color[2] * falloff),
    )


def render_frame(
    surface: pygame.Surface, level: Level, player: Player, enemies: list[Enemy]
) -> list[float]:
    """Desenha um frame completo: céu, piso, paredes e inimigos (sprites).

    Returns:
        O z-buffer (lista de distâncias por coluna), reutilizado para
        decidir se um inimigo está oculto detrás de uma parede.
    """
    surface.fill(PALETTE.sky, rect=pygame.Rect(0, 0, SCREEN_WIDTH, SCREEN_HEIGHT // 2))
    surface.fill(
        PALETTE.floor,
        rect=pygame.Rect(0, SCREEN_HEIGHT // 2, SCREEN_WIDTH, SCREEN_HEIGHT // 2),
    )

    z_buffer: list[float] = [MAX_RENDER_DISTANCE] * RENDER_COLUMNS

    for column, hit in cast_rays_for_frame(level, player.position, player.angle):
        z_buffer[column] = hit.distance

        wall_height = min(SCREEN_HEIGHT, int(SCREEN_HEIGHT / hit.distance))
        draw_x = int(column * _COLUMN_WIDTH)
        draw_y = (SCREEN_HEIGHT - wall_height) // 2

        base_color = PALETTE.wall_light if hit.side == 0 else PALETTE.wall_dark
        color = _shade_color(base_color, hit.distance)

        pygame.draw.rect(
            surface,
            color,
            pygame.Rect(draw_x, draw_y, math.ceil(_COLUMN_WIDTH), wall_height),
        )

    _render_enemies(surface, player, enemies, z_buffer)
    return z_buffer


def _render_enemies(
    surface: pygame.Surface,
    player: Player,
    enemies: list[Enemy],
    z_buffer: list[float],
) -> None:
    """Desenha inimigos como sprites "billboard" (sempre de frente p/ câmera).

    Esta é a técnica clássica de motores 2.5D: o inimigo não é um modelo 3D,
    é um retângulo colorido cujo tamanho/posição na tela é calculado a
    partir do ângulo e da distância relativos ao jogador.
    """
    from iron_reaper.config import FOV, HALF_RENDER_COLUMNS

    for enemy in enemies:
        if not enemy.is_alive:
            continue

        delta = enemy.position - player.position
        distance = delta.length()
        if distance < 0.05 or distance > MAX_RENDER_DISTANCE:
            continue

        angle_to_enemy = math.atan2(delta.y, delta.x) - player.angle
        # Normaliza o ângulo para o intervalo [-pi, pi].
        angle_to_enemy = (angle_to_enemy + math.pi) % (2 * math.pi) - math.pi

        if abs(angle_to_enemy) > FOV / 2 + 0.2:
            continue  # fora do campo de visão, não precisa desenhar

        column = int(HALF_RENDER_COLUMNS + (angle_to_enemy / FOV) * RENDER_COLUMNS)
        if not (0 <= column < RENDER_COLUMNS) or distance > z_buffer[column]:
            continue  # está atrás de uma parede

        sprite_height = min(SCREEN_HEIGHT, int(SCREEN_HEIGHT / distance))
        sprite_width = sprite_height // 2
        screen_x = int(column * _COLUMN_WIDTH - sprite_width / 2)
        screen_y = (SCREEN_HEIGHT - sprite_height) // 2

        color = _shade_color(enemy.color, distance)
        pygame.draw.rect(
            surface,
            color,
            pygame.Rect(screen_x, screen_y, sprite_width, sprite_height),
        )

        _draw_health_bar(surface, enemy, screen_x, screen_y, sprite_width)


def _draw_health_bar(surface: pygame.Surface, enemy: Enemy, x: int, y: int, width: int) -> None:
    """Desenha uma pequena barra de vida acima do sprite do inimigo."""
    if enemy.health >= enemy.max_health:
        return  # só mostra a barra se o inimigo já tomou dano
    ratio = max(0.0, enemy.health / enemy.max_health)
    bar_y = max(0, y - 8)
    pygame.draw.rect(surface, (40, 0, 0), pygame.Rect(x, bar_y, width, 5))
    pygame.draw.rect(surface, (200, 30, 30), pygame.Rect(x, bar_y, int(width * ratio), 5))


def world_to_minimap(position: Vector2, scale: int, origin_px: tuple[int, int]) -> tuple[int, int]:
    """Converte coordenadas de mapa em coordenadas de pixel no minimapa do HUD."""
    ox, oy = origin_px
    return int(ox + position.x * scale), int(oy + position.y * scale)
