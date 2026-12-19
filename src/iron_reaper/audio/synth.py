"""Síntese procedural dos efeitos sonoros (somente NumPy, sem `pygame`).

Todos os sons do jogo são gerados aqui a partir de ondas simples (senoides,
dente de serra, ruído branco) e envelopes de decaimento. Assim o repositório
continua sem arquivos binários de áudio e sem questões de licença, e a síntese
pode ser testada sem placa de som. Quem toca os sons é `audio.player`.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import Enum, auto

import numpy as np

from iron_reaper.config import AUDIO_PEAK_AMPLITUDE

_INT16_MAX: float = 32767.0
# Duração dos ataques/rampas de entrada, para evitar estalos no início do som.
_FADE_IN_SECONDS: float = 0.002

FloatArray = np.ndarray


class SoundEffect(Enum):
    """Efeitos sonoros disponíveis; cada um tem um sintetizador próprio."""

    SHOT = auto()  # disparo da arma
    HIT = auto()  # tiro que atingiu um inimigo
    ENEMY_DEATH = auto()  # inimigo destruído
    ENEMY_ALERT = auto()  # inimigo avistou o jogador
    PLAYER_HURT = auto()  # jogador levou dano
    EMPTY_CLICK = auto()  # tentativa de tiro sem munição


def _time_axis(duration: float, sample_rate: int) -> FloatArray:
    return np.arange(int(duration * sample_rate), dtype=np.float64) / sample_rate


def _decay(t: FloatArray, time_constant: float) -> FloatArray:
    """Envelope exponencial: 1 no início, caindo com a constante de tempo dada."""
    return np.exp(-t / time_constant)


def _noise(length: int, seed: int) -> FloatArray:
    """Ruído branco determinístico (mesma semente, mesmo som em todo run)."""
    return np.random.default_rng(seed).uniform(-1.0, 1.0, length)


def _sweep(t: FloatArray, start_hz: float, end_hz: float) -> FloatArray:
    """Fase de uma senoide cuja frequência desliza linearmente entre dois valores."""
    duration = float(t[-1]) if len(t) else 1.0
    frequency = start_hz + (end_hz - start_hz) * (t / max(duration, 1e-9))
    return 2.0 * np.pi * np.cumsum(frequency) / (len(t) / max(duration, 1e-9))


def _smooth(signal: FloatArray, window: int) -> FloatArray:
    """Passa-baixa simples (média móvel) para tirar a aspereza do ruído."""
    if window <= 1:
        return signal
    kernel = np.ones(window) / window
    return np.convolve(signal, kernel, mode="same")


def _shot(sample_rate: int) -> FloatArray:
    t = _time_axis(0.24, sample_rate)
    crack = _smooth(_noise(len(t), seed=1), 3) * _decay(t, 0.035)
    thump = np.sin(_sweep(t, 110.0, 45.0)) * _decay(t, 0.07)
    return np.asarray(0.75 * crack + 0.6 * thump, dtype=np.float64)


def _hit(sample_rate: int) -> FloatArray:
    t = _time_axis(0.14, sample_rate)
    # Parciais inarmônicos dão o timbre de metal batido (armadura do Steel Reaper).
    clank = sum(np.sin(2.0 * np.pi * hz * t) for hz in (820.0, 1310.0, 2150.0))
    return np.asarray(
        np.asarray(clank) * _decay(t, 0.03) / 3.0 + 0.2 * _noise(len(t), 2) * _decay(t, 0.01),
        dtype=np.float64,
    )


def _enemy_death(sample_rate: int) -> FloatArray:
    t = _time_axis(0.65, sample_rate)
    phase = _sweep(t, 220.0, 50.0)
    saw = 2.0 * ((phase / (2.0 * np.pi)) % 1.0) - 1.0
    grind = _smooth(_noise(len(t), seed=3), 6)
    return np.asarray((0.7 * saw + 0.35 * grind) * _decay(t, 0.22), dtype=np.float64)


def _enemy_alert(sample_rate: int) -> FloatArray:
    t = _time_axis(0.38, sample_rate)
    vibrato = 6.0 * np.sin(2.0 * np.pi * 14.0 * t)
    phase = _sweep(t, 95.0, 150.0) + vibrato
    growl = np.tanh(3.0 * np.sin(phase))  # senoide saturada: rosnado metálico
    swell = np.minimum(1.0, t / 0.06) * _decay(t, 0.25)
    return np.asarray(growl * swell, dtype=np.float64)


def _player_hurt(sample_rate: int) -> FloatArray:
    t = _time_axis(0.26, sample_rate)
    thud = np.sin(_sweep(t, 150.0, 80.0)) * _decay(t, 0.08)
    grit = _smooth(_noise(len(t), seed=4), 8) * _decay(t, 0.04)
    return np.asarray(0.8 * thud + 0.4 * grit, dtype=np.float64)


def _empty_click(sample_rate: int) -> FloatArray:
    t = _time_axis(0.05, sample_rate)
    tick = np.sin(2.0 * np.pi * 2400.0 * t) * _decay(t, 0.006)
    return np.asarray(tick + 0.3 * _noise(len(t), seed=5) * _decay(t, 0.003), dtype=np.float64)


_SYNTHESIZERS: dict[SoundEffect, Callable[[int], FloatArray]] = {
    SoundEffect.SHOT: _shot,
    SoundEffect.HIT: _hit,
    SoundEffect.ENEMY_DEATH: _enemy_death,
    SoundEffect.ENEMY_ALERT: _enemy_alert,
    SoundEffect.PLAYER_HURT: _player_hurt,
    SoundEffect.EMPTY_CLICK: _empty_click,
}


def synthesize(effect: SoundEffect, sample_rate: int) -> np.ndarray:
    """Gera as amostras mono (`int16`) de um efeito na taxa de amostragem pedida.

    O pico é normalizado para `AUDIO_PEAK_AMPLITUDE`, deixando margem para
    vários sons tocarem ao mesmo tempo sem saturar a saída.
    """
    signal = _SYNTHESIZERS[effect](sample_rate)
    fade_length = min(len(signal), max(1, int(_FADE_IN_SECONDS * sample_rate)))
    signal = signal.copy()
    signal[:fade_length] *= np.linspace(0.0, 1.0, fade_length)
    peak = float(np.max(np.abs(signal))) if len(signal) else 0.0
    if peak > 0.0:
        signal = signal * (AUDIO_PEAK_AMPLITUDE / peak)
    return np.asarray(np.round(signal * _INT16_MAX), dtype=np.int16)
