"""Wispr Flow speech recognition using its documented REST endpoint."""

import asyncio
import base64

import httpx

from app.voice.providers.base import BaseSTTProvider, LanguageInfo, STTResult


WISPR_TRANSCRIBE_URL = "https://platform-api.wisprflow.ai/api/v1/dash/api"
WISPR_LANGUAGES = [
    LanguageInfo("hi-IN", "Hindi", "हिन्दी"),
    LanguageInfo("en-IN", "English", "English"),
    LanguageInfo("ta-IN", "Tamil", "தமிழ்"),
    LanguageInfo("bn-IN", "Bengali", "বাংলা"),
    LanguageInfo("ur-IN", "Urdu", "اردو"),
]


class WisprSTT(BaseSTTProvider):
    def __init__(self, api_key: str):
        self._api_key = api_key

    def get_supported_languages(self) -> list[LanguageInfo]:
        return WISPR_LANGUAGES.copy()

    async def transcribe(
        self, audio_data: bytes, language_code: str = "auto", mode: str = "transcribe"
    ) -> STTResult:
        provider = "wispr-flow"
        if mode not in {"transcribe", "codemix"}:
            return STTResult("", provider=provider, error="Wispr supports transcription in this app.")

        try:
            wav_data = await self._convert_audio(audio_data)
        except FileNotFoundError:
            return STTResult("", provider=provider, error="The server needs FFmpeg to process recordings.")
        except (ValueError, TimeoutError):
            return STTResult("", provider=provider, error="Try a clear recording under one minute, or type your answer.")

        payload = {
            "audio": base64.b64encode(wav_data).decode("ascii"),
            "context": {"app": {"name": "WorkerSaathi", "type": "ai"}},
        }
        if language_code not in {"auto", "unknown"}:
            payload["language"] = [language_code.split("-", 1)[0]]

        try:
            async with httpx.AsyncClient(timeout=20) as client:
                response = await client.post(
                    WISPR_TRANSCRIBE_URL,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json=payload,
                )
                response.raise_for_status()
                body = response.json()
            transcript = body["text"].strip()
            language = body.get("detected_language") or ""
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError):
            return STTResult("", provider=provider, error="Wispr transcription is unavailable. Retry or type your answer.")

        if not transcript:
            return STTResult("", provider=provider, error="No speech was recognized. Try again or type your answer.")

        code = next(
            (item.code for item in WISPR_LANGUAGES if item.code.split("-")[0] == language),
            language,
        )
        return STTResult(transcript, language_code=code, provider=provider)

    @staticmethod
    async def _convert_audio(audio_data: bytes) -> bytes:
        process = await asyncio.create_subprocess_exec(
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-protocol_whitelist", "pipe", "-i", "pipe:0",
            "-vn", "-ac", "1", "-ar", "16000", "-t", "61",
            "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            samples, _ = await asyncio.wait_for(process.communicate(audio_data), timeout=8)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()
        if process.returncode != 0 or not 0 < len(samples) <= 60 * 16000 * 2:
            raise ValueError("Invalid audio or recording exceeds one minute")
        import io
        import wave

        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            output.writeframes(samples)
        return buffer.getvalue()
