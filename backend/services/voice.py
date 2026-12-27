"""Speech-to-Text (STT) service using Groq Whisper for Marathi farming queries."""

import hashlib
import io
from pathlib import Path
import re
from groq import Groq
from gtts import gTTS

from app.config import settings

TTS_CACHE_DIR = Path(__file__).resolve().parents[1] / "cache" / "tts"

# Domain glossary prompt helps Whisper recognize Marathwada farming terms accurately.
MARATHI_AGRI_PROMPT = (
    "सोयाबीन, कापूस, तूर, हरभरा, ज्वारी, ऊस, कांदा, हळद, मोसंबी, डाळिंब, "
    "मावा, पांढरी माशी, तांबेरा, कुजणे, करपा, अळी, फवारणी, खत, युरिया, डीएपी, "
    "पेरणी, पाणी नियोजन, फुलोरा, शेंगा, तुषार सिंचन, ठिबक सिंचन, मराठवाडा, लातूर, जालना."
)

# Light post-processing glossary for common phonetic misspellings.
GLOSSARY_FIXES = {
    "soyabin": "सोयाबीन",
    "soyabean": "सोयाबीन",
    "dap": "डीएपी",
    "DAP": "डीएपी",
    "urea": "युरिया",
}


def _get_groq_client() -> Groq:
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not configured in .env")
    return Groq(api_key=settings.groq_api_key)


def apply_glossary_fixes(text: str) -> str:
    cleaned = text.strip()
    for wrong, right in GLOSSARY_FIXES.items():
        cleaned = cleaned.replace(wrong, right)
    return cleaned


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "audio.webm",
    language: str = "mr",
) -> dict:
    """Transcribe Marathi/Hindi/English audio using Groq Whisper."""
    if not audio_bytes:
        raise ValueError("Empty audio file")

    client = _get_groq_client()
    audio_file = io.BytesIO(audio_bytes)
    audio_file.name = filename or "audio.webm"

    transcription = client.audio.transcriptions.create(
        file=(audio_file.name, audio_file.read()),
        model=settings.groq_stt_model,
        language=language,
        prompt=MARATHI_AGRI_PROMPT,
        response_format="json",
        temperature=0.0,
    )

    raw_text = transcription.text if hasattr(transcription, "text") else str(transcription)
    fixed_text = apply_glossary_fixes(raw_text)

    return {
        "text": fixed_text,
        "language": language,
        "model": settings.groq_stt_model,
    }


def _clean_text_for_tts(text: str) -> str:
    cleaned = re.sub(r"[*_`#>-]+", " ", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:1000]


def synthesize_speech(text: str, language: str = "mr") -> Path:
    """Convert Marathi text to MP3 with SHA-256 disk cache."""
    clean = _clean_text_for_tts(text)
    if not clean:
        raise ValueError("Text is empty.")

    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_key = hashlib.sha256(f"{language}:{clean}".encode("utf-8")).hexdigest()[:24]
    out_path = TTS_CACHE_DIR / f"{cache_key}.mp3"

    if not out_path.exists():
        tts = gTTS(text=clean, lang=language, slow=False)
        tts.save(str(out_path))

    return out_path
