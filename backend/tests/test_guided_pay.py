import base64
import asyncio
import io
import json
import shutil
import wave
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest

from app.api import voice_routes
from app.main import app
from app.rag.loader import ResearchLoader
from app.voice.providers.base import STTResult
from app.voice.providers.wispr import WisprSTT, WISPR_TRANSCRIBE_URL


def test_guided_pay_voice_correction_uses_confirmed_amount(monkeypatch):
    class SpeechFixture:
        async def transcribe(self, audio, language, mode):
            assert audio == b"fixture recording"
            return STTResult("₹1,500, not ₹15,000", language_code="en-IN", provider="fixture")

    async def reply_audio(text, language):
        assert "₹1,500" in text
        assert language == "en-IN"
        return "fixture-wave"

    monkeypatch.setattr(voice_routes, "get_stt_service", SpeechFixture)
    monkeypatch.setattr(voice_routes, "synthesize_reply", reply_audio)
    client = TestClient(app)
    session = client.post("/api/v1/sessions", json={"guided_pay": True}).json()["session_id"]

    def chat(message):
        response = client.post("/api/v1/voice/chat", json={"session_id": session, "message": message})
        assert response.status_code == 200
        return response.json()

    assert "period" in chat("₹15,000")["agent_text"]
    assert "₹15,000" in chat("last week")["agent_text"]
    voice = client.post("/api/v1/voice/converse", json={
        "session_id": session,
        "audio_base64": base64.b64encode(b"fixture recording").decode("ascii"),
    })
    assert voice.status_code == 200
    assert "₹1,500" in voice.json()["agent_text"]
    assert voice.json()["audio_base64"] == "fixture-wave"
    assert not voice.json()["draft_text"]

    result = chat("yes")
    assert "₹1,500" in result["draft_text"]
    assert "₹15,000" not in result["draft_text"]
    assert client.get(f"/api/v1/sessions/{session}/case").json()["amount"] == "1500"


def test_structured_central_and_revised_state_records_are_searchable():
    research = Path(__file__).resolve().parents[1] / "knowledge" / "workersaathi" / "json"
    loader = ResearchLoader(str(research))
    loader.load()
    documents = loader.to_rag_documents()
    assert any(doc.source_id == "STATE-RJ-GIG-ACT" for doc in documents)
    assert all(doc.source_id != "KI-RAJASTHAN-GIG-ACT-2023" for doc in documents)
    assert len({document.doc_id for document in documents}) == len(documents)
    wage_claim = next(doc for doc in documents if doc.source_id == "KI-WAGES-CLAIM-FORM-II")
    assert "Procedure:" in wage_claim.text
    assert "Limitations:" in wage_claim.text
    assert wage_claim.official_url.startswith("https://")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="audio conversion uses FFmpeg")
def test_wispr_sends_wav_and_language_without_case_context(monkeypatch):
    recording = io.BytesIO()
    with wave.open(recording, "wb") as source:
        source.setparams((2, 2, 24000, 0, "NONE", "not compressed"))
        source.writeframes(b"\0" * 9600)

    def transcribe(request):
        assert str(request.url) == WISPR_TRANSCRIBE_URL
        assert request.headers["Authorization"] == "Bearer fixture-key"
        payload = json.loads(request.content)
        assert payload["language"] == ["ta"]
        assert payload["context"] == {"app": {"name": "WorkerSaathi", "type": "ai"}}
        with wave.open(io.BytesIO(base64.b64decode(payload["audio"])), "rb") as audio:
            assert (audio.getnchannels(), audio.getsampwidth(), audio.getframerate()) == (1, 2, 16000)
        return httpx.Response(200, json={"text": "fixture transcript", "detected_language": "ta"})

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client(
        transport=httpx.MockTransport(transcribe), **kwargs
    ))
    result = asyncio.run(WisprSTT("fixture-key").transcribe(recording.getvalue(), "ta-IN"))
    assert result.transcript == "fixture transcript"
    assert result.language_code == "ta-IN"
