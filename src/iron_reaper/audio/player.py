"""Reprodução dos efeitos sonoros com `pygame.mixer`.

Camada fina sobre `audio.synth`: sintetiza cada efeito uma única vez (na taxa
de amostragem real do mixer) e depois só toca. Se não houver dispositivo de
áudio (CI, máquina sem placa de som, driver ausente), o jogo continua mudo em
vez de falhar: `play` simplesmente não faz nada.
"""

from __future__ import annotations

import numpy as np
import pygame

from iron_reaper.audio.synth import SoundEffect, synthesize
from iron_reaper.config import AUDIO_BUFFER_SIZE, AUDIO_MASTER_VOLUME, AUDIO_SAMPLE_RATE

# Formato que a síntese produz: inteiros de 16 bits com sinal.
_SIGNED_16_BIT: int = -16


class SoundPlayer:
    """Toca efeitos sonoros procedurais; vira um objeto mudo quando não há áudio."""

    def __init__(self, enabled: bool = True) -> None:
        self._sounds: dict[SoundEffect, pygame.mixer.Sound] = {}
        if enabled:
            self._load_sounds()

    @property
    def enabled(self) -> bool:
        """True se o mixer abriu e os sons foram carregados."""
        return bool(self._sounds)

    def play(self, effect: SoundEffect) -> None:
        """Toca o efeito (sem bloquear); não faz nada se o áudio estiver indisponível."""
        sound = self._sounds.get(effect)
        if sound is not None:
            sound.play()

    def _load_sounds(self) -> None:
        mixer_format = self._open_mixer()
        if mixer_format is None:
            return
        sample_rate, size, channels = mixer_format
        if size != _SIGNED_16_BIT:
            return  # formato inesperado: melhor mudo do que chiado
        for effect in SoundEffect:
            mono = synthesize(effect, sample_rate)
            # O mixer espera amostras intercaladas por canal (L, R, L, R...).
            frames = np.repeat(mono[:, np.newaxis], channels, axis=1)
            sound = pygame.mixer.Sound(buffer=np.ascontiguousarray(frames).tobytes())
            sound.set_volume(AUDIO_MASTER_VOLUME)
            self._sounds[effect] = sound

    @staticmethod
    def _open_mixer() -> tuple[int, int, int] | None:
        """Abre o mixer (se ainda não estiver aberto) e retorna o formato real dele."""
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(
                    frequency=AUDIO_SAMPLE_RATE,
                    size=_SIGNED_16_BIT,
                    channels=2,
                    buffer=AUDIO_BUFFER_SIZE,
                )
            mixer_format: tuple[int, int, int] | None = pygame.mixer.get_init()
        except pygame.error:
            return None
        return mixer_format
