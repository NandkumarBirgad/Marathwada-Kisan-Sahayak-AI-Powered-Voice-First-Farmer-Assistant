"""Confirmation-Gated AI Crop Doctor service.

Strict Pipeline:
1. Disease Registry Check (rejects unverified AI names like 'Fusarium Leaf Spot' on cotton).
2. Evidence & Confirmation Gate (blocks medicine until crop, symptoms, crop_stage, spread_area, and confirmation are met).
3. Approved Medicine Lookup (ONLY CIBRC/ICAR/VNMKV catalog entries).
4. Final Treatment Report in Marathi with source citations & PPE precautions.
"""

import json
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "approved_medicines.json"

CROP_ALIASES = {
    "cotton": "cotton",
    "kapus": "cotton",
    "कापूस": "cotton",
    "soybean": "soybean",
    "soyabean": "soybean",
    "सोयाबीन": "soybean",
    "tur": "tur",
    "pigeonpea": "tur",
    "तूर": "tur",
    "chickpea": "chickpea",
    "gram": "chickpea",
    "हरभरा": "chickpea",
    "sorghum": "sorghum",
    "jowar": "sorghum",
    "ज्वारी": "sorghum",
}

UNVERIFIED_NAME_BLOCKLIST = {
    "fusarium leaf spot",
    "fusarium spot",
    "फुगे स्पॉट",
    "फ्युझेरियम स्पॉट",
}


def _load_catalog() -> list[dict]:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    return data.get("diseases", [])


def normalize_crop(crop: str) -> str:
    return CROP_ALIASES.get(crop.strip().lower(), crop.strip().lower())


def match_verified_disease(crop: str, candidate_name: str = "", symptoms: str = "") -> dict:
    """Validate disease candidate strictly against the approved ICAR/CICR/CIBRC catalog."""
    norm_crop = normalize_crop(crop)
    cand_l = candidate_name.strip().lower()

    # Explicitly reject known hallucinated/unverified AI disease names.
    if cand_l and any(bad in cand_l for bad in UNVERIFIED_NAME_BLOCKLIST):
        return {
            "verified": False,
            "unverified_ai_name": True,
            "reason_mr": (
                f"'{candidate_name}' या नावाची अधिकृत पुष्टी आपल्या ICAR-CICR / VNMKV "
                "संदर्भ यादीतून होत नाही. त्यामुळे औषधाची शिफारस थांबवली आहे."
            ),
            "disease": None,
            "candidates": [],
        }

    crop_diseases = [d for d in _load_catalog() if d["crop"] == norm_crop]
    if not crop_diseases:
        return {
            "verified": False,
            "unverified_ai_name": False,
            "reason_mr": f"'{crop}' पिकासाठी अधिकृत मंजूर औषध यादी अद्याप जोडलेली नाही.",
            "disease": None,
            "candidates": [],
        }

    # Exact alias match first.
    if cand_l:
        for d in crop_diseases:
            if cand_l == d["disease_id"] or any(alias in cand_l or cand_l in alias for alias in d["aliases"]):
                return {
                    "verified": True,
                    "unverified_ai_name": False,
                    "disease": d,
                    "candidates": [d["disease_name_en"]],
                }

    # Symptom keyword scoring (keeps differential candidates visible!).
    sym_l = symptoms.lower()
    scored = []
    for d in crop_diseases:
        hits = sum(1 for kw in d["symptom_keywords"] if kw in sym_l)
        if hits > 0:
            scored.append((hits, d))
    scored.sort(key=lambda x: x[0], reverse=True)

    if not scored:
        return {
            "verified": False,
            "unverified_ai_name": False,
            "reason_mr": "लक्षणांवरून एकाच रोगाची खात्रीशीर ओळख झाली नाही. कृपया अधिक माहिती किंवा स्पष्ट फोटो द्या.",
            "disease": None,
            "candidates": [],
        }

    return {
        "verified": True,
        "unverified_ai_name": False,
        "disease": scored[0][1],
        "candidates": [item[1]["disease_name_en"] for item in scored[:3]],
    }


NO_VERIFIED_MEDICINE_MSG = (
    "या रोगासाठी सध्या अधिकृत पडताळलेली रासायनिक शिफारस उपलब्ध नाही. "
    "कृपया जवळच्या KVK किंवा कृषी तज्ज्ञांचा सल्ला घ्या.\n"
    "(Verified chemical recommendation is not currently available. "
    "Please consult the nearest KVK or agricultural expert.)"
)


def _format_verified_medicines(meds: list[dict], crop: str, disease_name: str) -> str:
    if not meds:
        return NO_VERIFIED_MEDICINE_MSG

    lines = []
    for idx, m in enumerate(meds, start=1):
        prio = f"[{m['priority']}] " if m.get("priority") else ""
        when_use = f"\n   - कधी वापरावे: {m['when_to_use_mr']}" if m.get("when_to_use_mr") else ""
        brands = (
            f"\n   - बाजारातील उदाहरणे (फक्त उदाहरणासाठी): {', '.join(m['example_brands'])}"
            if m.get("example_brands")
            else ""
        )
        label_claim = m.get("label_claim") or f"{crop} — {disease_name}"
        ref_date = m.get("reference_date") or "अधिकृत लेबल तपासा"
        lines.append(
            f"{idx}. **{prio}{m['product_name']}** ({m['medicine_type']})"
            f"{when_use}"
            f"{brands}\n"
            f"   - सक्रिय घटक (Active Ingredient): {m['active_ingredient']}\n"
            f"   - अधिकृत लेबल दावा (Crop & Disease): {label_claim}\n"
            f"   - मंजूर डोस: {m['dosage']}\n"
            f"   - वापरण्याची पद्धत: {m['application']}\n"
            f"   - सुरक्षितता काळजी (PPE): {m['precautions']}\n"
            f"   - प्रतीक्षा कालावधी: {m['waiting_period']}\n"
            f"   - अधिकृत स्रोत व दिनांक: {m['source']} (संदर्भ: {ref_date})"
        )
    return "\n\n".join(lines)


def _missing_evidence_question(
    crop: str,
    symptoms: str,
    crop_stage: str,
    spread_area: str,
    both_sides_checked: bool,
) -> str | None:
    if not crop:
        return "तुमचे पीक कोणते आहे? (उदा. कापूस, सोयाबीन)"
    if not symptoms:
        return "पानांवर नेमकी कोणती लक्षणे दिसत आहेत?"
    if not crop_stage:
        return "पीक सध्या किती दिवसांचे किंवा कोणत्या अवस्थेत आहे? (उदा. वाढ, फुलोरा, शेंगा भरणे)"
    if not spread_area:
        return "हा रोग शेतात किती क्षेत्रात किंवा किती झाडांवर पसरला आहे?"
    if not both_sides_checked:
        return "पानाच्या वरच्या आणि खालच्या दोन्ही बाजूंची लक्षणे तपासली आहेत का?"
    return None


def run_crop_doctor(
    crop: str,
    symptoms: str = "",
    candidate_disease: str = "",
    crop_stage: str = "",
    spread_area: str = "",
    both_sides_checked: bool = False,
    confirm_diagnosis: bool = False,
    location: str = "",
) -> dict:
    """Execute the confirmation-gated diagnosis-to-medicine workflow."""
    match = match_verified_disease(crop, candidate_name=candidate_disease, symptoms=symptoms)

    # Gate 1: Reject unverified / unknown disease names -> NO medicine.
    if not match["verified"]:
        return {
            "diagnosis_confirmed": False,
            "medicine_recommended": False,
            "unverified_ai_name": match["unverified_ai_name"],
            "next_question": "कृपया पानाच्या दोन्ही बाजूंचा स्पष्ट फोटो घ्या आणि जवळच्या KVK कडून रोगाची खात्री करून घ्या.",
            "message_mr": match["reason_mr"],
            "medicines": [],
            "report_mr": (
                f"⚠️ **निदान थांबवले (औषध सुचवलेले नाही)**\n\n"
                f"{match['reason_mr']}\n\n"
                "**पुढील पाऊल:** स्पष्ट फोटो घ्या किंवा जवळच्या **KVK / कृषी अधिकाऱ्याकडून** रोगाची खात्री करा."
            ),
        }

    disease = match["disease"]

    # Gate 2: Require complete field evidence before recommending any medicine.
    missing_q = _missing_evidence_question(crop, symptoms, crop_stage, spread_area, both_sides_checked)
    if missing_q:
        return {
            "diagnosis_confirmed": False,
            "medicine_recommended": False,
            "possible_disease": f"{disease['disease_name_mr']} ({disease['disease_name_en']})",
            "compare_candidates": match["candidates"],
            "next_question": missing_q,
            "medicines": [],
            "source_ref": disease["source_ref"],
            "report_mr": (
                f"🔍 **संभाव्य रोग:** {disease['disease_name_mr']} ({disease['disease_name_en']})\n"
                f"*(औषध सांगण्यापूर्वी आणखी माहिती हवी आहे)*\n\n"
                f"**पुढील प्रश्न:** {missing_q}"
            ),
        }

    # Gate 3: Require explicit confirmation before releasing chemical medicines.
    if not confirm_diagnosis:
        return {
            "diagnosis_confirmed": False,
            "medicine_recommended": False,
            "possible_disease": f"{disease['disease_name_mr']} ({disease['disease_name_en']})",
            "compare_candidates": match["candidates"],
            "next_question": "ही लक्षणे वरील संभाव्य रोगाशी जुळत असल्याची खात्री आहे का? (होय केल्यास मंजूर औषध यादी दाखवतो)",
            "medicines": [],
            "source_ref": disease["source_ref"],
            "report_mr": (
                f"📋 **निदान पडताळणी (Confirmation Gate)**\n"
                f"- पीक: {disease['crop']}\n"
                f"- संभाव्य रोग: **{disease['disease_name_mr']} ({disease['disease_name_en']})**\n"
                f"- तुलना केलेले रोग: {', '.join(match['candidates'])}\n"
                f"- स्रोत: {disease['source_ref']}\n\n"
                "👉 *कृपया खात्री करा (`confirm_diagnosis=true`)* — त्यानंतरच या रोगासाठी **CIBRC/ICAR मंजूर औषध, डोस आणि काळजी** दाखवली जाईल."
            ),
        }

    # Gate 4: Confirmed! Build Final Treatment Report with approved CIBRC/ICAR medicines (Rule 8 if empty).
    meds = disease.get("approved_medicines") or []
    med_body = _format_verified_medicines(
        meds,
        crop=disease["crop"],
        disease_name=disease["disease_name_en"],
    )
    medicine_recommended = len(meds) > 0

    report = (
        f"🩺 **AI Crop Doctor — Final Treatment Report**\n"
        f"- **पीक:** {disease['crop']} ({location or 'मराठवाडा'})\n"
        f"- **अवस्था:** {crop_stage} | **प्रसार क्षेत्र:** {spread_area}\n"
        f"- **पडताळलेले निदान:** {disease['disease_name_mr']} ({disease['disease_name_en']})\n"
        f"- **तुलना केलेले रोग:** {', '.join(match['candidates'])}\n\n"
        f"### मंजूर औषधे व उपचार (अधिकृत शिफारशी)\n{med_body}\n\n"
        f"⚠️ **महत्त्वाची सूचना:** फवारणीपूर्वी बाटलीवरील अधिकृत लेबल तपासा आणि गरज असल्यास जवळच्या **KVK / कृषी अधिकाऱ्याचा** सल्ला घ्या."
    )

    return {
        "diagnosis_confirmed": True,
        "medicine_recommended": medicine_recommended,
        "verified_disease": f"{disease['disease_name_mr']} ({disease['disease_name_en']})",
        "compare_candidates": match["candidates"],
        "medicines": meds,
        "source_ref": disease["source_ref"],
        "report_mr": report,
    }
