"""Criação da janela e do contexto OpenGL.

Usamos o `pygame` apenas para abrir a janela, capturar entrada (teclado e
mouse) e gerenciar o relógio do loop — exatamente como no motor 2.5D. Toda a
renderização, porém, é feita via `moderngl`, que se conecta ao contexto
OpenGL criado pelo `pygame` em vez de criar o seu próprio.

Suporte a HiDPI/Retina (macOS):
    Em monitores Retina o SDL2 abre a janela em tamanho logico (ex.: 1024x640)
    mas o framebuffer OpenGL real tera o dobro de pixels (ex.: 2048x1280).
    `ctx.screen.size` retorna o tamanho real do framebuffer; e esse valor que
    deve ser usado para o viewport de renderizacao e para os uniforms
    `u_screen_size` do overlay 2D.
"""

from __future__ import annotations

import moderngl
import pygame

from iron_reaper.config3d import FPS, SCREEN_HEIGHT, SCREEN_WIDTH


class GLWindow:
    """Encapsula a janela pygame e o contexto `moderngl` associado a ela.

    A configuracao de atributos do contexto e escrita para funcionar tanto
    no Linux/Windows quanto no macOS:

    - macOS so oferece (no maximo) OpenGL 4.1 e exige a flag
      `GL_CONTEXT_FORWARD_COMPATIBLE_FLAG` para conceder um contexto
      "core profile" — sem essa flag, a criacao da janela falha
      silenciosamente ou cai para um contexto antigo incompativel com os
      shaders `#version 330` usados neste projeto.
    - Multisampling (MSAA) nao e garantido em todo driver (especialmente em
      renderizadores via software, como o Mesa llvmpipe usado em CI/testes
      headless), entao a criacao cai automaticamente para sem MSAA se falhar.
    - Em monitores Retina/HiDPI, o framebuffer fisico tem mais pixels do que
      o tamanho logico da janela. A propriedade `drawable_size` expoe o
      tamanho real do framebuffer para uso no viewport e nos uniforms 2D.
    """

    def __init__(self, title: str = "Iron Reaper 3D") -> None:
        pygame.init()
        self._configure_gl_attributes()
        pygame.display.set_caption(title)
        self.surface: pygame.Surface = self._create_window_with_fallback()

        self.ctx: moderngl.Context = moderngl.create_context()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.CULL_FACE)
        self.ctx.gc_mode = "auto"

        # Tamanho real do framebuffer OpenGL — pode diferir do tamanho logico
        # da janela em monitores Retina/HiDPI (macOS). Usado apenas para o
        # aspect ratio da projecao 3D; o HUD/overlay trabalha em coordenadas
        # logicas (SCREEN_WIDTH x SCREEN_HEIGHT) e o viewport escala sozinho.
        self.drawable_size: tuple[int, int] = self.ctx.screen.size

        self.clock: pygame.time.Clock = pygame.time.Clock()

    @staticmethod
    def _configure_gl_attributes() -> None:
        """Define os atributos do contexto OpenGL antes da criacao da janela."""
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 3)
        pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 3)
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_PROFILE_MASK, pygame.GL_CONTEXT_PROFILE_CORE
        )
        # Necessario no macOS para obter um contexto "core profile" valido;
        # inofensivo em Linux/Windows.
        pygame.display.gl_set_attribute(
            pygame.GL_CONTEXT_FLAGS, pygame.GL_CONTEXT_FORWARD_COMPATIBLE_FLAG
        )
        pygame.display.gl_set_attribute(pygame.GL_DEPTH_SIZE, 24)
        pygame.display.gl_set_attribute(pygame.GL_DOUBLEBUFFER, 1)

    @staticmethod
    def _create_window_with_fallback() -> pygame.Surface:
        """Tenta abrir a janela com MSAA 4x; recua para sem MSAA se falhar."""
        try:
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
            return pygame.display.set_mode(
                (SCREEN_WIDTH, SCREEN_HEIGHT), flags=pygame.OPENGL | pygame.DOUBLEBUF
            )
        except pygame.error:
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 0)
            pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 0)
            return pygame.display.set_mode(
                (SCREEN_WIDTH, SCREEN_HEIGHT), flags=pygame.OPENGL | pygame.DOUBLEBUF
            )

    def tick(self) -> float:
        """Avanca o relogio do jogo e retorna o delta_time em segundos."""
        return self.clock.tick(FPS) / 1000.0

    def swap_buffers(self) -> None:
        """Apresenta o frame renderizado na tela (double buffering)."""
        pygame.display.flip()

    def close(self) -> None:
        """Encerra o pygame e libera a janela."""
        pygame.quit()
