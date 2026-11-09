"""Pequenos utilitários para contornar a tipagem imprecisa de uniforms do
`moderngl`.

`moderngl.Program.__getitem__` é anotado como retornando
`Uniform | UniformBlock | Attribute | Varying`, mas sabemos, por
construção, que os nomes usados neste projeto são sempre uniforms
escalares/vetoriais (`.value`) ou matrizes (`.write`). Em vez de espalhar
comentários `# type: ignore` por todo o código de renderização, isolamos a
suposição aqui, em dois helpers pequenos e explicitamente documentados.
"""

from __future__ import annotations

from typing import Any

import moderngl


def set_uniform(program: moderngl.Program, name: str, value: Any) -> None:
    """Define o valor de um uniform escalar/vetorial (ex.: cor, float, vec3)."""
    program[name].value = value  # type: ignore[union-attr]


def write_uniform(program: moderngl.Program, name: str, data: Any) -> None:
    """Escreve dados binários (ex.: uma matriz 4x4) em um uniform."""
    program[name].write(data)  # type: ignore[union-attr]
