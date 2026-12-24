"""Motor de AlignAtt (SimulStreaming). Pensado para GPU: en una CPU modesta se va atrasando.

Este módulo importa PyTorch, así que solo se carga si el mecanismo elegido es AlignAtt.
"""

import gc
import logging

import numpy as np
import torch
from whisperlivekit.simul_whisper import SimulStreamingASR
from whisperlivekit.simul_whisper.backend import SimulStreamingOnlineProcessor

from src.whisper.client import SAMPLE_RATE, WhisperWord, resolve_model
from src.whisper.config import WhisperConfig

logger = logging.getLogger(__name__)

WARMUP_SECONDS = 2.0
# Carga el modelo dos veces: el encoder en CTranslate2 y el decoder en PyTorch. Medido: "turbo" no
# cabe en una GPU de 4 GB.
MEMORY_FACTOR = 2.0


class SimulStreamingSession:
    """AlignAtt: cada palabra se escribe una sola vez y no se rehace.

    En cada pasada Whisper continúa el texto ya escrito y se detiene cuando la palabra que va a
    escribir cae al final del audio (podría venir cortada): esa espera a la pasada siguiente.
    """

    def __init__(self, asr: SimulStreamingASR) -> None:
        self._processor = SimulStreamingOnlineProcessor(asr)
        self._inserted_seconds = 0.0

    def insert_audio(self, audio: np.ndarray) -> None:
        self._inserted_seconds += len(audio) / SAMPLE_RATE
        self._processor.insert_audio_chunk(
            audio.astype(np.float32, copy=False), self._inserted_seconds
        )

    def process(self, final: bool = False) -> list[WhisperWord]:
        tokens, _ = self._processor.process_iter(is_last=final)
        return [
            WhisperWord(float(token.start), float(token.end), token.text)
            for token in tokens
            if token.text and token.text.strip()
        ]


class SimulStreamingClient:
    def __init__(self, config: WhisperConfig) -> None:
        self.language = config.LANGUAGE
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model_name = resolve_model(config.MODEL, self.device, MEMORY_FACTOR)

        logger.info("Cargando Whisper '%s' en %s (AlignAtt)...", self.model_name, self.device)
        # Faster-Whisper lee el audio (encoder) y PyTorch escribe el texto (decoder), porque
        # AlignAtt necesita ver la atención del decoder mientras escribe.
        self._asr = SimulStreamingASR(
            lan=config.LANGUAGE,
            model_size=self.model_name,
            backend="faster-whisper",
            frame_threshold=config.FRAME_THRESHOLD,
            beams=config.BEAM_SIZE,
            decoder_type=None,
            audio_max_len=config.AUDIO_MAX_SECONDS,
            audio_min_len=0.0,
            min_chunk_size=1.0,
            warmup_file="",  # sin esto descarga un audio de muestra de internet al arrancar
            model_path=None,
            decoder_model_path=None,
            encoder_model_path=None,
            disable_fast_encoder=False,
            custom_alignment_heads=None,
            cif_ckpt_path=None,
            never_fire=False,
            init_prompt=None,
            static_init_prompt=None,
            max_context_tokens=None,
            direct_english_translation=False,
            model_cache_dir=None,
            lora_path=None,
        )
        self._warm_up()
        logger.info("Whisper listo.")

    def new_session(self) -> SimulStreamingSession:
        return SimulStreamingSession(self._asr)

    def close(self) -> None:
        del self._asr
        gc.collect()  # el modelo tiene referencias circulares: sin esto sigue ocupando la GPU
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

    def _warm_up(self) -> None:
        # La primera pasada es mucho más lenta: se hace al arrancar y no en la primera frase.
        session = self.new_session()
        session.insert_audio(np.zeros(int(WARMUP_SECONDS * SAMPLE_RATE), dtype=np.float32))
        session.process(final=True)
