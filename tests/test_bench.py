"""Testes do script de benchmark (scripts/bench.py).

O script fica fora do pacote, então é carregado pelo caminho do arquivo. Os
testes garantem que as estatísticas estão certas e que o benchmark de CPU
continua rodando sem janela, para ele não "apodrecer" sem ninguém notar.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest

from iron_reaper.types import EntityState
from iron_reaper.world.level import Level
from iron_reaper.world.map_data import LEVEL_1

_BENCH_PATH = Path(__file__).resolve().parents[1] / "scripts" / "bench.py"


@pytest.fixture(scope="module")
def bench() -> ModuleType:
    spec = importlib.util.spec_from_file_location("iron_reaper_bench", _BENCH_PATH)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # O registro em sys.modules é exigido pelas dataclasses do módulo carregado.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_package_does_not_import_bench_script() -> None:
    package_dir = _BENCH_PATH.parents[1] / "src" / "iron_reaper"
    for source in package_dir.rglob("*.py"):
        assert "bench" not in source.read_text(encoding="utf-8"), source


def test_summarize_reports_median_and_p95(bench: ModuleType) -> None:
    samples = [float(value) for value in range(1, 101)]  # 1..100 ms
    result = bench.summarize("serie", samples)
    assert result.samples == 100
    assert result.median_ms == pytest.approx(50.5)
    assert result.p95_ms == pytest.approx(95.05)
    assert result.min_ms == pytest.approx(1.0)


def test_summarize_rejects_too_few_samples(bench: ModuleType) -> None:
    with pytest.raises(ValueError):
        bench.summarize("vazio", [1.0])


def test_chase_scenario_really_exercises_chasing(bench: ModuleType) -> None:
    # Se o mapa mudar e o cenário deixar de perseguir, o benchmark de IA
    # passaria a medir outra coisa sem aviso.
    for scenario_class in (bench._Ai2DScenario, bench._Ai3DScenario):
        scenario = scenario_class(Level(LEVEL_1), bench._CHASE_PLAYER_POSITION)
        scenario.setup()
        scenario.simulate()
        states = [enemy.state for enemy in scenario.enemies]
        assert EntityState.CHASING in states


def test_lost_scenario_really_exercises_searching(bench: ModuleType) -> None:
    # O cenário "lost" mede a memória/pathfinding: o inimigo que viu o jogador
    # precisa estar procurando, não parado em IDLE.
    for scenario_class in (bench._Ai2DScenario, bench._Ai3DScenario):
        scenario = scenario_class(
            Level(LEVEL_1), bench._CHASE_PLAYER_POSITION, bench._LOST_PLAYER_POSITION
        )
        scenario.setup()
        scenario.simulate()
        states = [enemy.state for enemy in scenario.enemies]
        assert EntityState.SEARCHING in states


def test_cpu_benchmark_runs_headless_and_round_trips_json(
    bench: ModuleType, tmp_path: Path
) -> None:
    output = tmp_path / "resultado.json"
    assert bench.main(["--iterations", "3", "--warmup", "0", "--no-gl", "--json", str(output)]) == 0

    metadata, results = bench.load_results(output)
    assert metadata["iron_reaper"]
    expected = {"raycast_2d", "frame_2d (cena + HUD)", "ai_2d chase (4 inimigos x 60 passos)"}
    assert expected <= results.keys()
    assert all(result.median_ms >= 0 for result in results.values())
    # Comparar com o próprio arquivo precisa funcionar (Δ = base ou n/a).
    assert (
        bench.main(["--iterations", "3", "--warmup", "0", "--no-gl", "--compare", str(output)]) == 0
    )
    assert json.loads(output.read_text(encoding="utf-8"))["results"]
