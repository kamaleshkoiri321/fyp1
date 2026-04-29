from pydantic import BaseModel


class TranscriptionSegment(BaseModel):
    start: float
    end: float
    text: str


class TranscriptionResponse(BaseModel):
    transcript: str
    segments: list[TranscriptionSegment]
    language: str | None = None
    duration: float | None = None
