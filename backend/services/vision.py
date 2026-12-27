"""Vision service for crop identification & leaf/stem/fruit/root disease analysis."""

import base64
import json
import re
from groq import Groq

from app.config import settings

VISION_PROMPT = """तू 'मराठवाडा किसान सहाय्यक' मधील कृषी फोटो निरीक्षक आहेस.
दिलेला पिकाचा फोटो काळजीपूर्वक तपास आणि फक्त खालील JSON फॉरमॅटमध्येच उत्तर दे:
{{
  "detected_crop": "cotton किंवा soybean किंवा tur किंवा chickpea किंवा sorghum किंवा onion किंवा tomato किंवा chilli किंवा unknown",
  "plant_part": "leaf किंवा stem किंवा fruit किंवा root किंवा unknown",
  "observed_symptoms": "पानावर/खोडावर/फळावर स्पष्ट दिसणारी लक्षणे ({lang_name} मध्ये, 1-2 लहान वाक्ये)",
  "top_diseases": [
    {{"name": "संभाव्य रोगाचे नाव ({lang_name} + इंग्रजी)", "confidence": 0.0, "reason": "लक्षणांनुसार संक्षिप्त कारण ({lang_name} मध्ये)"}}
  ],
  "differential_note": "त्यासारखी दिसणारी इतर कारणे उदा. पोषण कमतरता, कीड नुकसान किंवा पाण्याचा ताण ({lang_name} मध्ये)",
  "confidence_level": "{conf_levels}"
}}

नियम:
1. दिलेले पीक: {crop} (अज्ञात असल्यास फोटोवरून detected_crop ओळखण्याचा प्रयत्न कर).
2. जास्तीत जास्त 3 संभाव्य रोग दे (सर्वात जास्त शक्यता पहिला).
3. कोणताही रोग 100% निश्चित घोषित करू नकोस.
4. कोणतेही कीटकनाशक किंवा बुरशीनाशकाचे नाव किंवा डोस सुचवू नकोस.
5. फोटो अस्पष्ट किंवा पीक नसल्यास confidence_level कमी ठेव आणि स्पष्ट कारण लिही.
6. फक्त वैध JSON परत कर (कोणताही अतिरिक्त मजकूर नको)."""

LANG_META = {
    "mr": ("मराठी", "कमी किंवा मध्यम किंवा जास्त"),
    "hi": ("हिंदी", "कम या मध्यम या अधिक"),
    "en": ("English", "Low or Medium or High"),
}


def _extract_json(text: str) -> dict:
    cleaned = text.strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        return {
            "detected_crop": "unknown",
            "plant_part": "unknown",
            "observed_symptoms": cleaned[:200],
            "top_diseases": [],
            "differential_note": "",
            "confidence_level": "कमी",
        }
    return json.loads(match.group(0))


def _build_prompt(crop: str, language: str) -> str:
    lang_name, conf_levels = LANG_META.get(language, LANG_META["mr"])
    return VISION_PROMPT.format(
        crop=crop or "unknown",
        lang_name=lang_name,
        conf_levels=conf_levels,
    )


def _analyze_with_groq(image_bytes: bytes, mime_type: str, crop: str, language: str) -> dict:
    client = Groq(api_key=settings.groq_api_key)
    b64 = base64.b64encode(image_bytes).decode("utf-8")
    prompt = _build_prompt(crop, language)

    response = client.chat.completions.create(
        model=settings.groq_vision_model,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64}"}},
                ],
            }
        ],
        temperature=0.1,
        max_tokens=650,
    )
    data = _extract_json(response.choices[0].message.content or "")
    data["provider"] = f"groq:{settings.groq_vision_model}"
    return data


def _analyze_with_gemini(image_bytes: bytes, mime_type: str, crop: str, language: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    prompt = _build_prompt(crop, language)
    response = client.models.generate_content(
        model=settings.gemini_vision_model,
        contents=[types.Part.from_bytes(data=image_bytes, mime_type=mime_type), prompt],
    )
    data = _extract_json(response.text or "")
    data["provider"] = f"gemini:{settings.gemini_vision_model}"
    return data


def analyze_leaf_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    crop: str = "unknown",
    language: str = "mr",
) -> dict:
    errors: list[str] = []

    if settings.groq_api_key:
        try:
            return _analyze_with_groq(image_bytes, mime_type, crop, language)
        except Exception as exc:
            errors.append(f"groq: {exc}")

    if settings.gemini_api_key:
        try:
            return _analyze_with_gemini(image_bytes, mime_type, crop, language)
        except Exception as exc:
            errors.append(f"gemini: {exc}")

    raise RuntimeError("No working vision provider available: " + " | ".join(errors))
