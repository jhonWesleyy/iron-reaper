"""Teste de fumaça do pipeline OpenGL (shaders + mesh + draw).

Usa um contexto *standalone* (sem janela). É ignorado automaticamente quando a
máquina não consegue criar um contexto OpenGL 3.3 (ex.: CI sem GPU/Mesa).
"""

from __future__ import annotations

import moderngl
import numpy as np
import pytest

from iron_reaper.engine3d.renderer3d import FrameContext, Renderer3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import LEVEL_1, LEVEL_1_PLAYER_START, LEVEL_1_PLAYER_START_ANGLE


def _make_context() -> moderngl.Context:
    try:
        return moderngl.create_standalone_context(require=330)
    except Exception as error:  # qualquer falha de driver significa "sem GL"
        pytest.skip(f"Sem contexto OpenGL 3.3 disponível: {error}")


def test_renderer_draws_level_to_offscreen_framebuffer() -> None:
    ctx = _make_context()
    size = (320, 200)
    color = ctx.texture(size, 4)
    depth = ctx.depth_renderbuffer(size)
    framebuffer = ctx.framebuffer([color], depth)
    framebuffer.use()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    ctx.clear(0.0, 0.0, 0.0, 1.0)

    renderer = Renderer3D(ctx, Level(LEVEL_1))
    player = Player3D(LEVEL_1_PLAYER_START, LEVEL_1_PLAYER_START_ANGLE)
    eye = player.camera.eye_world_position
    frame = FrameContext(
        view=player.camera.view_matrix(),
        projection=player.camera.projection_matrix(size[0] / size[1]),
        camera_pos=eye,
        light_pos=eye + np.array([0.0, 0.15, 0.0], dtype="f4"),
    )
    renderer.draw_level(frame)

    pixels = np.frombuffer(framebuffer.read(components=4), dtype=np.uint8)
    # O corredor iluminado pela lanterna precisa produzir pixels não pretos.
    assert pixels.reshape(-1, 4)[:, :3].max() > 20
