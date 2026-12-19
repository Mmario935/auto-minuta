from enum import StrEnum


class TranscriptionStatus(StrEnum):
    RECORDING = "recording"
    PAUSED = "paused"
    STOPPED = "stopped"


class TranscriptionMechanism(StrEnum):
    WINDOW = "window"  # ventana que crece y se reescribe (texto gris): funciona en CPU
    ALIGNATT = "alignatt"  # cada palabra se escribe una vez: necesita GPU para ir en vivo
    AUTO = "auto"  # AlignAtt si hay GPU; si no, la ventana


class StreamMessageType(StrEnum):
    SEGMENT = "segment"
    PARTIAL = "partial"
    STATUS = "status"
    ERROR = "error"
