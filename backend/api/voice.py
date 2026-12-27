from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from api.chat import SourceItem, get_recent_history, save_chat_pair
from app.db import get_db
from services.rag import answer_question
from services.voice import synthesize_speech, transcribe_audio

router = APIRouter(prefix="/voice", tags=["voice"])

MAX_AUDIO_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".webm", ".ogg", ".mp3", ".wav", ".m4a", ".mp4", ".flac"}


class STTResponse(BaseModel):
    text: str
    language: str
    model: str


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)
    language: str = Field(default="mr")


class VoiceAskResponse(BaseModel):
    message_id: int
    transcript: str
    answer: str
    sources: list[SourceItem]
    disclaimer: str | None = None
    blocked: bool = False
    intent: str | None = None
    latency_ms: int | None = None


async def _read_and_validate_audio(file: UploadFile) -> bytes:
    filename = file.filename or "audio.webm"
    ext = ("." + filename.rsplit(".", 1)[-1].lower()) if "." in filename else ""
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported audio format '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
        )
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413, detail="Audio file too large (max 10 MB).")
    return audio_bytes


@router.post("/stt", response_model=STTResponse)
async def speech_to_text(
    file: UploadFile = File(...),
    language: str = Form(default="mr"),
):
    audio_bytes = await _read_and_validate_audio(file)
    try:
        return transcribe_audio(audio_bytes, filename=file.filename or "audio.webm", language=language)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"STT failed: {exc}") from exc


@router.post("/ask", response_model=VoiceAskResponse)
async def voice_ask(
    file: UploadFile = File(...),
    crop: str | None = Form(default=None),
    district: str | None = Form(default=None),
    language: str = Form(default="mr"),
    db: Session = Depends(get_db),
):
    audio_bytes = await _read_and_validate_audio(file)
    try:
        stt = transcribe_audio(audio_bytes, filename=file.filename or "audio.webm", language=language)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"STT failed: {exc}") from exc

    transcript = stt["text"]
    if not transcript:
        raise HTTPException(status_code=422, detail="Could not hear any speech. Please speak again or type.")

    history = get_recent_history(db, crop=crop, limit=4)
    rag_result = answer_question(
        db=db,
        question=transcript,
        crop=crop,
        district=district,
        chat_history=history,
    )
    message_id = save_chat_pair(
        db=db,
        question=transcript,
        result=rag_result,
        crop=crop,
        district=district,
    )
    return VoiceAskResponse(message_id=message_id, transcript=transcript, **rag_result)


@router.post("/tts")
def text_to_speech(payload: TTSRequest):
    try:
        mp3_path = synthesize_speech(payload.text, language=payload.language)
        return FileResponse(mp3_path, media_type="audio/mpeg", filename="answer.mp3")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS failed: {exc}") from exc
