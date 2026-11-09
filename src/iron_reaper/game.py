"""Orquestrador principal do jogo: game loop, entrada e transições de estado."""

from __future__ import annotations

import pygame

from iron_reaper.config import FPS, PLAYER_START_AMMO, SCREEN_HEIGHT, SCREEN_WIDTH
from iron_reaper.engine.renderer import render_frame
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.entities.weapon import Weapon
from iron_reaper.types import GameMode
from iron_reaper.ui import hud, menu
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import (
    LEVEL_1,
    LEVEL_1_ENEMY_SPAWNS,
    LEVEL_1_PLAYER_START,
    LEVEL_1_PLAYER_START_ANGLE,
)

_SCORE_PER_KILL: int = 100


class Game:
    """Mantém o estado de alto nível do jogo e executa o loop principal.

    A classe é deliberadamente "burra" no sentido de orquestração: ela não
    sabe *como* o raycasting funciona, nem *como* a IA dos inimigos decide
    seus movimentos — apenas chama, na ordem certa, os módulos especializados
    (engine, entities, world, ui) a cada frame.
    """

    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Iron Reaper")
        self.screen: pygame.Surface = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock: pygame.time.Clock = pygame.time.Clock()
        self.font: pygame.font.Font = pygame.font.SysFont("consolas", 22)

        self.mode: GameMode = GameMode.MENU
        self.running: bool = True

        self.level: Level = Level(LEVEL_1)
        self.player: Player = Player(LEVEL_1_PLAYER_START, LEVEL_1_PLAYER_START_ANGLE)
        self.weapon: Weapon = Weapon()
        self.enemies: list[Enemy] = [Enemy(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]

        self._mouse_captured: bool | None = None

    def run(self) -> None:
        """Executa o loop principal até que o jogador saia do jogo."""
        while self.running:
            delta_time = self.clock.tick(FPS) / 1000.0
            self._handle_events()
            self._sync_mouse_capture()

            if self.mode is GameMode.PLAYING:
                self._update(delta_time)

            self._draw()
            pygame.display.flip()

        pygame.quit()

    def _sync_mouse_capture(self) -> None:
        """Captura o mouse só durante o jogo; libera-o no menu, pausa e fim de jogo."""
        should_capture = self.mode is GameMode.PLAYING
        if should_capture != self._mouse_captured:
            pygame.mouse.set_visible(not should_capture)
            pygame.event.set_grab(should_capture)
            self._mouse_captured = should_capture

    def _handle_events(self) -> None:
        """Processa eventos de janela e teclado que não são contínuos (key-down)."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key)
            elif event.type == pygame.MOUSEMOTION and self.mode is GameMode.PLAYING:
                mouse_sensitivity = 0.0028
                self.player.rotate_by(event.rel[0] * mouse_sensitivity)

    def _handle_keydown(self, key: int) -> None:
        if key == pygame.K_ESCAPE:
            self._toggle_pause()
        elif key == pygame.K_RETURN:
            if self.mode in (GameMode.MENU, GameMode.GAME_OVER, GameMode.VICTORY):
                self._restart()
        elif key == pygame.K_SPACE and self.mode is GameMode.PLAYING:
            self._fire_weapon()

    def _toggle_pause(self) -> None:
        if self.mode is GameMode.PLAYING:
            self.mode = GameMode.PAUSED
        elif self.mode is GameMode.PAUSED:
            self.mode = GameMode.PLAYING

    def _restart(self) -> None:
        """Reinicia o estado do nível atual e volta ao modo PLAYING."""
        self.player = Player(LEVEL_1_PLAYER_START, LEVEL_1_PLAYER_START_ANGLE)
        self.weapon = Weapon()
        self.enemies = [Enemy(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]
        self.player.ammo = PLAYER_START_AMMO
        self.mode = GameMode.PLAYING

    def _fire_weapon(self) -> None:
        target = self.weapon.fire(self.player, self.enemies, self.level)
        if target is not None and not target.is_alive:
            self.player.score += _SCORE_PER_KILL

    def _update(self, delta_time: float) -> None:
        """Atualiza física/IA de todos os atores e checa condições de fim de jogo."""
        keys = pygame.key.get_pressed()
        forward = float(keys[pygame.K_w]) - float(keys[pygame.K_s])
        strafe = float(keys[pygame.K_d]) - float(keys[pygame.K_a])
        turn = float(keys[pygame.K_RIGHT]) - float(keys[pygame.K_LEFT])

        self.player.move(forward, strafe, delta_time, self.level)
        self.player.rotate(turn, delta_time)
        self.weapon.update(delta_time)

        for enemy in self.enemies:
            damage = enemy.update(delta_time, self.player, self.level)
            if damage > 0:
                self.player.take_damage(damage)

        if not self.player.is_alive:
            self.mode = GameMode.GAME_OVER
        elif all(not enemy.is_alive for enemy in self.enemies):
            self.mode = GameMode.VICTORY

    def _draw(self) -> None:
        """Desenha o frame inteiro: cena 3D, HUD e, se aplicável, overlays de menu."""
        render_frame(self.screen, self.level, self.player, self.enemies)

        if self.mode in (GameMode.PLAYING, GameMode.PAUSED):
            hud.draw_hud(self.screen, self.font, self.player, self.level, self.enemies)

        if self.mode is GameMode.MENU:
            menu.draw_main_menu(self.screen, self.font)
        elif self.mode is GameMode.PAUSED:
            menu.draw_pause_menu(self.screen, self.font)
        elif self.mode is GameMode.GAME_OVER:
            menu.draw_game_over(self.screen, self.font, self.player.score)
        elif self.mode is GameMode.VICTORY:
            menu.draw_victory(self.screen, self.font, self.player.score)
