"""Benchmark reproduzível do Iron Reaper, sem abrir janela.

Mede (mediana e p95, em milissegundos por chamada) os trechos que mais pesam
num frame: raycasting 2.5D, frame 2.5D completo (cena + HUD), montagem do HUD
3D na CPU, um passo da IA dos inimigos (2D e 3D) e, se a máquina tiver
contexto OpenGL 3.3, a cena 3D e o HUD 3D desenhados num framebuffer fora da
tela.

O script fica fora do pacote (`scripts/`) de propósito: nada em
`src/iron_reaper` o importa, e ele só usa a API pública das camadas, como um
cliente qualquer. A única exceção são os construtores de superfície do HUD 3D
(`_build_*`), usados para isolar o custo de CPU da montagem sem precisar de GL.

Uso:
    uv run python scripts/bench.py                      # tabela no terminal
    uv run python scripts/bench.py --json antes.json    # salva o resultado
    uv run python scripts/bench.py --compare antes.json # compara com um resultado salvo

Os cenários são determinísticos (passo fixo de 1/60 s, posições fixas no
Nível 1), então dois resultados da mesma máquina são comparáveis.
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import statistics
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from importlib.metadata import version as metadata_version
from pathlib import Path
from typing import Any

import moderngl
import numpy as np
import pygame

import iron_reaper.ui.hud as hud
import iron_reaper.ui3d.hud3d as hud3d
from iron_reaper import __version__
from iron_reaper.config import SCREEN_HEIGHT, SCREEN_WIDTH
from iron_reaper.engine.raycaster import cast_rays_for_frame
from iron_reaper.engine.renderer import render_frame
from iron_reaper.engine3d.renderer3d import FrameContext, Renderer3D
from iron_reaper.entities.enemy import Enemy
from iron_reaper.entities.player import Player
from iron_reaper.entities3d.enemy3d import Enemy3D
from iron_reaper.entities3d.player3d import Player3D
from iron_reaper.entities3d.weapon3d import Weapon3D
from iron_reaper.ui3d.overlay import OverlayRenderer
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import (
    LEVEL_1,
    LEVEL_1_ENEMY_SPAWNS,
    LEVEL_1_PLAYER_START,
    LEVEL_1_PLAYER_START_ANGLE,
)

# Passo de simulação fixo: torna a IA determinística entre execuções.
_FIXED_DELTA: float = 1.0 / 60.0
# Cada amostra de IA = 1 s de jogo (60 passos) a partir do estado inicial.
# Um passo isolado leva poucos microssegundos e fica dominado por ruído do
# relógio/SO; o lote estabiliza a mediana e o p95. O estado volta ao início a
# cada amostra (fora do tempo), então todas medem exatamente o mesmo trecho.
_AI_TICKS_PER_SAMPLE: int = 60
# Posição em que o inimigo de (3.5, 11.5) enxerga o jogador a ~3 tiles e o
# persegue; os demais continuam sem linha de visão. Exercita LOS + movimento.
_CHASE_PLAYER_POSITION: tuple[float, float] = (3.5, 8.5)
# Cenário "lost": o inimigo vê o jogador em `_CHASE_PLAYER_POSITION` por um
# passo (fora do tempo) e o jogador "some" para a posição inicial, fora da
# vista. Mede o que a IA faz depois de perder o alvo (memória/pathfinding).
_LOST_PLAYER_POSITION: tuple[float, float] = LEVEL_1_PLAYER_START
# Mesma conversão de `game3d._PLAYER_START_YAW` (ângulo 2D 0 = leste → yaw 3D).
_START_YAW: float = LEVEL_1_PLAYER_START_ANGLE + math.pi / 2
_LIGHT_HEIGHT_OFFSET: float = 0.15
_FONT_NAME: str = "consolas"
_FONT_SIZE: int = 22
_P95_INDEX: int = 94  # quantis com n=100 → índice 94 é o percentil 95


@dataclass(slots=True)
class BenchResult:
    """Estatísticas de um trecho medido (todos os tempos em milissegundos)."""

    name: str
    samples: int
    median_ms: float
    p95_ms: float
    mean_ms: float
    min_ms: float


def summarize(name: str, samples_ms: list[float]) -> BenchResult:
    """Resume as amostras; mediana e p95 são robustos a picos isolados do SO/GC."""
    if len(samples_ms) < 2:
        raise ValueError("são necessárias pelo menos 2 amostras")
    p95 = statistics.quantiles(samples_ms, n=100, method="inclusive")[_P95_INDEX]
    return BenchResult(
        name=name,
        samples=len(samples_ms),
        median_ms=statistics.median(samples_ms),
        p95_ms=p95,
        mean_ms=statistics.fmean(samples_ms),
        min_ms=min(samples_ms),
    )


def measure(
    body: Callable[[], object],
    iterations: int,
    warmup: int,
    setup: Callable[[], None] | None = None,
) -> list[float]:
    """Cronometra `body` `iterations` vezes; `setup` roda antes de cada uma, fora do tempo."""
    for _ in range(warmup):
        if setup is not None:
            setup()
        body()
    samples: list[float] = []
    for _ in range(iterations):
        if setup is not None:
            setup()
        start = time.perf_counter_ns()
        body()
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
    return samples


class _Ai2DScenario:
    """1 s de IA 2D (60 passos) para todos os inimigos do Nível 1, sempre do mesmo início."""

    def __init__(
        self,
        level: Level,
        player_position: tuple[float, float],
        hide_position: tuple[float, float] | None = None,
    ) -> None:
        self._level = level
        self._player_position = player_position
        self._hide_position = hide_position
        self._reset()

    def _reset(self) -> None:
        self.player = Player(self._player_position, LEVEL_1_PLAYER_START_ANGLE)
        self.enemies = [Enemy(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]

    def setup(self) -> None:
        self._reset()
        if self._hide_position is not None:
            self._step()
            self.player = Player(self._hide_position, LEVEL_1_PLAYER_START_ANGLE)

    def _step(self) -> None:
        for enemy in self.enemies:
            enemy.update(_FIXED_DELTA, self.player, self._level)

    def simulate(self) -> None:
        # O dano devolvido é ignorado de propósito: o jogador não morre e o
        # cenário continua idêntico entre execuções.
        for _ in range(_AI_TICKS_PER_SAMPLE):
            self._step()


class _Ai3DScenario:
    """Equivalente 3D de `_Ai2DScenario` (Enemy3D/Player3D)."""

    def __init__(
        self,
        level: Level,
        player_position: tuple[float, float],
        hide_position: tuple[float, float] | None = None,
    ) -> None:
        self._level = level
        self._player_position = player_position
        self._hide_position = hide_position
        self._reset()

    def _reset(self) -> None:
        self.player = Player3D(self._player_position, _START_YAW)
        self.enemies = [Enemy3D(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]

    def setup(self) -> None:
        self._reset()
        if self._hide_position is not None:
            self._step()
            self.player = Player3D(self._hide_position, _START_YAW)

    def _step(self) -> None:
        for enemy in self.enemies:
            enemy.update(_FIXED_DELTA, self.player, self._level)

    def simulate(self) -> None:
        for _ in range(_AI_TICKS_PER_SAMPLE):
            self._step()


def run_cpu_benchmarks(iterations: int, warmup: int) -> list[BenchResult]:
    """Mede tudo o que roda só na CPU (não precisa de display nem de GPU)."""
    pygame.font.init()
    font = pygame.font.SysFont(_FONT_NAME, _FONT_SIZE)
    level = Level(LEVEL_1)

    player = Player(LEVEL_1_PLAYER_START, LEVEL_1_PLAYER_START_ANGLE)
    enemies = [Enemy(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]
    surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    def raycast() -> None:
        for _ in cast_rays_for_frame(level, player.position, player.angle):
            pass

    def frame_2d() -> None:
        render_frame(surface, level, player, enemies)
        hud.draw_hud(surface, font, player, level, enemies)

    player3d = Player3D(LEVEL_1_PLAYER_START, _START_YAW)
    enemies3d = [Enemy3D(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]

    def hud3d_cpu() -> None:
        # Mesmo trabalho de CPU do `hud3d.draw_hud`: montar as superfícies e
        # convertê-las em bytes RGBA (o upload para a GPU fica de fora).
        bar = hud3d._build_status_bar_surface(font, player3d, enemies3d)
        minimap = hud3d._build_minimap_surface(player3d, level, enemies3d)
        pygame.image.tobytes(bar, "RGBA", False)
        pygame.image.tobytes(minimap, "RGBA", False)

    results = [
        summarize("raycast_2d", measure(raycast, iterations, warmup)),
        summarize("frame_2d (cena + HUD)", measure(frame_2d, iterations, warmup)),
        summarize("hud3d_cpu (montagem)", measure(hud3d_cpu, iterations, warmup)),
    ]

    ai_scenarios: list[tuple[str, _Ai2DScenario | _Ai3DScenario]] = [
        ("ai_2d idle (4 inimigos x 60 passos)", _Ai2DScenario(level, LEVEL_1_PLAYER_START)),
        ("ai_2d chase (4 inimigos x 60 passos)", _Ai2DScenario(level, _CHASE_PLAYER_POSITION)),
        (
            "ai_2d lost (4 inimigos x 60 passos)",
            _Ai2DScenario(level, _CHASE_PLAYER_POSITION, _LOST_PLAYER_POSITION),
        ),
        ("ai_3d idle (4 inimigos x 60 passos)", _Ai3DScenario(level, LEVEL_1_PLAYER_START)),
        ("ai_3d chase (4 inimigos x 60 passos)", _Ai3DScenario(level, _CHASE_PLAYER_POSITION)),
        (
            "ai_3d lost (4 inimigos x 60 passos)",
            _Ai3DScenario(level, _CHASE_PLAYER_POSITION, _LOST_PLAYER_POSITION),
        ),
    ]
    for name, scenario in ai_scenarios:
        samples = measure(scenario.simulate, iterations, warmup, setup=scenario.setup)
        results.append(summarize(name, samples))
    return results


def create_gl_context() -> moderngl.Context | None:
    """Tenta um contexto OpenGL 3.3 sem janela; `None` se a máquina não tiver."""
    try:
        return moderngl.create_standalone_context(require=330)
    except Exception:  # qualquer falha de driver significa "sem GL"
        return None


def run_gl_benchmarks(
    ctx: moderngl.Context, size: tuple[int, int], iterations: int, warmup: int
) -> list[BenchResult]:
    """Mede a cena 3D e o HUD 3D num framebuffer fora da tela.

    `ctx.finish()` entra no tempo para incluir o trabalho da GPU, não só o
    envio de comandos (que sozinho subestimaria o custo real).
    """
    pygame.font.init()
    font = pygame.font.SysFont(_FONT_NAME, _FONT_SIZE)
    framebuffer = ctx.framebuffer([ctx.texture(size, 4)], ctx.depth_renderbuffer(size))
    framebuffer.use()
    ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

    level = Level(LEVEL_1)
    renderer = Renderer3D(ctx, level)
    overlay = OverlayRenderer(ctx, (SCREEN_WIDTH, SCREEN_HEIGHT))
    player = Player3D(LEVEL_1_PLAYER_START, _START_YAW)
    enemies = [Enemy3D(spawn) for spawn in LEVEL_1_ENEMY_SPAWNS]
    weapon = Weapon3D()

    def scene_3d() -> None:
        ctx.clear(0.02, 0.02, 0.03, 1.0)
        eye = player.camera.eye_world_position
        frame = FrameContext(
            view=player.camera.view_matrix(),
            projection=player.camera.projection_matrix(size[0] / size[1]),
            camera_pos=eye,
            light_pos=eye + np.array([0.0, _LIGHT_HEIGHT_OFFSET, 0.0], dtype="f4"),
        )
        renderer.draw_level(frame)
        renderer.draw_enemies(enemies, frame)
        renderer.draw_weapon_viewmodel(weapon, player, frame)
        ctx.finish()

    def hud3d_gl() -> None:
        overlay.begin_frame()
        hud3d.draw_hud(overlay, font, player, level, enemies)
        overlay.end_frame()
        ctx.finish()

    label = f"{size[0]}x{size[1]}"
    return [
        summarize(f"scene_3d gl {label}", measure(scene_3d, iterations, warmup)),
        summarize(f"hud3d_gl (montagem + upload) {label}", measure(hud3d_gl, iterations, warmup)),
    ]


def _cpu_name() -> str:
    """Nome do processador; o `platform.processor()` sozinho diz só "arm"/"i386" no macOS."""
    try:
        if sys.platform == "darwin":
            return subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout.strip()
        if sys.platform.startswith("linux"):
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    return platform.processor() or "desconhecido"


def collect_metadata(ctx: moderngl.Context | None) -> dict[str, str]:
    """Dados do ambiente, para que um número nunca circule sem o contexto da medição."""
    mac_version = platform.mac_ver()[0]
    metadata = {
        "date_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "iron_reaper": __version__,
        "python": platform.python_version(),
        "os": f"macOS {mac_version}" if mac_version else platform.platform(),
        "machine": platform.machine(),
        "cpu": _cpu_name(),
        "pygame": pygame.version.ver,
        "numpy": np.__version__,
        "moderngl": metadata_version("moderngl"),
    }
    if ctx is not None:
        metadata["gl_renderer"] = str(ctx.info["GL_RENDERER"])
        metadata["gl_version"] = str(ctx.info["GL_VERSION"])
    else:
        metadata["gl_renderer"] = "sem contexto GL (cena 3D não medida)"
    return metadata


def _format_table(results: list[BenchResult], baseline: dict[str, BenchResult]) -> str:
    header = f"{'trecho':<44} {'n':>5} {'mediana':>9} {'p95':>9} {'média':>9}"
    if baseline:
        header += f" {'Δ mediana':>10} {'Δ p95':>9}"
    lines = [header, "-" * len(header)]
    for result in results:
        line = (
            f"{result.name:<44} {result.samples:>5} {result.median_ms:>8.3f}m"
            f" {result.p95_ms:>8.3f}m {result.mean_ms:>8.3f}m"
        )
        base = baseline.get(result.name)
        if base is not None:
            line += (
                f" {_relative(result.median_ms, base.median_ms):>10}"
                f" {_relative(result.p95_ms, base.p95_ms):>9}"
            )
        lines.append(line)
    lines.append("(tempos em ms por chamada; 'm' = milissegundos)")
    return "\n".join(lines)


def _relative(current: float, base: float) -> str:
    if base == 0:
        return "n/a"
    return f"{(current - base) / base * 100:+.1f}%"


def load_results(path: Path) -> tuple[dict[str, str], dict[str, BenchResult]]:
    """Lê um JSON gravado por `--json`, devolvendo (metadados, resultados por nome)."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    results = {item["name"]: BenchResult(**item) for item in data["results"]}
    return data["metadata"], results


def _parse_size(text: str) -> tuple[int, int]:
    width, height = text.lower().split("x")
    return int(width), int(height)


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada da linha de comando; devolve o código de saída."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--iterations", type=int, default=300, help="amostras por trecho")
    parser.add_argument("--warmup", type=int, default=30, help="execuções descartadas")
    parser.add_argument("--no-gl", action="store_true", help="não mede a cena 3D")
    parser.add_argument(
        "--gl-size",
        type=_parse_size,
        default=(SCREEN_WIDTH, SCREEN_HEIGHT),
        help="tamanho do framebuffer, ex.: 1024x640 ou 2048x1280 (Retina)",
    )
    parser.add_argument("--json", type=Path, help="grava o resultado neste arquivo")
    parser.add_argument("--compare", type=Path, help="compara com um JSON gravado antes")
    args = parser.parse_args(argv)

    ctx = None if args.no_gl else create_gl_context()
    results = run_cpu_benchmarks(args.iterations, args.warmup)
    if ctx is not None:
        results += run_gl_benchmarks(ctx, args.gl_size, args.iterations, args.warmup)
    metadata = collect_metadata(ctx)

    baseline: dict[str, BenchResult] = {}
    if args.compare is not None:
        base_metadata, baseline = load_results(args.compare)
        if base_metadata.get("cpu") != metadata["cpu"]:
            print("AVISO: a base foi medida em outra CPU; a comparação não é confiável.")

    for key, value in metadata.items():
        print(f"{key:>12}: {value}")
    print()
    print(_format_table(results, baseline))

    if args.json is not None:
        payload = {"metadata": metadata, "results": [asdict(result) for result in results]}
        args.json.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", "utf-8")
        print(f"\nResultado gravado em {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
