"""Telas de menu: início, pausa, game over e vitória."""

from __future__ import annotations

import pygame

from iron_reaper.ui.hud import draw_center_message


def draw_main_menu(surface: pygame.Surface, font: pygame.font.Font) -> None:
    """Desenha a tela inicial com instruções de controle."""
    draw_center_message(
        surface,
        font,
        [
            "IRON REAPER",
            "",
            "WASD para mover  |  Mouse/Setas para olhar  |  ESPAÇO para atirar",
            "ESC para pausar",
            "",
            "Pressione ENTER para começar",
        ],
    )


def draw_pause_menu(surface: pygame.Surface, font: pygame.font.Font) -> None:
    """Desenha a tela de pausa."""
    draw_center_message(surface, font, ["PAUSADO", "", "Pressione ESC para continuar"])


def draw_game_over(surface: pygame.Surface, font: pygame.font.Font, score: int) -> None:
    """Desenha a tela de derrota, com a pontuação final."""
    draw_center_message(
        surface,
        font,
        ["VOCÊ FOI DERROTADO", f"Pontuação final: {score}", "", "Pressione ENTER para reiniciar"],
    )


def draw_victory(surface: pygame.Surface, font: pygame.font.Font, score: int) -> None:
    """Desenha a tela de vitória, exibida quando todos os inimigos são eliminados."""
    draw_center_message(
        surface,
        font,
        [
            "NÍVEL CONCLUÍDO!",
            f"Pontuação final: {score}",
            "",
            "Pressione ENTER para jogar novamente",
        ],
    )
