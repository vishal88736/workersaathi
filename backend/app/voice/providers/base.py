"""Interfaces and result types for speech recognition."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


# ── Data classes ─────────────────────────────────────────────────────────────

@dataclass
class STTResult:
    """Result from a speech-to-text transcription."""
    transcript: str
    language_code: str = ""
    confidence: float = 0.0
    provider: str = ""
    error: Optional[str] = None

    @property
    def is_success(self) -> bool:
        return self.error is None and bool(self.transcript.strip())


@dataclass
class LanguageInfo:
    """Metadata about a supported language."""
    code: str           # e.g. "hi-IN"
    name: str           # e.g. "Hindi"
    native_name: str    # e.g. "हिन्दी"
    stt_supported: bool = True


# ── Abstract providers ───────────────────────────────────────────────────────

class BaseSTTProvider(ABC):
    """Abstract speech-to-text provider."""

    @abstractmethod
    async def transcribe(
        self,
        audio_data: bytes,
        language_code: str = "auto",
        mode: str = "transcribe",
    ) -> STTResult:
        """
        Transcribe audio bytes to text.

        Args:
            audio_data: Raw audio bytes (WAV, MP3, etc.)
            language_code: BCP-47 language code or "auto" for detection
            mode: transcribe | translate | codemix | verbatim

        Returns:
            STTResult with transcript and metadata
        """
        ...

    @abstractmethod
    def get_supported_languages(self) -> list[LanguageInfo]:
        """Return list of supported languages for STT."""
        ...
