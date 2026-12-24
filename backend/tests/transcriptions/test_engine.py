import pytest

from src.transcriptions import engine
from src.transcriptions.config import transcription_settings
from src.transcriptions.constants import TranscriptionMechanism
from src.whisper.config import WhisperConfig


class _Client:
    def __init__(self, config: WhisperConfig) -> None:
        self.device, self.model_name, self.language = config.DEVICE, config.MODEL, "es"


@pytest.fixture(autouse=True)
def _on_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine.whisper_settings, "DEVICE", "cuda")
    monkeypatch.setattr(transcription_settings, "MECHANISM", TranscriptionMechanism.WINDOW)


def _fail_on_gpu(error: Exception):
    def create(config: WhisperConfig) -> _Client:
        if config.DEVICE == "cuda":
            raise error
        return _Client(config)

    return create


def test_gpu_failure_falls_back_to_cpu(monkeypatch: pytest.MonkeyPatch) -> None:
    error = RuntimeError("Library libcublas.so.12 is not found")
    monkeypatch.setattr(engine, "FasterWhisperClient", _fail_on_gpu(error))

    loaded = engine.load_engine()

    assert loaded.transcriber.device == "cpu"
    assert loaded.warning


def test_download_failure_is_not_blamed_on_the_gpu(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "FasterWhisperClient", _fail_on_gpu(OSError("sin internet")))

    with pytest.raises(OSError):
        engine.load_engine()


def test_no_warning_when_the_gpu_works(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(engine, "FasterWhisperClient", _Client)

    loaded = engine.load_engine()

    assert (loaded.transcriber.device, loaded.warning) == ("cuda", None)
