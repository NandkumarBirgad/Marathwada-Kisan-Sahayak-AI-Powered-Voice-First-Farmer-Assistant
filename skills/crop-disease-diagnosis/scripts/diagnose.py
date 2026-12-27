"""Crop Disease Diagnosis matcher & formatter with strict evidence-based guardrails."""

import argparse
import json
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parents[1]
INDEX_PATH = SKILL_ROOT / "scripts" / "knowledge_index.json"

FOLLOW_UP_ORDER = [
    ("crop", "तुमचे पीक कोणते आहे? (उदा. कापूस, सोयाबीन, तूर, हरभरा, ज्वारी)"),
    ("symptoms", "पानांवर, खोडावर किंवा फळावर नेमकी कोणती लक्षणे दिसत आहेत?"),
    ("location", "तुमचे पीक कोणत्या जिल्ह्यात / गावात आहे?"),
    ("crop_stage", "पीक सध्या किती दिवसांचे किंवा कोणत्या अवस्थेत आहे? (उदा. वाढ, फुलोरा, शेंगा भरणे)"),
    ("spread_area", "हा रोग शेतात किती क्षेत्रात किंवा किती झाडांवर पसरला आहे?"),
    ("duration", "ही लक्षणे किती दिवसांपासून दिसत आहेत?"),
    ("irrigation", "तुम्ही कोणती सिंचन पद्धत वापरता? (ठिबक, तुषार, पाटपाणी, की कोरडवाहू?)"),
]

CROP_FILE_MAP = {
    "cotton": "cotton-diseases.md",
    "kapus": "cotton-diseases.md",
    "कापूस": "cotton-diseases.md",
    "soybean": "soybean-diseases.md",
    "soyabean": "soybean-diseases.md",
    "सोयाबीन": "soybean-diseases.md",
    "onion": "onion-diseases.md",
    "kanda": "onion-diseases.md",
    "कांदा": "onion-diseases.md",
    "tomato": "tomato-diseases.md",
    "टोमॅटो": "tomato-diseases.md",
    "chilli": "chilli-diseases.md",
    "mirchi": "chilli-diseases.md",
    "मिरची": "chilli-diseases.md",
    "tur": "tur-diseases.md",
    "pigeonpea": "tur-diseases.md",
    "तूर": "tur-diseases.md",
    "chickpea": "chickpea-diseases.md",
    "gram": "chickpea-diseases.md",
    "harbhara": "chickpea-diseases.md",
    "हरभरा": "chickpea-diseases.md",
    "sorghum": "sorghum-diseases.md",
    "jowar": "sorghum-diseases.md",
    "ज्वारी": "sorghum-diseases.md",
}

# Category-specific rules prevent mixing foliar diseases with root/stem/virus diseases.
CATEGORY_DIFFERENTIALS = {
    "powdery_mildew": [
        "Downy Mildew – पानाच्या खालच्या बाजूला बुरशीसारखी वाढ आणि वरच्या बाजूला पिवळसर डाग.",
        "Whitefly / Mealybugs – कीटक किंवा त्यांचे पांढरे अवशेष पानावर दिसू शकतात.",
    ],
    "leaf_spot": [
        "इतर बुरशीजन्य किंवा जीवाणूजन्य पानांवरील ठिपके (Alternaria / Cercospora / Bacterial Blight).",
        "पोषण कमतरता किंवा कीड नुकसान – ज्यामुळे पानावर डाग पडू शकतात.",
    ],
    "yellowing_mosaic": [
        "रस शोषणाऱ्या किडींचा प्रादुर्भाव (मावा, तुडतुडे, पांढरी माशी).",
        "नत्र किंवा लोह कमतरता, किंवा पाण्याचा ताण / पाणी साचणे.",
    ],
    "root_wilt": [
        "खोडकिडी (खोडमाशी / चक्री भुंगा) ज्यामुळे झाड वरून वाळते.",
        "जास्त ओलावा किंवा पाण्याच्या ताणामुळे मुळांवर होणारा परिणाम.",
    ],
}

CATEGORY_INSPECTION_STEPS = {
    "powdery_mildew": [
        "पानाच्या वरच्या आणि खालच्या बाजूचा स्पष्ट फोटो घ्या.",
        "पांढरा बुरशीचा थर बोटाने पुसल्यावर निघतो का ते तपासा.",
        "रोग किती पानांवर आणि किती झाडांवर आहे ते सांगा.",
    ],
    "leaf_spot": [
        "पानाच्या दोन्ही बाजूंचा आणि डागांच्या जवळचा स्पष्ट फोटो घ्या.",
        "डाग फक्त खालच्या जुन्या पानांवर आहेत की वरच्या नवीन पानांवरही ते तपासा.",
        "रोग किती झाडांवर आणि किती क्षेत्रात पसरला आहे ते सांगा.",
    ],
    "yellowing_mosaic": [
        "पानाच्या खालच्या बाजूला मावा किंवा पांढरी माशी आहे का ते तपासा.",
        "संपूर्ण पान पिवळे आहे की पिवळे-हिरवे चट्टे (mosaic) आहेत ते पाहा.",
        "बाधित झाडे शेतात ठिकठिकाणी आहेत की एकाच भागात ते सांगा.",
    ],
    "root_wilt": [
        "बाधित झाडाचे खोड उभे कापून आत तपकिरी रेषा आहेत का ते तपासा.",
        "मुळे मजबूत व पांढरी आहेत की काळसर व कुजलेली आहेत ते पाहा.",
        "शेतात कोणत्या भागात पाणी साचून राहते का ते सांगा.",
    ],
}

# Only soil-borne root/wilt diseases receive Trichoderma/Pseudomonas by default.
CATEGORY_BIO_OPTIONS = {
    "root_wilt": [
        "Trichoderma viride / Pseudomonas fluorescens – केवळ मातीतून पसरणाऱ्या मुळकुज/मर रोगांसाठी प्रतिबंधात्मक म्हणून (तज्ज्ञांच्या सल्ल्याने).",
    ],
    "yellowing_mosaic": [
        "रस शोषणाऱ्या किडी/वाहक नियंत्रणासाठी पिवळे चिकट सापळे किंवा निंबोळी अर्क 5% (तज्ज्ञांच्या सल्ल्याने).",
    ],
    "leaf_spot": [],
    "powdery_mildew": [],
}


def detect_symptom_category(symptoms: str) -> str:
    s = symptoms.lower()
    if any(k in s for k in ("पावडर", "भुकटी", "पांढरा थर", "पांढऱ्या", "भुरी", "powdery", "mildew")):
        return "powdery_mildew"
    if any(k in s for k in ("मुळकुज", "कुज", "कोमेज", "मर", "वाळ", "root rot", "charcoal", "wilt")):
        return "root_wilt"
    if any(k in s for k in ("मोझॅक", "पिवळे चट्टे", "पिवळे पड", "yellow", "mosaic", "ymv")):
        return "yellowing_mosaic"
    if any(k in s for k in ("डाग", "ठिपके", "करपा", "तांबेरा", "spot", "blight", "rust")):
        return "leaf_spot"
    return "general"


def get_next_question(info: dict) -> str | None:
    """Ask only ONE missing question at a time."""
    for key, prompt_mr in FOLLOW_UP_ORDER:
        if not info.get(key):
            return prompt_mr
    return None


def _load_chunks() -> list[dict]:
    if not INDEX_PATH.exists():
        from build_index import build_index

        build_index()
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    return data.get("chunks", [])


def retrieve_references(crop: str, symptoms: str, category: str, top_k: int = 3) -> list[dict]:
    chunks = _load_chunks()
    crop_file = CROP_FILE_MAP.get(crop.strip().lower(), "")
    terms = [t.strip(".,?!।()").lower() for t in symptoms.split() if len(t.strip(".,?!।()")) >= 2]

    # Exclude incompatible disease sections (e.g., never match Root Rot/YMV for Powdery Mildew).
    excluded_terms: tuple[str, ...] = ()
    if category == "powdery_mildew":
        excluded_terms = ("yellow mosaic", "पिवळा मोझॅक", "root rot", "charcoal rot", "मुळकुज", "wilt", "मर रोग")
    elif category == "leaf_spot":
        excluded_terms = ("root rot", "charcoal rot", "मुळकुज", "yellow mosaic", "पिवळा मोझॅक")

    scored: list[tuple[int, dict]] = []
    for ch in chunks:
        src = ch["source"]
        section_l = ch["section"].lower()
        if crop_file and "crop-diseases/" in src and crop_file not in src:
            continue
        if excluded_terms and any(ex in section_l for ex in excluded_terms):
            continue

        text_l = ch["content"].lower()
        score = 0
        if crop_file and crop_file in src:
            score += 4
        if category == "powdery_mildew" and any(k in section_l for k in ("भुरी", "powdery", "mildew")):
            score += 8
        elif category == "leaf_spot" and any(k in section_l for k in ("डाग", "ठिपके", "करपा", "तांबेरा", "spot", "blight", "rust")):
            score += 6
        elif category == "root_wilt" and any(k in section_l for k in ("मुळकुज", "मर", "rot", "wilt")):
            score += 6
        elif category == "yellowing_mosaic" and any(k in section_l for k in ("पिवळा", "मोझॅक", "yellow", "mosaic")):
            score += 6
        for term in terms:
            if term in text_l:
                score += 2
        if score > 0:
            scored.append((score, ch))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:top_k]]


def diagnose(
    crop: str,
    symptoms: str,
    location: str | None = None,
    crop_stage: str | None = None,
    spread_area: str | None = None,
    duration: str | None = None,
) -> dict:
    category = detect_symptom_category(symptoms)
    refs = retrieve_references(crop, symptoms, category, top_k=3)

    if not refs:
        return {
            "crop": crop,
            "symptom_category": category,
            "symptoms": symptoms,
            "possible_issue": "निश्चित ओळख उपलब्ध नाही",
            "differential_issues": CATEGORY_DIFFERENTIALS.get(category, []),
            "confidence": "कमी – अधिक तपासणी आवश्यक",
            "next_inspection": CATEGORY_INSPECTION_STEPS.get(
                category,
                ["स्पष्ट दिवसाच्या प्रकाशात पानाच्या दोन्ही बाजूंचा फोटो घ्या."],
            ),
            "recommendations": [
                "शेतात योग्य हवा खेळती राहील आणि पाण्याचा निचरा चांगला असेल याची काळजी घ्या.",
                "औषधाची निवड करण्यापूर्वी जवळच्या KVK किंवा अधिकृत कृषी तज्ज्ञांचा सल्ला घ्या.",
            ],
            "organic_options": [],
            "chemical_guidance": "अंदाजाने कोणतेही औषध किंवा डोस वापरू नका. तज्ज्ञांच्या तपासणीनंतरच नोंदणीकृत उत्पादन वापरा.",
            "sources": ["ICAR / संबंधित KVK"],
            "note": "हे प्राथमिक उदाहरण आहे; प्रत्यक्ष निदानासाठी फोटो आणि इतर माहिती आवश्यक आहे.",
        }

    top_section = refs[0]["section"]
    unique_sources = sorted({r["source"] for r in refs})
    management = (
        "शेतात योग्य हवा खेळती राहील आणि पाण्याचा निचरा चांगला असेल याची काळजी घ्या. "
        "औषधाची निवड करण्यापूर्वी KVK किंवा अधिकृत कृषी तज्ज्ञांचा सल्ला घ्या."
    )
    if spread_area:
        management = f"प्रसार क्षेत्र ({spread_area}) लक्षात घेऊन {management}"

    # Strictly cap confidence: never emit High ("जास्त") from photo/text alone.
    confidence = "मध्यम – अधिक तपासणी आवश्यक" if len(refs) >= 2 else "कमी – अधिक तपासणी आवश्यक"

    return {
        "crop": crop,
        "symptom_category": category,
        "location": location,
        "crop_stage": crop_stage,
        "spread_area": spread_area,
        "duration": duration,
        "symptoms": symptoms,
        "possible_issue": top_section,
        "differential_issues": CATEGORY_DIFFERENTIALS.get(category, []),
        "confidence": confidence,
        "next_inspection": CATEGORY_INSPECTION_STEPS.get(
            category,
            ["पानाच्या वरच्या आणि खालच्या बाजूचा स्पष्ट फोटो घ्या."],
        ),
        "recommendations": [management],
        "organic_options": CATEGORY_BIO_OPTIONS.get(category, []),
        "chemical_guidance": "केवळ अधिकृत कृषी तज्ज्ञांच्या खात्रीनंतर CIBRC नोंदणीकृत उत्पादन लेबलप्रमाणे वापरा. अंदाजाने डोस देऊ नयेत.",
        "sources": unique_sources + ["ICAR / संबंधित कृषी विद्यापीठ (VNMKV / CICR / MPKV)"],
        "note": "हे प्राथमिक उदाहरण आहे; प्रत्यक्ष निदानासाठी स्पष्ट फोटो आणि इतर माहिती आवश्यक आहे.",
    }


def format_marathi(result: dict) -> str:
    title = f"{result['crop'].title()} Disease Diagnosis"
    diff_lines = "\n".join(f"- {d}" for d in result.get("differential_issues", []))
    diff_block = f"\n\n3. इतर संभाव्य कारणे\n{diff_lines}" if diff_lines else ""
    inspect_lines = "\n".join(f"- {s}" for s in result.get("next_inspection", []))
    inspect_block = f"\n\n5. पुढील तपासणी\n{inspect_lines}" if inspect_lines else ""
    recs = "\n".join(result.get("recommendations", []))

    bio_block = ""
    if result.get("organic_options"):
        bio_lines = "\n".join(f"- {b}" for b in result["organic_options"])
        bio_block = f"\n\nजैविक / सेंद्रिय पर्याय (रोगानुसार):\n{bio_lines}"

    srcs = "\n".join(f"- {s}" for s in result["sources"])
    return (
        f"{title}\n"
        f"संभाव्य निदान\n\n"
        f"1. संभाव्य रोग\n{result['possible_issue']}\n\n"
        f"2. दिसणारी लक्षणे\n- {result['symptoms']}\n"
        f"- या लक्षणांची प्रत्यक्ष फोटोवरून पुष्टी आवश्यक आहे."
        f"{diff_block}\n\n"
        f"4. विश्वास पातळी\n{result['confidence']}"
        f"{inspect_block}\n\n"
        f"6. व्यवस्थापन\n{recs}"
        f"{bio_block}\n\n"
        f"रासायनिक मार्गदर्शन:\n{result.get('chemical_guidance', '')}\n\n"
        f"Source:\n{srcs}\n\n"
        f"{result['note']}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Diagnose probable crop disease from references/")
    parser.add_argument("--crop", required=True)
    parser.add_argument("--symptoms", required=True)
    parser.add_argument("--location", default=None)
    parser.add_argument("--stage", default=None)
    parser.add_argument("--spread", default=None)
    parser.add_argument("--duration", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    res = diagnose(args.crop, args.symptoms, args.location, args.stage, args.spread, args.duration)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else format_marathi(res))
