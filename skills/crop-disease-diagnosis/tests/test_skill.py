"""Automated tests & regression checks for the crop-disease-diagnosis skill."""

from pathlib import Path
import sys

SKILL_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = SKILL_ROOT.parents[1]
sys.path.insert(0, str(SKILL_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from build_index import build_index
from diagnose import diagnose, format_marathi, get_next_question
from services.disease_validator import validate_diagnosis_output


REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "references/sources.md",
    "references/crop-diseases/cotton-diseases.md",
    "references/crop-diseases/soybean-diseases.md",
    "references/crop-diseases/onion-diseases.md",
    "references/crop-diseases/tomato-diseases.md",
    "references/crop-diseases/chilli-diseases.md",
    "references/crop-diseases/tur-diseases.md",
    "references/crop-diseases/chickpea-diseases.md",
    "references/crop-diseases/sorghum-diseases.md",
    "references/symptoms/leaf-spots.md",
    "references/symptoms/yellowing.md",
    "references/symptoms/root-rot.md",
    "references/symptoms/wilting.md",
    "references/treatments/biological-control.md",
    "references/treatments/preventive-measures.md",
    "references/treatments/approved-pesticide-guidance.md",
    "scripts/build_index.py",
    "scripts/diagnose.py",
    "scripts/image_check.py",
    "examples/sample-conversations.md",
    "examples/expected-outputs.json",
    "tests/test_skill.py",
]


def test_structure() -> None:
    missing = [f for f in REQUIRED_FILES if not (SKILL_ROOT / f).exists()]
    assert not missing, f"Missing files: {missing}"
    print(f"[PASS] All {len(REQUIRED_FILES)} required skill files exist.")


def test_one_question_at_a_time() -> None:
    q1 = get_next_question({})
    assert q1 and "पीक" in q1
    q2 = get_next_question({"crop": "Cotton"})
    assert q2 and "लक्षणे" in q2
    q_done = get_next_question(
        {
            "crop": "Cotton",
            "symptoms": "पानांवर तपकिरी डाग",
            "location": "Chh. Sambhajinagar",
            "crop_stage": "Flowering",
            "spread_area": "अर्धा एकर",
            "duration": "5 days",
            "irrigation": "Drip",
        }
    )
    assert q_done is None
    print("[PASS] One-question-at-a-time follow-up logic works.")


def test_soybean_powdery_mildew_regression() -> None:
    res = diagnose(
        "Soybean",
        "पानावर पांढऱ्या पावडरसारखा थर आणि लहान काळसर ठिपके",
        location="Latur",
        crop_stage="Pod filling",
    )
    res, _ = validate_diagnosis_output(res)
    text = format_marathi(res)

    assert "भुरी रोग" in res["possible_issue"] or "Powdery Mildew" in res["possible_issue"], res["possible_issue"]
    assert "जास्त" not in res["confidence"], f"Confidence must never be High: {res['confidence']}"
    assert "अधिक तपासणी" in res["confidence"]
    for forbidden in ("Yellow Mosaic", "YMV", "पिवळा मोझॅक", "Root Rot", "Charcoal Rot", "मुळकुज", "Trichoderma", "Pseudomonas"):
        assert forbidden.lower() not in text.lower(), f"Forbidden irrelevant term leaked: {forbidden}"
    assert "Downy Mildew" in text
    assert "Whitefly / Mealybugs" in text
    assert "पुढील तपासणी" in text
    print("[PASS] Soybean Powdery Mildew regression tests passed.")
    print("\n--- Verified Powdery Mildew Output ---\n" + text)


def test_validator_catches_bad_outputs() -> None:
    dirty = {
        "symptom_category": "powdery_mildew",
        "symptoms": "पानावर पांढरा थर आणि काळे spores आहेत",
        "confidence": "जास्त",
        "differential_issues": ["Root Rot / Charcoal Rot", "Yellow Mosaic Virus", "Downy Mildew"],
        "organic_options": ["Trichoderma viride वापरा"],
    }
    cleaned, notes = validate_diagnosis_output(dirty)
    assert "capped_high_confidence" in notes
    assert "removed_irrelevant_differentials" in notes
    assert "normalized_spore_claim" in notes
    assert "removed_blanket_biocontrol" in notes
    assert "fruiting bodies" in cleaned["symptoms"]
    assert cleaned["differential_issues"] == ["Downy Mildew"]
    assert cleaned["organic_options"] == []
    print("[PASS] Output validator caught all 4 unsafe/irrelevant patterns:", notes)


if __name__ == "__main__":
    build_index()
    test_structure()
    test_one_question_at_a_time()
    test_soybean_powdery_mildew_regression()
    test_validator_catches_bad_outputs()
