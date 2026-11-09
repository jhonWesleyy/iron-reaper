"""Ponto de entrada do jogo.

Executar com:
    uv run iron-reaper
ou:
    uv run python -m iron_reaper.main
"""

from __future__ import annotations

from iron_reaper.game import Game


def main() -> None:
    """Cria e executa a instância principal do jogo."""
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
