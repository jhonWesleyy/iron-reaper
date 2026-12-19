"""Testes do áudio procedural (audio.synth e audio.player)."""

from __future__ import annotations

import os

import numpy as np
import pygame
import pytest

from iron_reaper.audio.player import SoundPlayer
from iron_reaper.audio.synth import SoundEffect, synthesize
from iron_reaper.config import AUDIO_PEAK_AMPLITUDE

_RATE = 44_100


@pytest.mark.parametrize("effect", list(SoundEffect))
def test_every_effect_is_audible_int16_without_clipping(effect: SoundEffect) -> None:
    samples = synthesize(effect, _RATE)

    assert samples.dtype == np.int16
    assert samples.ndim == 1
    assert 0.03 <= len(samples) / _RATE <= 1.0  # efeitos curtos, mas audíveis
    peak = int(np.max(np.abs(samples.astype(np.int32))))
    assert peak == pytest.approx(AUDIO_PEAK_AMPLITUDE * 32767, abs=2)


def test_synthesis_is_deterministic() -> None:
    first = synthesize(SoundEffect.SHOT, _RATE)
    second = synthesize(SoundEffect.SHOT, _RATE)

    assert np.array_equal(first, second)


def test_duration_follows_the_sample_rate() -> None:
    full = synthesize(SoundEffect.ENEMY_DEATH, _RATE)
    half = synthesize(SoundEffect.ENEMY_DEATH, _RATE // 2)

    assert abs(len(full) - 2 * len(half)) <= 2


def test_effects_start_without_a_click() -> None:
    # Começar num valor alto gera estalo; a rampa de entrada garante início em zero.
    for effect in SoundEffect:
        assert synthesize(effect, _RATE)[0] == 0


def test_player_stays_silent_when_mixer_cannot_open(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_args: object, **_kwargs: object) -> None:
        raise pygame.error("sem dispositivo de áudio")

    monkeypatch.setattr(pygame.mixer, "get_init", lambda: None)
    monkeypatch.setattr(pygame.mixer, "init", fail)

    player = SoundPlayer()

    assert player.enabled is False
    player.play(SoundEffect.SHOT)  # não pode levantar erro


def test_disabled_player_is_a_no_op() -> None:
    player = SoundPlayer(enabled=False)

    assert player.enabled is False
    player.play(SoundEffect.HIT)


def test_player_loads_every_effect_with_dummy_audio_driver(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(os.environ, "SDL_AUDIODRIVER", "dummy")
    pygame.mixer.quit()
    try:
        player = SoundPlayer()
        if not player.enabled:
            pytest.skip("mixer indisponível mesmo com o driver dummy")
        for effect in SoundEffect:
            player.play(effect)
    finally:
        pygame.mixer.quit()
