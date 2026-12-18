import pytest

from src.whisper import client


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
