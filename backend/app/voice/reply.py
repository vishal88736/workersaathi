"""Optional local speech synthesis for standard browser audio playback."""

import asyncio
import base64
import re
import shutil
from pathlib import Path

from app.config import settings


VOICE_FILES = {
    "en": "en_US-lessac-medium.onnx",
    "hi": "hi_IN-rohan-medium.onnx",
}


def local_voice(language: str) -> Path | None:
    name = VOICE_FILES.get(language.lower().split("-", 1)[0])
    if not name or not settings.piper_voice_dir or not shutil.which("piper"):
        return None
    model = Path(settings.piper_voice_dir).expanduser() / name
    return model if model.is_file() and model.with_suffix(".onnx.json").is_file() else None


async def synthesize_reply(text: str, language: str) -> str:
    model = local_voice(language)
    if model is None or not text.strip():
        return ""
    spoken = re.sub(r"https?://\S+|[*_#`]", "", text).strip()[:1400]
    if not spoken:
        return ""
    try:
        process = await asyncio.create_subprocess_exec(
            "piper", "-m", str(model), "-f", "-",
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
    except OSError:
        return ""
    try:
        wav, _ = await asyncio.wait_for(process.communicate(spoken.encode("utf-8")), 15)
    except TimeoutError:
        return ""
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode == 0 and wav.startswith(b"RIFF"):
        return base64.b64encode(wav).decode("ascii")
    return ""
