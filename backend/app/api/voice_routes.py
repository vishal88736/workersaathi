"""Wispr transcription and WorkerSaathi conversation endpoints."""

import json
import base64
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from typing import Optional

from app.api.session import session_manager
from app.voice.stt import get_stt_service
from app.voice.reply import local_voice, synthesize_reply
from app.agent.orchestrator import Orchestrator
from app.agent.tool_registry import get_tools_for_status
from app.agent.llm import run_agent_turn, get_llm_client


router = APIRouter(prefix="/voice", tags=["Voice"])
MAX_AUDIO_BYTES = 8 * 1024 * 1024
MAX_AUDIO_BASE64 = 4 * ((MAX_AUDIO_BYTES + 2) // 3)


# ── Request / Response models ────────────────────────────────────────────────

class STTResponse(BaseModel):
    """Response from speech-to-text."""
    transcript: str
    language_code: str = ""
    provider: str = ""
    error: Optional[str] = None


class ConverseRequest(BaseModel):
    """Request for a full conversation turn via JSON (base64 audio)."""
    audio_base64: str = Field(..., max_length=MAX_AUDIO_BASE64, description="Base64-encoded audio data")
    session_id: str = Field(..., description="Session ID from /sessions")
    language_code: str = Field(default="auto", description="Language code or 'auto'")
    stt_mode: str = Field(default="transcribe", description="STT mode")


class ChatTurnRequest(BaseModel):
    """Request for a text conversation turn."""
    session_id: str = Field(..., description="Session ID from /sessions")
    message: str = Field(..., description="Worker's message text")


class ChatTurnResponse(BaseModel):
    """Response from a text conversation turn."""
    agent_text: str = ""
    reply_language: str = ""
    draft_text: str = ""
    case_status: str = ""
    tool_calls_made: list[str] = Field(default_factory=list)
    error: Optional[str] = None


class ConverseResponse(BaseModel):
    """Response from a full conversation turn."""
    # STT result
    user_transcript: str = ""
    detected_language: str = ""
    stt_provider: str = ""

    # Agent response
    agent_text: str = ""
    reply_language: str = ""
    draft_text: str = ""
    case_status: str = ""
    tool_calls_made: list[str] = Field(default_factory=list)
    audio_base64: str = ""

    # Errors
    stt_error: Optional[str] = None
    agent_error: Optional[str] = None


class LanguageItem(BaseModel):
    code: str
    name: str
    native_name: str
    stt_supported: bool
    tts_supported: bool


class LanguagesResponse(BaseModel):
    languages: list[LanguageItem]
    total: int
    provider: str
    configured: bool


# ── STT endpoint ─────────────────────────────────────────────────────────────

@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    audio: UploadFile = File(..., description="Audio file (WAV, MP3, etc.)"),
    language_code: str = Form(default="auto", description="BCP-47 language code or 'auto'"),
    mode: str = Form(default="transcribe", description="transcribe|codemix"),
):
    """Transcribe audio with the configured Wispr Flow developer account."""
    stt = get_stt_service()
    audio_data = await audio.read(MAX_AUDIO_BYTES + 1)
    if len(audio_data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Recording exceeds the 8 MB limit.")
    if not audio_data:
        raise HTTPException(status_code=400, detail="Empty audio file")

    result = await stt.transcribe(audio_data, language_code, mode)

    if result.error:
        return STTResponse(transcript="", error=result.error, provider=result.provider)

    return STTResponse(
        transcript=result.transcript,
        language_code=result.language_code,
        provider=result.provider,
    )


# ── Converse endpoint (full agentic turn) ────────────────────────────────────

@router.post("/converse", response_model=ConverseResponse)
async def converse(req: ConverseRequest):
    """Transcribe the recording and return a reply with optional local audio."""
    # 1. Validate session
    session = session_manager.get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found or expired")

    orch = session.orchestrator
    response = ConverseResponse()

    # 2. Decode audio
    try:
        audio_data = base64.b64decode(req.audio_base64, validate=True)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid recording data.") from None
    if len(audio_data) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Recording exceeds the 8 MB limit.")

    # 3. STT
    stt = get_stt_service()
    stt_result = await stt.transcribe(audio_data, req.language_code, req.stt_mode)
    response.stt_provider = stt_result.provider

    if not stt_result.is_success:
        response.stt_error = stt_result.error
        return response

    response.user_transcript = stt_result.transcript
    response.detected_language = stt_result.language_code

    # 4. Record transcript in orchestrator
    orch.process_transcript(stt_result.transcript)

    # 5. Run LLM agent turn
    agent_result = await _run_llm_turn(orch, stt_result.transcript)
    response.agent_text = agent_result["text"]
    response.reply_language = agent_result.get("language") or stt_result.language_code
    response.draft_text = agent_result.get("draft", "")
    response.case_status = orch.case.status.value
    response.tool_calls_made = agent_result.get("tools_called", [])

    if agent_result.get("error"):
        response.agent_error = agent_result["error"]

    # Record agent response in transcript history
    if response.agent_text:
        orch.process_agent_transcript(response.agent_text)
        response.audio_base64 = await synthesize_reply(response.agent_text, response.reply_language)

    return response


# ── Text chat endpoint (agentic turn from typed input) ───────────────────────

@router.post("/chat", response_model=ChatTurnResponse)
async def chat(req: ChatTurnRequest):
    """
    Run an agentic conversation turn for text input.
    Executes tools (update_case_info, check_eligibility, retrieve_rights, Tavily search, etc.)
    and returns the reply, draft and case status.
    """
    session = session_manager.get_session(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found or expired")

    orch = session.orchestrator
    response = ChatTurnResponse()

    # 1. Record user transcript
    orch.process_transcript(req.message)

    # 2. Run LLM agent turn with tools
    agent_result = await _run_llm_turn(orch, req.message)
    response.agent_text = agent_result.get("text", "")
    response.reply_language = agent_result.get("language", "")
    response.draft_text = agent_result.get("draft", "")
    response.case_status = orch.case.status.value
    response.tool_calls_made = agent_result.get("tools_called", [])

    if agent_result.get("error"):
        response.error = agent_result["error"]

    # 3. Record agent response
    if response.agent_text:
        orch.process_agent_transcript(response.agent_text)

    return response


# ── Languages endpoint ───────────────────────────────────────────────────────

@router.get("/languages", response_model=LanguagesResponse)
async def get_languages():
    """List all languages supported by WorkerSaathi."""
    stt = get_stt_service()
    languages = [
        LanguageItem(
            code=lang.code,
            name=lang.name,
            native_name=lang.native_name,
            stt_supported=True,
            tts_supported=local_voice(lang.code) is not None,
        )
        for lang in stt.get_supported_languages()
    ]
    from app.config import settings

    return LanguagesResponse(
        languages=languages, total=len(languages), provider=stt.provider,
        configured=bool(settings.wispr_flow_api_key),
    )



# ── LLM agentic turn ─────────────────────────────────────────────────────────

async def _run_llm_turn(orch: Orchestrator, user_text: str) -> dict:
    """
    Run one full agent turn through the LLM.

    If LLM_API_KEY is set → full LLM reasoning with tool calls.
    If not set            → minimal rule-based fallback (STT/TTS still work).

    Returns: {"text": "...", "tools_called": [...], "error": "..." (optional)}
    """
    if orch.pay_intake is not None:
        intake = orch.pay_intake
        was_complete = intake.complete
        text = intake.respond(user_text)
        if intake.complete and not was_complete:
            orch.case_manager.update_fields({
                "amount": format(intake.amount, "f"),
                "payment_pending_duration": intake.period,
            })
        return {
            "text": text, "draft": "" if was_complete else intake.draft,
            "tools_called": [], "language": "hi-IN" if intake.hindi else "en-IN",
        }

    client = get_llm_client()

    if client is None:
        # No LLM key — use minimal fallback so the app still runs
        print("  [llm] No LLM key set — using rule-based fallback")
        return _rule_based_fallback(orch, user_text)

    # Get the system prompt with live case context
    system_prompt = orch.get_initial_prompt()

    # Get tools available for the current case status
    tools = get_tools_for_status(orch.case.status.value)

    # Build conversation history from transcript
    history = _build_history(orch)

    # Define the tool executor (wraps orchestrator)
    def execute_tool(tool_name: str, args: dict) -> dict:
        return orch.handle_tool_call(tool_name, args)

    result = await run_agent_turn(
        system_prompt=system_prompt,
        user_message=user_text,
        tools=tools,
        tool_executor=execute_tool,
        conversation_history=history,
    )

    # If LLM returned nothing, fall back
    if not result.get("text"):
        fallback = _rule_based_fallback(orch, user_text)
        fallback["tools_called"] = result.get("tools_called", []) + fallback.get("tools_called", [])
        return fallback

    return result


def _build_history(orch: Orchestrator) -> list[dict]:
    """
    Convert the orchestrator's transcript history into OpenAI message format.
    Keeps only the last 6 turns to limit context window usage.
    """
    messages = []
    for line in orch._transcript_history[-12:]:
        if line.startswith("Worker: "):
            messages.append({"role": "user", "content": line[8:]})
        elif line.startswith("WorkerSaathi: "):
            messages.append({"role": "assistant", "content": line[14:]})
    # Remove the last user message — it will be sent as the current turn
    if messages and messages[-1]["role"] == "user":
        messages = messages[:-1]
    return messages


# ── Rule-based fallback (used when LLM key is missing) ──────────────────────

def _rule_based_fallback(orch: Orchestrator, user_text: str) -> dict:
    """
    Minimal fallback that keeps the app functional without an LLM key.
    Uses the case state machine to decide what to say.
    Does NOT do keyword classification — just asks the next question.
    """
    case = orch.case
    cm = orch.case_manager
    next_q = cm.get_next_question()

    if next_q:
        return {"text": next_q, "tools_called": []}

    if not case.get_filled_fields():
        return {
            "text": (
                "Namaste! Main WorkerSaathi hoon. "
                "Aap mujhe apni kaam se judi problem bata sakte hain — "
                "jaise payment nahi mili, account block ho gaya, ya koi aur issue."
            ),
            "tools_called": [],
        }

    return {
        "text": (
            "Main aapki baat sun raha hoon. "
            "Kripya apni problem detail mein batayein — "
            "kya hua, kab hua, aur kitna amount involved hai."
        ),
        "tools_called": [],
        "error": "llm_key_not_configured",
    }
