from dataclasses import dataclass
from functools import lru_cache
import time
from groq import Groq
from sentence_transformers import SentenceTransformer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from models.rag import DocChunk, Document
from services.guardrails import apply_guardrails
from services.intent_router import classify_intent
from services.weather import get_weather_forecast

FALLBACK_ANSWER = "मला या प्रश्नाची खात्रीशीर माहिती माझ्याकडे नाही. कृपया तुमच्या जवळच्या KVK किंवा कृषी अधिकाऱ्याशी संपर्क साधा."

MODULE_PLACEHOLDERS = {
    "mandi": "आजचे थेट मंडी भाव सेवा लवकरच जोडली जाणार आहे. तोपर्यंत जवळच्या APMC बाजारातून दर तपासावेत.",
    "yojana": "योजना शोधक (Yojana Finder) लवकरच जोडले जाणार आहे. अधिकृत माहितीसाठी महाडीबीटी (mahadbt.maharashtra.gov.in) किंवा जवळच्या CSC केंद्रावर तपासा.",
    "diary": "आवाजावरून खर्च नोंद (Farm Diary) लवकरच जोडले जाणार आहे.",
}


@dataclass
class RetrievedChunk:
    content: str
    document_title: str
    source_org: str
    page: int | None
    similarity: float


@lru_cache(maxsize=1)
def _get_embedder() -> SentenceTransformer:
    return SentenceTransformer(settings.embed_model)


def _get_groq_client() -> Groq:
    if not settings.groq_api_key:
        raise RuntimeError("GROQ_API_KEY is not configured in .env")
    return Groq(api_key=settings.groq_api_key)


def embed_text(text: str) -> list[float]:
    model = _get_embedder()
    return model.encode(text, normalize_embeddings=True).tolist()


def _safe_weather_summary(district: str | None) -> tuple[str | None, dict | None]:
    if not district:
        return None, None
    try:
        w = get_weather_forecast(district)
        t = w["today"]
        a = w["advisory"]
        summary = (
            f"जिल्हा {w['district']} (आज {t['date']}): तापमान {t['temp_min_c']}°C ते {t['temp_max_c']}°C, "
            f"पाऊस {t['rain_mm']} मिमी (शक्यता {t['rain_prob_pct']}%), वारा {t['wind_max_kmh']} किमी/तास. "
            f"फवारणी सल्ला: {a['spray_advice_mr']} दुष्काळ धोका: {a['drought_risk_mr']}."
        )
        return summary, w
    except Exception:
        return None, None


def retrieve_chunks(
    db: Session,
    query: str,
    crop: str | None = None,
    district: str | None = None,
    top_k: int = 5,
) -> list[RetrievedChunk]:
    query_vec = embed_text(query)
    distance_expr = DocChunk.embedding.cosine_distance(query_vec)

    stmt = (
        select(DocChunk, Document, (1 - distance_expr).label("similarity"))
        .join(Document, DocChunk.document_id == Document.id)
        .order_by(distance_expr)
        .limit(top_k)
    )

    if crop:
        stmt = stmt.where((DocChunk.crop == crop) | (DocChunk.crop.is_(None)))
    if district:
        stmt = stmt.where((DocChunk.district == district) | (DocChunk.district.is_(None)))

    rows = db.execute(stmt).all()
    results: list[RetrievedChunk] = []
    for chunk, doc, sim in rows:
        if sim >= settings.rag_similarity_threshold:
            results.append(
                RetrievedChunk(
                    content=chunk.content,
                    document_title=doc.title,
                    source_org=doc.source_org,
                    page=chunk.page,
                    similarity=float(sim),
                )
            )
    return results


def answer_question(
    db: Session,
    question: str,
    crop: str | None = None,
    district: str | None = None,
    chat_history: list[dict] | None = None,
) -> dict:
    started = time.perf_counter()
    intent = classify_intent(question)

    def _finish(payload: dict) -> dict:
        payload["intent"] = intent
        payload["latency_ms"] = int((time.perf_counter() - started) * 1000)
        return payload

    # 1. Direct Weather intent -> Live Open-Meteo answer
    if intent == "weather":
        summary, raw = _safe_weather_summary(district or "Latur")
        if summary and raw:
            t = raw["today"]
            a = raw["advisory"]
            answer = (
                f"🌤️ **{raw['district']} आजचे हवामान ({t['date']})**\n"
                f"- तापमान: {t['temp_min_c']}°C ते {t['temp_max_c']}°C\n"
                f"- पाऊस: {t['rain_mm']} मिमी (शक्यता: {t['rain_prob_pct']}%)\n"
                f"- कमाल वारा: {t['wind_max_kmh']} किमी/तास\n"
                f"- **फवारणी सल्ला:** {a['spray_advice_mr']}\n"
                f"- **दुष्काळ धोका:** {a['drought_risk_mr']}"
            )
            return _finish(
                {
                    "answer": answer,
                    "sources": [
                        {
                            "title": f"Open-Meteo Live Weather ({raw['district']})",
                            "source_org": "Open-Meteo",
                            "page": None,
                            "similarity": 1.0,
                        }
                    ],
                    "disclaimer": None,
                    "blocked": False,
                }
            )

    # 2. Placeholder intents (mandi / yojana / diary)
    if intent in MODULE_PLACEHOLDERS:
        return _finish(
            {
                "answer": MODULE_PLACEHOLDERS[intent],
                "sources": [],
                "disclaimer": None,
                "blocked": False,
            }
        )

    # 3. Default: Crop Advisory RAG (with live weather + last 4 turns memory)
    chunks = retrieve_chunks(db, question, crop=crop, district=district)

    if not chunks:
        return _finish(
            {
                "answer": FALLBACK_ANSWER,
                "sources": [],
                "disclaimer": None,
                "blocked": False,
            }
        )

    context_blocks = []
    sources = []
    for idx, ch in enumerate(chunks, start=1):
        page_str = f"पान {ch.page}" if ch.page else ""
        context_blocks.append(f"[{idx}] ({ch.document_title}, {ch.source_org} {page_str}):\n{ch.content}")
        sources.append(
            {
                "title": ch.document_title,
                "source_org": ch.source_org,
                "page": ch.page,
                "similarity": round(ch.similarity, 3),
            }
        )

    weather_summary, _ = _safe_weather_summary(district)
    weather_block = f"\nआजचे थेट हवामान:\n{weather_summary}\n" if weather_summary else ""

    history_block = ""
    if chat_history:
        lines = []
        for turn in chat_history[-4:]:
            role_label = "शेतकरी" if turn["role"] == "user" else "सहाय्यक"
            lines.append(f"{role_label}: {turn['text'][:300]}")
        history_block = "\nमागील संभाषण (Follow-up संदर्भासाठी):\n" + "\n".join(lines) + "\n"

    prompt = (
        "तू 'मराठवाडा किसान सहाय्यक' आहेस. शेतकऱ्यांना सोप्या, स्पष्ट मराठीत मदत कर.\n"
        "नियम:\n"
        "1. फक्त खाली दिलेल्या संदर्भावरून (Context) उत्तर दे. स्वतःच्या मनाने माहिती जोडू नकोस.\n"
        "2. संदर्भात उत्तर नसेल तर स्पष्टपणे 'मला माहिती नाही' असे सांग.\n"
        "3. लहान वाक्ये आणि मुद्देसूद (step-wise) उत्तर दे.\n"
        "4. औषधाचे प्रमाण आणि युनिट (एकरी / हेक्टरी / प्रति 10 लिटर पाणी) संदर्भात जसे दिले आहे तसेच अचूक लिही; युनिट स्वतःहून बदलू नकोस.\n\n"
        f"शेतकरी संदर्भ: पीक = {crop or 'सामान्य'}, जिल्हा = {district or 'मराठवाडा'}\n"
        f"{weather_block}"
        f"{history_block}\n"
        "संदर्भ (Context):\n" + "\n\n".join(context_blocks) + "\n\n"
        f"शेतकऱ्याचा प्रश्न: {question}\n"
        "मराठीत उत्तर:"
    )

    client = _get_groq_client()
    response = client.chat.completions.create(
        model=settings.groq_llm_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    raw_answer = response.choices[0].message.content.strip()
    guarded = apply_guardrails(question, raw_answer)

    return _finish(
        {
            "answer": guarded["answer"],
            "sources": sources,
            "disclaimer": guarded["disclaimer"],
            "blocked": guarded["blocked"],
        }
    )
