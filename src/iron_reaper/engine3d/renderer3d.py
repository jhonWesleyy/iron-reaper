"""Renderizador principal do motor 3D.

Reúne os programas de shader, as texturas procedurais e as malhas do nível,
expondo uma API de alto nível (`draw_level`, `draw_enemies`,
`draw_weapon_viewmodel`) para que `game3d.Game3D` não precise conhecer
detalhes de OpenGL.
"""

from __future__ import annotations

from dataclasses import dataclass

import moderngl
import numpy as np
from PIL import Image

from iron_reaper.config3d import LIGHTING
from iron_reaper.engine3d import math3d
from iron_reaper.engine3d.gl_utils import set_uniform, write_uniform
from iron_reaper.engine3d.mesh import Mesh
from iron_reaper.engine3d.primitives import box_colored
from iron_reaper.engine3d.shaders import (
    LIT_TEXTURED_FRAGMENT,
    LIT_TEXTURED_VERTEX,
    LIT_VERTEX_COLOR_FRAGMENT,
    LIT_VERTEX_COLOR_VERTEX,
)
from iron_reaper.engine3d.texture import (
    generate_brick_texture,
    generate_ceiling_texture,
    generate_floor_texture,
    generate_hazard_panel_texture,
    generate_metal_panel_texture,
    upload_texture,
)
from iron_reaper.entities3d.enemy3d import ENEMY_LOCAL_VERTICES, Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.entities3d.weapon3d import GUN_LOCAL_VERTICES, Weapon3D
from iron_reaper.world.level import Level
from iron_reaper.world3d.level_builder import build_level_geometry

# Associa cada `tile_value` do grid a um gerador de textura procedural.
# Qualquer valor de tile não listado aqui cai no tijolo (padrão).
_WALL_TEXTURE_GENERATORS = {
    1: generate_brick_texture,
    2: generate_metal_panel_texture,
    3: generate_hazard_panel_texture,
}

_SHININESS_BY_TILE: dict[int, float] = {
    1: 4.0,  # tijolo: praticamente difuso
    2: 48.0,  # metal: brilho especular perceptível
    3: 8.0,
}

_MUZZLE_FLASH_COLOR: tuple[float, float, float] = (1.0, 0.85, 0.35)


@dataclass(slots=True)
class FrameContext:
    """Agrupa os dados de câmera/iluminação válidos para o frame atual.

    Evita assinaturas de método longas (view + projeção + posição da câmera
    + posição da luz, repetidas em cada chamada de desenho) e garante que
    todas as passadas de um mesmo frame usem exatamente os mesmos valores.
    """

    view: math3d.Matrix4
    projection: math3d.Matrix4
    camera_pos: np.ndarray
    light_pos: np.ndarray


class Renderer3D:
    """Mantém os recursos de GPU (shaders, texturas, malhas) e desenha a cena."""

    def __init__(self, ctx: moderngl.Context, level: Level) -> None:
        self.ctx = ctx

        self.textured_program: moderngl.Program = ctx.program(
            vertex_shader=LIT_TEXTURED_VERTEX, fragment_shader=LIT_TEXTURED_FRAGMENT
        )
        self.colored_program: moderngl.Program = ctx.program(
            vertex_shader=LIT_VERTEX_COLOR_VERTEX, fragment_shader=LIT_VERTEX_COLOR_FRAGMENT
        )

        self._level_meshes, self._level_textures = self._build_level(level)
        _colored_attrs = ["in_position", "in_normal", "in_color"]
        self._enemy_mesh = Mesh(
            ctx, self.colored_program, ENEMY_LOCAL_VERTICES, "3f 3f 3f", _colored_attrs
        )
        self._gun_mesh = Mesh(
            ctx, self.colored_program, GUN_LOCAL_VERTICES, "3f 3f 3f", _colored_attrs
        )
        self._flash_mesh = Mesh(
            ctx,
            self.colored_program,
            box_colored(half_extents=(0.05, 0.05, 0.05), color=_MUZZLE_FLASH_COLOR),
            "3f 3f 3f",
            ["in_position", "in_normal", "in_color"],
        )

    def _build_level(
        self, level: Level
    ) -> tuple[dict[int | str, Mesh], dict[int | str, moderngl.Texture]]:
        """Constrói, uma única vez, as malhas e texturas de todo o nível."""
        geometry_by_material = build_level_geometry(level)
        meshes: dict[int | str, Mesh] = {}
        textures: dict[int | str, moderngl.Texture] = {}

        for material, vertices in geometry_by_material.items():
            meshes[material] = Mesh(
                self.ctx,
                self.textured_program,
                vertices,
                "3f 3f 2f",
                ["in_position", "in_normal", "in_uv"],
            )
            textures[material] = upload_texture(self.ctx, self._texture_image_for(material))

        return meshes, textures

    @staticmethod
    def _texture_image_for(material: int | str) -> Image.Image:
        if material == "floor":
            return generate_floor_texture()
        if material == "ceiling":
            return generate_ceiling_texture()
        generator = _WALL_TEXTURE_GENERATORS.get(int(material), generate_brick_texture)
        return generator()

    def draw_level(self, frame: FrameContext) -> None:
        """Desenha toda a geometria do nível (paredes, piso, teto)."""
        program = self.textured_program
        self._set_common_uniforms(program, frame)

        for material, mesh in self._level_meshes.items():
            write_uniform(program, "u_model", math3d.identity().astype("f4"))
            shininess = _SHININESS_BY_TILE.get(material if isinstance(material, int) else -1, 2.0)
            set_uniform(program, "u_shininess", shininess)
            self._level_textures[material].use(location=0)
            set_uniform(program, "u_texture", 0)
            mesh.render()

    def draw_enemies(self, enemies: list[Enemy3D], frame: FrameContext) -> None:
        """Desenha todos os inimigos vivos, reutilizando a mesma malha local."""
        program = self.colored_program
        self._set_common_uniforms(program, frame)
        set_uniform(program, "u_emissive", 0.0)

        for enemy in enemies:
            if not enemy.is_alive:
                continue
            write_uniform(program, "u_model", enemy.model_matrix().astype("f4"))
            self._enemy_mesh.render()

    def draw_weapon_viewmodel(
        self, weapon: Weapon3D, player: Player3D, frame: FrameContext
    ) -> None:
        """Desenha o modelo da arma "colado" à câmera.

        O viewmodel é posicionado diretamente em coordenadas de mundo
        derivadas da câmera, então usa a mesma `view` da cena para parecer
        firmemente acoplado à tela.
        """
        program = self.colored_program
        self._set_common_uniforms(program, frame)

        set_uniform(program, "u_emissive", 0.05)
        write_uniform(program, "u_model", weapon.viewmodel_matrix(player).astype("f4"))
        self._gun_mesh.render()

        if weapon.is_flashing:
            set_uniform(program, "u_emissive", 1.0)
            # Deslocamento aplicado no espaco do viewmodel (antes da matriz da arma).
            flash_matrix = math3d.translation(0.0, 0.01, -0.5) @ weapon.viewmodel_matrix(player)
            write_uniform(program, "u_model", flash_matrix.astype("f4"))
            self._flash_mesh.render()

    @staticmethod
    def _set_common_uniforms(program: moderngl.Program, frame: FrameContext) -> None:
        write_uniform(program, "u_view", frame.view.astype("f4"))
        write_uniform(program, "u_projection", frame.projection.astype("f4"))
        set_uniform(program, "u_camera_pos", tuple(frame.camera_pos.tolist()))
        set_uniform(program, "u_light_pos", tuple(frame.light_pos.tolist()))
        set_uniform(program, "u_light_color", LIGHTING.point_light_color)
        set_uniform(program, "u_light_intensity", LIGHTING.point_light_intensity)
        set_uniform(program, "u_light_attenuation", LIGHTING.point_light_attenuation)
        set_uniform(program, "u_ambient", LIGHTING.ambient)
        set_uniform(program, "u_fog_color", LIGHTING.fog_color)
        set_uniform(program, "u_fog_density", LIGHTING.fog_density)
