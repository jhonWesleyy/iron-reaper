"""Orquestrador principal do motor 3D: loop de jogo, entrada e desenho.

Estruturalmente paralelo a `game.Game` (motor 2.5D), mas adaptado para uma
câmera livre (yaw + pitch) e para o pipeline de renderização OpenGL via
`Renderer3D` + `OverlayRenderer`.
"""

from __future__ import annotations

import math

import numpy as np
import pygame

from iron_reaper.audio.player import SoundPlayer
from iron_reaper.audio.synth import SoundEffect
from iron_reaper.config3d import (
    LIGHTING,
    MOUSE_SENSITIVITY,
    PLAYER_START_AMMO,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
)
from iron_reaper.engine3d.context import GLWindow
from iron_reaper.engine3d.renderer3d import FrameContext, Renderer3D
from iron_reaper.entities3d.enemy3d import Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.entities3d.weapon3d import Weapon3D
from iron_reaper.types import EntityState, GameMode
from iron_reaper.ui3d import hud3d
from iron_reaper.ui3d.overlay import OverlayRenderer
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import (
    LEVEL_1,
    LEVEL_1_ENEMY_SPAWNS,
    LEVEL_1_PLAYER_START,
    LEVEL_1_PLAYER_START_ANGLE,
)

_SCORE_PER_KILL: int = 100
# Botão esquerdo do mouse no pygame; dispara junto com a tecla ESPAÇO.
_LEFT_MOUSE_BUTTON: int = 1
# Estados em que um inimigo antes parado "acordou" ao ver o jogador (toca o alerta).
_ALERT_STATES: frozenset[EntityState] = frozenset({EntityState.CHASING, EntityState.ATTACKING})
# O mapa define o ângulo inicial na convenção 2D (0 = leste, +x). Na câmera 3D,
# yaw=0 olha para -Z (norte), então somamos 90 graus para olhar na mesma direção.
_PLAYER_START_YAW: float = LEVEL_1_PLAYER_START_ANGLE + math.pi / 2
_LIGHT_HEIGHT_OFFSET: float = 0.15  # a lanterna fica um pouco acima dos "olhos"


class Game3D:
    """Mantém o estado do jogo 3D e executa o loop principal."""

    def __init__(self) -> None:
        self.window: GLWindow = GLWindow()
        self.font: pygame.font.Font = pygame.font.SysFont("consolas", 22)
        self.sounds: SoundPlayer = SoundPlayer()

        self.mode: GameMode = GameMode.MENU
        self.running: bool = True

        self.level: Level = Level(LEVEL_1)
        self.renderer: Renderer3D = Renderer3D(self.window.ctx, self.level)

        # O aspect ratio vem do framebuffer real (correto em Retina/HiDPI); o
        # overlay usa coordenadas logicas, as mesmas em que o HUD e desenhado.
        draw_w, draw_h = self.window.drawable_size
        self._aspect_ratio: float = draw_w / draw_h
        self.overlay: OverlayRenderer = OverlayRenderer(
            self.window.ctx, (SCREEN_WIDTH, SCREEN_HEIGHT)
        )
        self._mouse_captured: bool | None = None

        self.player: Player3D = Player3D(LEVEL_1_PLAYER_START, _PLAYER_START_YAW)
        self.player.ammo = PLAYER_START_AMMO
        self.weapon: Weapon3D = Weapon3D()
        self.enemies: list[Enemy3D] = [Enemy3D(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]

    def run(self) -> None:
        """Executa o loop principal até que o jogador saia do jogo."""
        while self.running:
            delta_time = self.window.tick()
            self._handle_events()
            self._sync_mouse_capture()

            if self.mode is GameMode.PLAYING:
                self._update(delta_time)

            self._draw()
            self.window.swap_buffers()

        self.window.close()

    def _sync_mouse_capture(self) -> None:
        """Captura o mouse só durante o jogo; libera-o no menu, pausa e fim de jogo."""
        should_capture = self.mode is GameMode.PLAYING
        if should_capture != self._mouse_captured:
            pygame.mouse.set_visible(not should_capture)
            pygame.event.set_grab(should_capture)
            self._mouse_captured = should_capture

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self._handle_keydown(event.key)
            elif (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == _LEFT_MOUSE_BUTTON
                and self.mode is GameMode.PLAYING
            ):
                self._fire_weapon()
            elif event.type == pygame.MOUSEMOTION and self.mode is GameMode.PLAYING:
                self.player.look(
                    event.rel[0] * MOUSE_SENSITIVITY, -event.rel[1] * MOUSE_SENSITIVITY
                )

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
        self.player = Player3D(LEVEL_1_PLAYER_START, _PLAYER_START_YAW)
        self.player.ammo = PLAYER_START_AMMO
        self.weapon = Weapon3D()
        self.enemies = [Enemy3D(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]
        self.mode = GameMode.PLAYING

    def _fire_weapon(self) -> None:
        ammo_before = self.player.ammo
        target = self.weapon.fire(self.player, self.enemies, self.level)
        if self.player.ammo == ammo_before:
            # Não disparou: em cooldown (silêncio) ou sem munição ("clique" seco).
            if ammo_before == 0 and self.weapon.can_fire:
                self.sounds.play(SoundEffect.EMPTY_CLICK)
            return

        self.sounds.play(SoundEffect.SHOT)
        if target is None:
            return
        if target.is_alive:
            self.sounds.play(SoundEffect.HIT)
        else:
            self.sounds.play(SoundEffect.ENEMY_DEATH)
            self.player.score += _SCORE_PER_KILL

    def _update(self, delta_time: float) -> None:
        keys = pygame.key.get_pressed()
        forward = float(keys[pygame.K_w]) - float(keys[pygame.K_s])
        strafe = float(keys[pygame.K_d]) - float(keys[pygame.K_a])

        self.player.move(forward, strafe, delta_time, self.level)
        self.weapon.update(delta_time)

        for enemy in self.enemies:
            was_idle = enemy.state is EntityState.IDLE
            damage = enemy.update(delta_time, self.player, self.level)
            if was_idle and enemy.state in _ALERT_STATES:
                self.sounds.play(SoundEffect.ENEMY_ALERT)
            if damage > 0:
                self.player.take_damage(damage)
                self.sounds.play(SoundEffect.PLAYER_HURT)

        if not self.player.is_alive:
            self.mode = GameMode.GAME_OVER
        elif all(not enemy.is_alive for enemy in self.enemies):
            self.mode = GameMode.VICTORY

    def _draw(self) -> None:
        self.window.ctx.clear(*self._sky_color())

        view = self.player.camera.view_matrix()
        projection = self.player.camera.projection_matrix(self._aspect_ratio)
        camera_pos = self.player.camera.eye_world_position
        light_pos = camera_pos + np.array([0.0, _LIGHT_HEIGHT_OFFSET, 0.0], dtype="f4")
        frame = FrameContext(
            view=view, projection=projection, camera_pos=camera_pos, light_pos=light_pos
        )

        self.renderer.draw_level(frame)
        self.renderer.draw_enemies(self.enemies, frame)
        self.renderer.draw_weapon_viewmodel(self.weapon, self.player, frame)

        self.overlay.begin_frame()
        if self.mode in (GameMode.PLAYING, GameMode.PAUSED):
            hud3d.draw_hud(
                self.overlay,
                self.font,
                self.player,
                self.level,
                self.enemies,
                hit_marker=self.weapon.is_showing_hit_marker,
            )
        if self.mode is GameMode.MENU:
            hud3d.draw_menu_overlay(self.overlay, self.font, self._main_menu_lines())
        elif self.mode is GameMode.PAUSED:
            hud3d.draw_menu_overlay(self.overlay, self.font, ["PAUSADO", "", "ESC para continuar"])
        elif self.mode is GameMode.GAME_OVER:
            hud3d.draw_menu_overlay(
                self.overlay,
                self.font,
                [
                    "VOCÊ FOI DERROTADO",
                    f"Pontuação final: {self.player.score}",
                    "",
                    "ENTER para reiniciar",
                ],
            )
        elif self.mode is GameMode.VICTORY:
            hud3d.draw_menu_overlay(
                self.overlay,
                self.font,
                [
                    "NÍVEL CONCLUÍDO!",
                    f"Pontuação final: {self.player.score}",
                    "",
                    "ENTER para jogar novamente",
                ],
            )
        self.overlay.end_frame()

    @staticmethod
    def _main_menu_lines() -> list[str]:
        return [
            "IRON REAPER 3D",
            "",
            "WASD mover | Mouse olhar | Clique ou ESPAÇO atirar | ESC pausar",
            "",
            "Pressione ENTER para começar",
        ]

    @staticmethod
    def _sky_color() -> tuple[float, float, float, float]:
        r, g, b = LIGHTING.fog_color
        return r, g, b, 1.0
