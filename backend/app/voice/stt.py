"""Speech-to-text service backed by the Wispr Flow developer API."""

from app.config import settings
from app.voice.providers.base import LanguageInfo, STTResult
from app.voice.providers.wispr import WisprSTT


class STTService:
    provider = "wispr-flow"

    def __init__(self, api_key: str = ""):
        self._api_key = api_key
        self._provider = WisprSTT(api_key)

    async def transcribe(
        self, audio_data: bytes, language_code: str = "auto", mode: str = "transcribe"
    ) -> STTResult:
        if not self._api_key:
            return STTResult("", provider=self.provider, error="Voice input requires a Wispr Flow developer API key.")
        if len(audio_data) < 100:
            return STTResult("", provider=self.provider, error="Audio data is too short or empty.")
        return await self._provider.transcribe(audio_data, language_code, mode)

    def get_supported_languages(self) -> list[LanguageInfo]:
        return self._provider.get_supported_languages()


_service = STTService(settings.wispr_flow_api_key)


def get_stt_service() -> STTService:
    return _service
