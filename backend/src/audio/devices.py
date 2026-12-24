from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class AudioDevices:
    outputs: list[str]
    inputs: list[str]


def list_devices() -> AudioDevices:
    """Nombres de las salidas y los micrófonos de este equipo, tal como los ve soundcard."""
    import soundcard as sc  # se conecta al servidor de audio: solo si se usa

    return AudioDevices(
        outputs=sorted({speaker.name for speaker in sc.all_speakers()}),
        inputs=sorted({microphone.name for microphone in sc.all_microphones()}),
    )
