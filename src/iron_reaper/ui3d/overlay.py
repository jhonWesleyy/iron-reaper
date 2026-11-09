"""Renderização de overlays 2D (HUD, menus) sobre a cena 3D.

A cena 3D é desenhada normalmente em um pipeline com depth test e
iluminação. Para desenhar texto, ícones e o minimapa por cima dela, usamos
uma segunda passada: um shader simples (`SCREEN_QUAD`) que posiciona um
quad diretamente em coordenadas de pixel (sem matrizes de view/projeção) e
o texturiza com conteúdo gerado dinamicamente pelo `pygame.font`.
"""

from __future__ import annotations

import moderngl
import numpy as np
import pygame

from iron_reaper.engine3d.gl_utils import set_uniform
from iron_reaper.engine3d.shaders import SCREEN_QUAD_FRAGMENT, SCREEN_QUAD_VERTEX

# Quad unitário (0..1) reaproveitado para todo elemento desenhado em tela.
_UNIT_QUAD: np.ndarray = np.array(
    [
        # posição (x, y),  uv (u, v)
        0.0,
        0.0,
        0.0,
        0.0,
        1.0,
        0.0,
        1.0,
        0.0,
        1.0,
        1.0,
        1.0,
        1.0,
        0.0,
        0.0,
        0.0,
        0.0,
        1.0,
        1.0,
        1.0,
        1.0,
        0.0,
        1.0,
        0.0,
        1.0,
    ],
    dtype="f4",
)


class OverlayRenderer:
    """Desenha quads texturizados (texto, ícones, minimapa) em coordenadas de tela."""

    def __init__(self, ctx: moderngl.Context, screen_size: tuple[int, int]) -> None:
        self.ctx = ctx
        self.screen_size = screen_size
        self.program: moderngl.Program = ctx.program(
            vertex_shader=SCREEN_QUAD_VERTEX, fragment_shader=SCREEN_QUAD_FRAGMENT
        )
        self._vbo = ctx.buffer(_UNIT_QUAD.tobytes())
        self.vao = ctx.vertex_array(self.program, [(self._vbo, "2f 2f", "in_unit_pos", "in_uv")])
        set_uniform(self.program, "u_screen_size", screen_size)

    def surface_to_texture(self, surface: pygame.Surface) -> moderngl.Texture:
        """Converte um `pygame.Surface` (RGBA) em uma textura `moderngl` temporária.

        O chamador é responsável por liberar (`.release()`) a textura após o
        uso — normalmente, ainda dentro do mesmo frame, já que o conteúdo do
        HUD muda quadro a quadro.
        """
        raw = pygame.image.tostring(surface, "RGBA", False)
        texture = self.ctx.texture(surface.get_size(), components=4, data=raw)
        texture.filter = (moderngl.LINEAR, moderngl.LINEAR)
        return texture

    def draw(
        self,
        texture: moderngl.Texture,
        rect: tuple[float, float, float, float],
        tint: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0),
    ) -> None:
        """Desenha `texture` no retângulo `(x, y, largura, altura)`, em pixels."""
        texture.use(location=0)
        set_uniform(self.program, "u_texture", 0)
        set_uniform(self.program, "u_rect", rect)
        set_uniform(self.program, "u_tint", tint)
        self.vao.render(moderngl.TRIANGLES)

    def draw_solid_rect(
        self, rect: tuple[float, float, float, float], color: tuple[float, float, float, float]
    ) -> None:
        """Desenha um retângulo de cor sólida (ex.: fundo escurecido de menus)."""
        white_pixel = self.ctx.texture((1, 1), components=4, data=bytes([255, 255, 255, 255]))
        try:
            self.draw(white_pixel, rect, tint=color)
        finally:
            white_pixel.release()

    def begin_frame(self) -> None:
        """Prepara o estado da GPU para a passada 2D (sem profundidade/cull, com blending)."""
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA

    def end_frame(self) -> None:
        """Restaura o estado da GPU para a próxima passada 3D."""
        self.ctx.disable(moderngl.BLEND)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.CULL_FACE)
