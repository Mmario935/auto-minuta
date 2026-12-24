import pytest

from src.whisper import client
from src.whisper.cuda import Gpu


@pytest.mark.parametrize(
    ("cuda_devices", "device", "compute_type", "expected"),
    [
        (0, "auto", "auto", ("cpu", "int8")),
        (1, "auto", "auto", ("cuda", "float16")),
        (1, "cpu", "auto", ("cpu", "int8")),
        (0, "auto", "float32", ("cpu", "float32")),
    ],
)
def test_resolve_device(monkeypatch, cuda_devices, device, compute_type, expected) -> None:
    monkeypatch.setattr(client.ctranslate2, "get_cuda_device_count", lambda: cuda_devices)

    assert client.resolve_device(device, compute_type) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Hoy vamos a revisar...", "Hoy vamos a revisar"),
        ("...revisar el avance", "revisar el avance"),
        ("la semana... pasada", "la semana pasada"),
        ("quizás… bueno sí", "quizás bueno sí"),
        ("Frase normal.", "Frase normal."),
    ],
)
def test_clean_text_removes_ellipsis(raw: str, expected: str) -> None:
    assert client.clean_text(raw) == expected


@pytest.mark.parametrize(
    ("model", "device", "memory_mb", "expected"),
    [
        ("auto", "cuda", 4096, "turbo"),
        ("auto", "cuda", 2048, "small"),
        ("auto", "cuda", None, "base"),  # sin nvidia-smi no se sabe cuánta memoria hay
        ("auto", "cpu", 24_000, "base"),
        ("medium", "cpu", None, "medium"),  # lo configurado manda
    ],
)
def test_resolve_model(monkeypatch, model, device, memory_mb, expected) -> None:
    gpu = Gpu("RTX", memory_mb) if memory_mb else None
    monkeypatch.setattr(client, "detect_gpu", lambda: gpu)

    assert client.resolve_model(model, device) == expected


def test_resolve_model_for_an_engine_that_needs_more_memory(monkeypatch) -> None:
    monkeypatch.setattr(client, "detect_gpu", lambda: Gpu("RTX", 4096))

    assert client.resolve_model("auto", "cuda", memory_factor=2.0) == "small"
