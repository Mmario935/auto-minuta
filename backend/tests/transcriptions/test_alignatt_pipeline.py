import numpy as np

from src.transcriptions.pipelines.alignatt import AlignAttConfig, AlignAttPipeline
from src.whisper.client import WhisperSegment, WhisperWord
from tests.fakes import FakeStreamingTranscriber, detect_loud_audio

RATE = 16_000
CONFIG = AlignAttConfig(step_seconds=1, max_line_seconds=20)


def voice(seconds: float) -> np.ndarray:
    return np.full(int(seconds * RATE), 0.5, dtype=np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * RATE), dtype=np.float32)


class RecordedAudioSource:
    """Entrega un audio ya grabado en bloques de 0,5 s, aunque se haya llamado a stop()."""

    def __init__(self, *parts: np.ndarray) -> None:
        audio = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
        self._blocks = [audio[i : i + RATE // 2] for i in range(0, len(audio), RATE // 2)]

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def read(self, timeout: float) -> np.ndarray | None:
        return self._blocks.pop(0) if self._blocks else None


class Recorder:
    """Ejecuta el pipeline bloque a bloque, sin hilos, y guarda lo que publica."""

    def __init__(self, *parts: np.ndarray, config: AlignAttConfig = CONFIG) -> None:
        self.segments: list[WhisperSegment] = []
        self.partials: list[str] = []
        self.processed_seconds = 0.0
        self.transcriber = FakeStreamingTranscriber()
        self.source = RecordedAudioSource(*parts)
        self.pipeline = AlignAttPipeline(
            source=self.source,
            transcriber=self.transcriber,
            config=config,
            on_segments=self._on_segments,
            on_partial=self.partials.append,
            on_error=self._on_error,
            speech_detector=detect_loud_audio,
        )

    def _on_segments(self, segments: list[WhisperSegment], processed: float) -> None:
        self.segments += segments
        self.processed_seconds = processed

    def _on_error(self, exc: Exception) -> None:
        raise exc

    def play(self) -> "Recorder":
        while (block := self.source.read(timeout=0)) is not None:
            self.pipeline._append(block)
            self.pipeline._advance()
        return self


def test_stop_transcribes_everything_still_queued() -> None:
    recorder = Recorder(voice(3.5))

    recorder.pipeline._stop_requested.set()  # finalizar antes de leer nada
    recorder.pipeline._run()

    assert len(recorder.segments) == 1
    assert recorder.processed_seconds == 3.5
    assert sum(recorder.transcriber.inserted) == 3.5  # todo el audio llegó a Whisper


def test_the_live_line_only_grows() -> None:
    recorder = Recorder(voice(8), silence(1)).play()

    assert len(recorder.partials) >= 3  # se fue actualizando mientras hablaba
    for before, after in zip(recorder.partials, recorder.partials[1:], strict=False):
        assert after.startswith(before)  # lo escrito nunca cambia
    assert len(recorder.segments) == 1  # y quedó como una sola línea, al llegar la pausa
    assert recorder.segments[0].text == recorder.partials[-1]


def test_line_does_not_start_with_the_previous_sentence_end() -> None:
    recorder = Recorder()
    recorder.pipeline._session_origin = 0.0
    recorder.pipeline._publish(
        [WhisperWord(0.0, 0.5, ". Tranquilo,"), WhisperWord(0.5, 1, " bien")]
    )

    assert recorder.partials[-1] == "Tranquilo, bien"


def test_each_audio_is_given_to_whisper_once() -> None:
    recorder = Recorder(voice(12)).play()

    assert sum(recorder.transcriber.inserted) == 12  # nada se vuelve a transcribir


def test_short_pause_does_not_split_a_short_phrase() -> None:
    recorder = Recorder(voice(2), silence(0.8), voice(2)).play()

    assert recorder.segments == []  # sigue abierta: es una frase corta
    assert recorder.transcriber.sessions == 1  # y Whisper conserva el contexto


def test_long_pause_closes_even_a_short_phrase() -> None:
    assert len(Recorder(voice(2), silence(2)).play().segments) == 1


def test_long_silence_starts_whisper_from_scratch() -> None:
    recorder = Recorder(voice(2), silence(6), voice(2)).play()
    recorder.pipeline._flush()

    assert recorder.transcriber.sessions == 2
    assert recorder.segments[1].start_seconds >= 7.5  # los tiempos siguen la grabación


def test_silence_never_reaches_whisper() -> None:
    recorder = Recorder(silence(30)).play()

    assert recorder.transcriber.inserted == []
    assert recorder.processed_seconds > 25  # el tiempo de la grabación igual avanza


def test_line_without_pauses_closes_at_a_sentence_end() -> None:
    recorder = Recorder(voice(45)).play()

    assert len(recorder.segments) >= 2
    assert all(s.end_seconds - s.start_seconds <= 25 for s in recorder.segments)


def test_times_continue_across_lines_without_losing_audio() -> None:
    recorder = Recorder(voice(6), silence(1), voice(6), silence(2), voice(40)).play()
    recorder.pipeline._flush()

    starts = [segment.start_seconds for segment in recorder.segments]
    assert starts == sorted(starts)
    assert recorder.processed_seconds == 55.0


def test_backlog_is_given_in_small_chunks_without_losing_audio() -> None:
    # Whisper se atrasó: hay 40 s acumulados.
    recorder = Recorder(voice(40))
    recorder.pipeline._drain_source()
    recorder.pipeline._advance()

    assert max(recorder.transcriber.inserted) <= 1
    assert sum(recorder.transcriber.inserted) == 40


def test_stop_with_backlog_also_uses_small_chunks() -> None:
    recorder = Recorder(voice(40.5))
    recorder.pipeline._drain_source()
    recorder.pipeline._flush()

    assert max(recorder.transcriber.inserted) <= 1
    assert sum(recorder.transcriber.inserted) == 40.5
