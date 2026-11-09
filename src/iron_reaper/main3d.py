"""Ponto de entrada do motor 3D ("Iron Reaper 3D").

Executar com:
    uv run iron-reaper-3d
ou:
    uv run python -m iron_reaper.main3d
"""

from __future__ import annotations

from iron_reaper.game3d import Game3D


def main() -> None:
    """Cria e executa a instância principal do jogo 3D."""
    game = Game3D()
    game.run()


if __name__ == "__main__":
    main()
