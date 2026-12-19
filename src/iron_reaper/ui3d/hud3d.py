"""HUD e menus do motor 3D, desenhados como overlay 2D sobre a cena 3D.

Todo o conteúdo é desenhado primeiro em superfícies `pygame` comuns
(usando `pygame.font` e `pygame.draw`, exatamente como no motor 2.5D) e só
depois convertido em uma textura para ser exibido sobre a cena 3D via
`OverlayRenderer`. Isso permite reaproveitar toda a experiência de desenho
2D do pygame sem precisar gerar fontes/bitmaps manualmente em OpenGL.
"""

from __future__ import annotations

import pygame

from iron_reaper.config3d import PALETTE_3D, SCREEN_HEIGHT, SCREEN_WIDTH
from iron_reaper.entities3d.enemy3d import Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.ui3d.overlay import OverlayRenderer
from iron_reaper.world.level import Level

_HUD_HEIGHT: int = 70
_MINIMAP_SCALE: int = 6
_MINIMAP_MARGIN: int = 12
_HUD_DIVIDER_COLOR: tuple[int, int, int] = (115, 120, 132)
_MINIMAP_WALL_COLOR: tuple[int, int, int] = (56, 58, 66)
_CROSSHAIR_SIZE: int = 10
_CROSSHAIR_COLOR: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 0.85)
_CROSSHAIR_HIT_COLOR: tuple[float, float, float, float] = (0.95, 0.15, 0.12, 1.0)


def draw_hud(
    overlay: OverlayRenderer,
    font: pygame.font.Font,
    player: Player3D,
    level: Level,
    enemies: list[Enemy3D],
    hit_marker: bool = False,
) -> None:
    """Desenha a barra de status inferior, o minimapa e a mira.

    Com `hit_marker`, a mira fica vermelha: é o retorno visual de que o último
    tiro acertou (o som sozinho não basta, ex.: jogando sem áudio).
    """
    bar_surface = _build_status_bar_surface(font, player, enemies)
    texture = overlay.surface_to_texture(bar_surface)
    try:
        overlay.draw(texture, (0, SCREEN_HEIGHT - _HUD_HEIGHT, SCREEN_WIDTH, _HUD_HEIGHT))
    finally:
        texture.release()

    minimap_surface = _build_minimap_surface(player, level, enemies)
    minimap_texture = overlay.surface_to_texture(minimap_surface)
    try:
        x = SCREEN_WIDTH - minimap_surface.get_width() - _MINIMAP_MARGIN
        overlay.draw(minimap_texture, (x, _MINIMAP_MARGIN, *minimap_surface.get_size()))
    finally:
        minimap_texture.release()

    _draw_crosshair(overlay, hit_marker)


def draw_menu_overlay(overlay: OverlayRenderer, font: pygame.font.Font, lines: list[str]) -> None:
    """Desenha um overlay escurecido com texto centralizado (menus/game over)."""
    overlay.draw_solid_rect((0, 0, SCREEN_WIDTH, SCREEN_HEIGHT), (0.0, 0.0, 0.0, 0.72))

    text_surface = _build_centered_text_surface(font, lines)
    texture = overlay.surface_to_texture(text_surface)
    try:
        x = (SCREEN_WIDTH - text_surface.get_width()) / 2
        y = (SCREEN_HEIGHT - text_surface.get_height()) / 2
        overlay.draw(texture, (x, y, *text_surface.get_size()))
    finally:
        texture.release()


def _build_status_bar_surface(
    font: pygame.font.Font, player: Player3D, enemies: list[Enemy3D]
) -> pygame.Surface:
    surface = pygame.Surface((SCREEN_WIDTH, _HUD_HEIGHT), flags=pygame.SRCALPHA)
    surface.fill((12, 12, 14, 235))
    pygame.draw.line(surface, _HUD_DIVIDER_COLOR, (0, 0), (SCREEN_WIDTH, 0), width=2)

    health_color = PALETTE_3D.hud_warning if player.health <= 30 else PALETTE_3D.hud_text
    _blit_text(surface, font, f"VIDA: {player.health}", (24, 22), health_color)
    _blit_text(surface, font, f"MUNIÇÃO: {player.ammo}", (260, 22), PALETTE_3D.hud_text)
    _blit_text(surface, font, f"PONTOS: {player.score}", (520, 22), PALETTE_3D.hud_text)

    alive = sum(1 for enemy in enemies if enemy.is_alive)
    _blit_text(surface, font, f"INIMIGOS: {alive}", (760, 22), PALETTE_3D.hud_text)
    return surface


def _build_minimap_surface(
    player: Player3D, level: Level, enemies: list[Enemy3D]
) -> pygame.Surface:
    width = level.width * _MINIMAP_SCALE
    height = level.height * _MINIMAP_SCALE
    surface = pygame.Surface((width + 8, height + 8), flags=pygame.SRCALPHA)
    surface.fill((0, 0, 0, 150))

    for row in range(level.height):
        for col in range(level.width):
            if level.tile_at(col, row) != 0:
                rect = pygame.Rect(
                    4 + col * _MINIMAP_SCALE,
                    4 + row * _MINIMAP_SCALE,
                    _MINIMAP_SCALE,
                    _MINIMAP_SCALE,
                )
                pygame.draw.rect(surface, _MINIMAP_WALL_COLOR, rect)

    for enemy in enemies:
        if not enemy.is_alive:
            continue
        px = 4 + int(enemy.position.x * _MINIMAP_SCALE)
        py = 4 + int(enemy.position.y * _MINIMAP_SCALE)
        pygame.draw.circle(surface, (200, 30, 30), (px, py), 3)

    player_px = 4 + int(player.position.x * _MINIMAP_SCALE)
    player_py = 4 + int(player.position.y * _MINIMAP_SCALE)
    pygame.draw.circle(surface, (60, 220, 80), (player_px, player_py), 4)
    return surface


def _build_centered_text_surface(font: pygame.font.Font, lines: list[str]) -> pygame.Surface:
    rendered_lines = [font.render(line, True, PALETTE_3D.hud_text) for line in lines]
    width = max((line.get_width() for line in rendered_lines), default=1)
    line_height = font.get_height() + 12
    height = max(1, len(lines) * line_height)

    surface = pygame.Surface((width, height), flags=pygame.SRCALPHA)
    for index, rendered in enumerate(rendered_lines):
        x = (width - rendered.get_width()) // 2
        surface.blit(rendered, (x, index * line_height))
    return surface


def _blit_text(
    surface: pygame.Surface,
    font: pygame.font.Font,
    text: str,
    position: tuple[int, int],
    color: tuple[int, int, int],
) -> None:
    surface.blit(font.render(text, True, color), position)


def _draw_crosshair(overlay: OverlayRenderer, hit_marker: bool) -> None:
    """Desenha uma mira simples (cruz) no centro da tela, sem usar textura."""
    cx, cy = SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2
    color = _CROSSHAIR_HIT_COLOR if hit_marker else _CROSSHAIR_COLOR
    overlay.draw_solid_rect((cx - _CROSSHAIR_SIZE, cy - 1, _CROSSHAIR_SIZE * 2, 2), color)
    overlay.draw_solid_rect((cx - 1, cy - _CROSSHAIR_SIZE, 2, _CROSSHAIR_SIZE * 2), color)
