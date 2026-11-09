"""Wrapper genérico de malha (VBO + VAO) sobre `moderngl`.

Centraliza a criação de buffers de vértice para que `primitives.py` e
`world3d/level_builder.py` não precisem repetir a lógica de upload de dados
para a GPU.
"""

from __future__ import annotations

import moderngl
import numpy as np


class Mesh:
    """Uma malha estática: um VBO de vértices entrelaçados + um VAO.

    Os dados de vértice já devem vir entrelaçados (ex.: posição, normal, uv
    intercalados por vértice) e o `vertex_format` (string no formato do
    moderngl, ex. `"3f 3f 2f"`) deve corresponder exatamente ao layout dos
    dados e à lista de atributos do shader.
    """

    def __init__(
        self,
        ctx: moderngl.Context,
        program: moderngl.Program,
        vertices: np.ndarray,
        vertex_format: str,
        attribute_names: list[str],
    ) -> None:
        self.vertex_count: int = vertices.shape[0]
        self._vbo: moderngl.Buffer = ctx.buffer(vertices.astype("f4").tobytes())
        self.vao: moderngl.VertexArray = ctx.vertex_array(
            program, [(self._vbo, vertex_format, *attribute_names)]
        )

    def render(self, mode: int = moderngl.TRIANGLES) -> None:
        """Desenha a malha usando o modo de primitiva especificado."""
        self.vao.render(mode)

    def release(self) -> None:
        """Libera os recursos de GPU associados a esta malha."""
        self.vao.release()
        self._vbo.release()
