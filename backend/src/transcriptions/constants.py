from enum import StrEnum


class TranscriptionStatus(StrEnum):
    RECORDING = "recording"
    PAUSED = "paused"
    STOPPED = "stopped"


class StreamMessageType(StrEnum):
    SEGMENT = "segment"
    PARTIAL = "partial"
    STATUS = "status"
    ERROR = "error"
