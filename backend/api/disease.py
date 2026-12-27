"""Crop Disease Diagnosis Agent API (Vision + Differential Analyzer + RAG + Guardrails)."""

import mimetypes
from pathlib import Path
import sys
import tempfile
from fastapi import APIRouter, File, Form, UploadFile
from groq import Groq

from pydantic import BaseModel

from app.config import settings
from services.crop_doctor import _format_verified_medicines, match_verified_disease, run_crop_doctor
from services.disease_validator import validate_diagnosis_output
from services.medicine_verifier import verify_medicines_for_disease
from services.weather import get_weather_forecast
from services.guardrails import apply_guardrails
from services.vision import analyze_leaf_image

SKILL_SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "crop-disease-diagnosis" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

from diagnose import diagnose, format_marathi, get_next_question  # noqa: E402
from image_check import check_image  # noqa: E402

router = APIRouter(prefix="/disease", tags=["disease"])

SUPPORTED_CROPS = [
    {"id": "cotton", "name_mr": "कापूस"},
    {"id": "soybean", "name_mr": "सोयाबीन"},
    {"id": "tur", "name_mr": "तूर"},
    {"id": "chickpea", "name_mr": "हरभरा"},
    {"id": "sorghum", "name_mr": "ज्वारी"},
    {"id": "onion", "name_mr": "कांदा"},
    {"id": "tomato", "name_mr": "टोमॅटो"},
    {"id": "chilli", "name_mr": "मिरची"},
]

LANGUAGE_LABELS = {"mr": "Marathi", "hi": "Hindi", "en": "English"}


def _translate_report(report_mr: str, language: str) -> str:
    if language == "mr" or not settings.groq_api_key:
        return report_mr
    target = LANGUAGE_LABELS.get(language, "English")
    try:
        client = Groq(api_key=settings.groq_api_key)
        resp = client.chat.completions.create(
            model=settings.groq_llm_model,
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Translate this agricultural diagnosis report accurately into simple {target}. "
                        "Keep headings, bullets, source names, and safety warnings intact. "
                        "Do not add any pesticide doses.\n\n" + report_mr
                    ),
                }
            ],
            temperature=0.1,
            max_tokens=900,
        )
        return (resp.choices[0].message.content or report_mr).strip()
    except Exception:
        return report_mr


@router.get("/crops")
def list_supported_crops():
    return {"crops": SUPPORTED_CROPS}


@router.post("/predict")
async def predict_disease(
    crop: str = Form(default=""),
    symptoms: str = Form(default=""),
    location: str = Form(default=""),
    crop_stage: str = Form(default=""),
    spread_area: str = Form(default=""),
    duration: str = Form(default=""),
    irrigation: str = Form(default=""),
    language: str = Form(default="mr"),
    image: UploadFile | None = File(default=None),
):
    lang = language if language in LANGUAGE_LABELS else "mr"
    image_result = None
    vision_result = None
    image_bytes = None
    mime_type = "image/jpeg"

    if image is not None and image.filename:
        suffix = Path(image.filename).suffix.lower() or ".jpg"
        mime_type = image.content_type or mimetypes.guess_type(image.filename)[0] or "image/jpeg"
        image_bytes = await image.read()
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(image_bytes)
            tmp_path = Path(tmp.name)
        try:
            image_result = check_image(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
        if not image_result.get("ok"):
            return {
                "needs_followup": True,
                "next_question": image_result.get("reason", "कृपया स्पष्ट फोटो पुन्हा अपलोड करा."),
                "image_check": image_result,
            }

    collected = {
        "crop": crop.strip(),
        "symptoms": symptoms.strip(),
        "location": location.strip(),
        "crop_stage": crop_stage.strip(),
        "spread_area": spread_area.strip(),
        "duration": duration.strip(),
        "irrigation": irrigation.strip(),
    }

    # Vision step: analyze image + auto-detect crop if not provided.
    if image_bytes:
        try:
            vision_result = analyze_leaf_image(
                image_bytes=image_bytes,
                mime_type=mime_type,
                crop=collected["crop"] or "unknown",
                language=lang,
            )
            detected_crop = (vision_result.get("detected_crop") or "").strip().lower()
            if not collected["crop"] and detected_crop and detected_crop != "unknown":
                collected["crop"] = detected_crop

            detected_symptoms = (vision_result.get("observed_symptoms") or "").strip()
            if detected_symptoms and not collected["symptoms"]:
                collected["symptoms"] = detected_symptoms
            elif detected_symptoms:
                collected["symptoms"] = f"{collected['symptoms']} | फोटो निरीक्षण: {detected_symptoms}"
        except Exception as exc:
            vision_result = {"error": f"Vision analysis unavailable: {exc}"}

    # Ask ONE missing question at a time if crop or symptoms are still unknown.
    if not collected["crop"] or not collected["symptoms"]:
        next_q = get_next_question(collected)
        return {
            "needs_followup": True,
            "next_question": next_q,
            "image_check": image_result,
            "vision": vision_result,
        }

    # RAG Knowledge step (exact crop-filtered references + treatments).
    result = diagnose(
        crop=collected["crop"],
        symptoms=collected["symptoms"],
        location=collected["location"] or None,
        crop_stage=collected["crop_stage"] or None,
        spread_area=collected["spread_area"] or None,
        duration=collected["duration"] or None,
    )

    # Disease Analyzer step: ONLY allow verified ICAR/CICR/CIBRC disease names (block 'Fusarium Spot', 'Blackshoth', etc.).
    doctor_match = match_verified_disease(collected["crop"], symptoms=collected["symptoms"])
    if vision_result and vision_result.get("top_diseases"):
        top_list = vision_result["top_diseases"]
        verified_vision_names = []
        for d in top_list:
            nm = d.get("name", "")
            chk = match_verified_disease(collected["crop"], candidate_name=nm, symptoms=collected["symptoms"])
            if chk["verified"] and not chk["unverified_ai_name"]:
                verified_vision_names.append(f"{chk['disease']['disease_name_mr']} ({chk['disease']['disease_name_en']})")

        if verified_vision_names:
            result["possible_issue"] = verified_vision_names[0]
            result["differential_issues"] = list(dict.fromkeys(verified_vision_names[1:] + result.get("differential_issues", [])))
        elif doctor_match["verified"]:
            d_obj = doctor_match["disease"]
            result["possible_issue"] = f"{d_obj['disease_name_mr']} ({d_obj['disease_name_en']})"
        if vision_result.get("confidence_level"):
            result["confidence"] = vision_result["confidence_level"]

    if vision_result and vision_result.get("plant_part"):
        result["plant_part"] = vision_result["plant_part"]

    # Format + Output Validation + Safety Validator + Optional Language Output.
    result, validation_notes = validate_diagnosis_output(result)
    formatted_mr = format_marathi(result)

    # Stage 4: Agricultural Research Agent (live weather spray advisory + verified CIBRC/PPQS lookup).
    weather_note = ""
    if collected["location"]:
        try:
            w = get_weather_forecast(collected["location"])
            weather_note = (
                f"\n\nहवामान व फवारणी वेळ ({w['district']}):\n"
                f"- आज: {w['today']['temp_min_c']}–{w['today']['temp_max_c']}°C | "
                f"पाऊस: {w['today']['rain_mm']} मिमी | वारा: {w['today']['wind_max_kmh']} किमी/तास\n"
                f"- सल्ला: {w['advisory']['spray_advice_mr']}"
            )
        except Exception:
            weather_note = ""

    # Stage 5: Medicine Recommendation Agent (strict 9-field verification via medicine_verifier).
    verified_disease_name = None
    verified_meds = []
    advisory_only = []
    if doctor_match["verified"]:
        d_obj = doctor_match["disease"]
        verified_disease_name = f"{d_obj['disease_name_mr']} ({d_obj['disease_name_en']})"
        disease_display = d_obj["disease_name_en"]
        crop_display = d_obj["crop"]
        verification = verify_medicines_for_disease(crop_display, disease_display, max_results=3)
        verified_meds = verification["verified_medicines"]
        advisory_only = verification["advisory_only"]
    else:
        disease_display = result.get("possible_issue", "अज्ञात रोग")
        crop_display = collected["crop"]

    if verified_meds:
        med_lines = []
        for idx, m in enumerate(verified_meds, start=1):
            label_tag = "मुख्य अधिकृत पर्याय" if idx == 1 else "पर्यायी अधिकृत पर्याय"
            med_lines.append(
                f"{idx}. [{label_tag}] {m['product_name']} ({m['formulation']})\n"
                f"   - सक्रिय घटक: {m['active_ingredient']}\n"
                f"   - किती प्रमाणात: {m['dosage']}\n"
                f"   - किती पाण्यात: {m['water_quantity']}\n"
                f"   - कधी / कोणत्या अवस्थेत: {m['timing_stage']}\n"
                f"   - किती वेळा व अंतर: {m['spray_frequency']} | {m['spray_interval']}\n"
                f"   - फवारणीची पद्धत: {m['application']}\n"
                f"   - सुरक्षितता व प्रतीक्षा कालावधी: {m['precautions']} | {m['waiting_period']}\n"
                f"   - अधिकृत स्रोत: {m['source']} ({m['reference_date']})"
            )
        advisory_note = ""
        if advisory_only:
            adv_names = ", ".join(a["product_name"] for a in advisory_only)
            advisory_note = (
                f"\n\nटीप (संशोधन सल्ला वेगळा): {adv_names} हे केवळ ICAR संशोधन सल्ल्यात नमूद आहे; "
                "स्वतंत्र CIBRC लेबल पुष्टी आवश्यक आहे."
            )
        med_section = (
            "\n\nAI Crop Doctor – औषध व्यवस्थापन (पडताळलेले पर्याय)\n"
            "*निदान अद्याप संभाव्य (मध्यम विश्वास) असल्याने फवारणीपूर्वी KVK कडून खात्री व बाटलीवरील लेबल तपासणे आवश्यक आहे.*\n\n"
            + "\n\n".join(med_lines)
            + advisory_note
        )
    else:
        med_section = (
            "\n\nAI Crop Doctor – औषध व्यवस्थापन\n"
            "पडताळणी आवश्यक\n"
            f"संभाव्य रोग: {disease_display}\n\n"
            f"या रोगासाठी {crop_display.title()} पिकावर वापरता येणाऱ्या औषधांची अधिकृत मंजुरी, उत्पादनाचे लेबल आणि डोस पडताळणे आवश्यक आहे.\n\n"
            "त्यामुळे सध्या कोणतेही विशिष्ट औषध किंवा डोस सुचवले जात नाही.\n\n"
            "पुढील कृती: संबंधित कृषी विद्यापीठ किंवा KVK कडून निदान आणि औषधाची खात्री करा."
        )

    formatted_mr += weather_note + med_section

    guarded = apply_guardrails(collected["symptoms"], formatted_mr)
    final_report = _translate_report(guarded["answer"], lang)

    return {
        "needs_followup": False,
        "language": lang,
        "next_followup_optional": get_next_question(collected),
        "result": result,
        "verified_disease": verified_disease_name,
        "medicine_verification_required": len(verified_meds) == 0,
        "approved_medicines": verified_meds,
        "advisory_only_medicines": advisory_only,
        "validation_notes": validation_notes,
        "vision": vision_result,
        "formatted_report": final_report,
        "formatted_mr": guarded["answer"],
        "disclaimer": guarded["disclaimer"],
        "blocked": guarded["blocked"],
        "image_check": image_result,
    }


class CropDoctorRequest(BaseModel):
    crop: str
    symptoms: str = ""
    candidate_disease: str = ""
    crop_stage: str = ""
    spread_area: str = ""
    both_sides_checked: bool = False
    confirm_diagnosis: bool = False
    location: str = ""


@router.post("/doctor")
def crop_doctor_endpoint(payload: CropDoctorRequest):
    """Confirmation-gated Diagnosis -> Approved CIBRC/ICAR Medicine endpoint."""
    res = run_crop_doctor(
        crop=payload.crop,
        symptoms=payload.symptoms,
        candidate_disease=payload.candidate_disease,
        crop_stage=payload.crop_stage,
        spread_area=payload.spread_area,
        both_sides_checked=payload.both_sides_checked,
        confirm_diagnosis=payload.confirm_diagnosis,
        location=payload.location,
    )
    guarded = apply_guardrails(payload.symptoms or payload.candidate_disease, res["report_mr"])
    res["report_mr"] = guarded["answer"]
    res["blocked"] = guarded["blocked"]
    return res


class VerifyMedicineRequest(BaseModel):
    crop: str
    disease: str


@router.post("/verify-medicine")
def verify_medicine_endpoint(payload: VerifyMedicineRequest):
    """Agricultural Medicine Verification Agent (9-field strict verification)."""
    return verify_medicines_for_disease(crop=payload.crop, disease=payload.disease, max_results=3)
