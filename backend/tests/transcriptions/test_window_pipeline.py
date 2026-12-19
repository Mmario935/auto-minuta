import numpy as np

from src.transcriptions.pipelines.window import WindowConfig, WindowPipeline
from src.whisper.client import WhisperSegment
from tests.fakes import FakeTranscriber, detect_loud_audio

RATE = 16_000
WINDOW = WindowConfig(step_seconds=2, max_seconds=15, pause_seconds=0.5, min_seconds=5)


def voice(seconds: float) -> np.ndarray:
    return np.full(int(seconds * RATE), 0.5, dtype=np.float32)


def silence(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * RATE), dtype=np.float32)


class RecordedAudioSource:
    """Entrega un audio ya grabado en bloques de 0,5 s, aunque se haya llamado a stop()."""

    def __init__(self, *parts: np.ndarray) -> None:
        audio = np.concatenate(parts)
        self._blocks = [audio[i : i + RATE // 2] for i in range(0, len(audio), RATE // 2)]

    def start(self) -> None: ...

    def stop(self) -> None: ...

    def read(self, timeout: float) -> np.ndarray | None:
        return self._blocks.pop(0) if self._blocks else None


class Recorder:
    """Ejecuta el pipeline bloque a bloque, sin hilos, y guarda lo que publica."""

    def __init__(self, *parts: np.ndarray, window: WindowConfig = WINDOW) -> None:
        self.segments: list[WhisperSegment] = []
        self.partials: list[str] = []
        self.processed_seconds = 0.0
        self.transcriber = FakeTranscriber()
        self.source = RecordedAudioSource(*parts)
        self.pipeline = WindowPipeline(
            source=self.source,
            transcriber=self.transcriber,
            window=window,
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


def test_window_grows_until_the_pause() -> None:
    recorder = Recorder(voice(8), silence(1)).play()

    assert len(recorder.partials) >= 3  # se fue actualizando mientras hablaba
    assert len(recorder.segments) == 1  # y quedó como una sola frase, sin cortes
    assert recorder.segments[0].end_seconds >= 8


def test_short_pause_does_not_split_a_short_phrase() -> None:
    recorder = Recorder(voice(2), silence(0.8), voice(2)).play()

    assert recorder.segments == []  # sigue abierta: con tan poco audio Whisper pierde contexto


def test_long_pause_closes_even_a_short_phrase() -> None:
    assert len(Recorder(voice(2), silence(2)).play().segments) == 1


def test_silence_never_reaches_whisper() -> None:
    recorder = Recorder(silence(30)).play()

    assert recorder.transcriber.calls == 0
    assert recorder.processed_seconds > 25  # el tiempo de la grabación igual avanza


def test_closing_a_window_keeps_exactly_the_text_on_screen() -> None:
    # 20 s sin pausas: la ventana se llena y se cierra sin volver a transcribir.
    recorder = Recorder(voice(20)).play()

    assert recorder.segments[0].text in recorder.partials
    assert recorder.transcriber.calls == len(recorder.partials)
    assert recorder.segments[0].end_seconds <= 15


def test_times_continue_across_windows_without_losing_audio() -> None:
    recorder = Recorder(voice(6), silence(1), voice(6), silence(1), voice(40)).play()
    recorder.pipeline._flush()

    starts = [segment.start_seconds for segment in recorder.segments]
    assert starts == sorted(starts)
    assert recorder.processed_seconds == 54.0


def test_backlog_skips_partials_and_never_exceeds_the_window() -> None:
    # Whisper se atrasó: hay 40 s acumulados y hay que ponerse al día.
    recorder = Recorder(voice(40))
    recorder.pipeline._drain_source()
    recorder.pipeline._advance()

    assert recorder.transcriber.calls <= 4
    assert max(recorder.transcriber.durations) <= 15
