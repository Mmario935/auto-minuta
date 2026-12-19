import pytest

from src.transcriptions.constants import TranscriptionMechanism as Mechanism
from src.transcriptions.pipelines import resolve_mechanism


@pytest.mark.parametrize(
    ("configured", "device", "expected"),
    [
        (Mechanism.AUTO, "cpu", Mechanism.WINDOW),
        (Mechanism.AUTO, "cuda", Mechanism.ALIGNATT),
        (Mechanism.WINDOW, "cuda", Mechanism.WINDOW),  # lo configurado manda
        (Mechanism.ALIGNATT, "cpu", Mechanism.ALIGNATT),
    ],
)
def test_resolve_mechanism(configured, device, expected) -> None:
    assert resolve_mechanism(configured, device) == expected


def test_default_is_the_one_that_runs_on_cpu() -> None:
    from src.transcriptions.config import TranscriptionConfig

    assert TranscriptionConfig.model_fields["MECHANISM"].default == Mechanism.WINDOW
