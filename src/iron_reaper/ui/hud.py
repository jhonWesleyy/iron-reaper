"""HUD (Heads-Up Display): vida, munição, pontuação e minimapa."""

from __future__ import annotations

import pygame

from iron_reaper.config import PALETTE, SCREEN_HEIGHT, SCREEN_WIDTH
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.world.level import Level

_HUD_HEIGHT: int = 70
_MINIMAP_SCALE: int = 6
_MINIMAP_MARGIN: int = 12


def draw_hud(
    surface: pygame.Surface,
    font: pygame.font.Font,
    player: Player,
    level: Level,
    enemies: list[Enemy],
) -> None:
    """Desenha a barra inferior de status e o minimapa no canto superior direito."""
    bar_rect = pygame.Rect(0, SCREEN_HEIGHT - _HUD_HEIGHT, SCREEN_WIDTH, _HUD_HEIGHT)
    pygame.draw.rect(surface, PALETTE.hud_background, bar_rect)
    pygame.draw.line(
        surface, PALETTE.steel, (0, bar_rect.top), (SCREEN_WIDTH, bar_rect.top), width=2
    )

    health_color = PALETTE.warning if player.health <= 30 else PALETTE.hud_text
    _draw_text(surface, font, f"VIDA: {player.health}", (24, bar_rect.top + 22), health_color)
    _draw_text(surface, font, f"MUNIÇÃO: {player.ammo}", (260, bar_rect.top + 22))
    _draw_text(surface, font, f"PONTOS: {player.score}", (520, bar_rect.top + 22))

    alive_enemies = sum(1 for enemy in enemies if enemy.is_alive)
    _draw_text(surface, font, f"INIMIGOS: {alive_enemies}", (760, bar_rect.top + 22))

    _draw_minimap(surface, player, level, enemies)


def draw_center_message(surface: pygame.Surface, font: pygame.font.Font, lines: list[str]) -> None:
    """Desenha um conjunto de linhas de texto centralizadas (menus/game over)."""
    overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), flags=pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 190))
    surface.blit(overlay, (0, 0))

    total_height = len(lines) * (font.get_height() + 12)
    start_y = (SCREEN_HEIGHT - total_height) // 2

    for index, line in enumerate(lines):
        rendered = font.render(line, True, PALETTE.hud_text)
        x = (SCREEN_WIDTH - rendered.get_width()) // 2
        y = start_y + index * (font.get_height() + 12)
        surface.blit(rendered, (x, y))


def _draw_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    position: tuple[int, int],
    color: tuple[int, int, int] | None = None,
) -> None:
    rendered = font.render(text, True, color or PALETTE.hud_text)
    surface.blit(rendered, position)


def _draw_minimap(
    surface: pygame.Surface, player: Player, level: Level, enemies: list[Enemy]
) -> None:
    """Desenha um pequeno mapa de topo mostrando paredes, jogador e inimigos."""
    map_pixel_width = level.width * _MINIMAP_SCALE
    map_pixel_height = level.height * _MINIMAP_SCALE
    origin_x = SCREEN_WIDTH - map_pixel_width - _MINIMAP_MARGIN
    origin_y = _MINIMAP_MARGIN

    background_rect = pygame.Rect(
        origin_x - 4, origin_y - 4, map_pixel_width + 8, map_pixel_height + 8
    )
    pygame.draw.rect(surface, (0, 0, 0, 160), background_rect)

    for y in range(level.height):
        for x in range(level.width):
            if level.tile_at(x, y) != 0:
                rect = pygame.Rect(
                    origin_x + x * _MINIMAP_SCALE,
                    origin_y + y * _MINIMAP_SCALE,
                    _MINIMAP_SCALE,
                    _MINIMAP_SCALE,
                )
                pygame.draw.rect(surface, PALETTE.steel, rect)

    for enemy in enemies:
        if not enemy.is_alive:
            continue
        px = origin_x + int(enemy.position.x * _MINIMAP_SCALE)
        py = origin_y + int(enemy.position.y * _MINIMAP_SCALE)
        pygame.draw.circle(surface, PALETTE.blood_red, (px, py), 3)

    player_px = origin_x + int(player.position.x * _MINIMAP_SCALE)
    player_py = origin_y + int(player.position.y * _MINIMAP_SCALE)
    pygame.draw.circle(surface, (60, 220, 80), (player_px, player_py), 4)
