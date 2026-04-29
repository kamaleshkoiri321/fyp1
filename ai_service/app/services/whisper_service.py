import os
from faster_whisper import WhisperModel
from loguru import logger
from app.core.config import settings
from app.schemas.transcription import TranscriptionResponse, TranscriptionSegment


class WhisperService:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        logger.info(
            f"Loading Whisper model: {settings.WHISPER_MODEL} "
            f"(device={settings.WHISPER_DEVICE}, compute={settings.WHISPER_COMPUTE_TYPE})"
        )
        self.model = WhisperModel(
            settings.WHISPER_MODEL,
            device=settings.WHISPER_DEVICE,
            compute_type=settings.WHISPER_COMPUTE_TYPE,
        )
        self._initialized = True
        logger.info("Whisper model loaded successfully")

    def transcribe(self, file_path: str) -> TranscriptionResponse:
        logger.info(f"Transcribing: {os.path.basename(file_path)}")

        segments_gen, info = self.model.transcribe(file_path, beam_size=5)

        segments = []
        full_text_parts = []
        for seg in segments_gen:
            segments.append(
                TranscriptionSegment(
                    start=round(seg.start, 2),
                    end=round(seg.end, 2),
                    text=seg.text.strip(),
                )
            )
            full_text_parts.append(seg.text.strip())

        transcript = " ".join(full_text_parts)
        logger.info(
            f"Transcription complete: {len(segments)} segments, "
            f"language={info.language}, duration={info.duration:.1f}s"
        )

        return TranscriptionResponse(
            transcript=transcript,
            segments=segments,
            language=info.language,
            duration=round(info.duration, 2),
        )
