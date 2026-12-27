"""End-to-end tests for the confirmation-gated AI Crop Doctor (/disease/doctor)."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from fastapi.testclient import TestClient
from app.main import app


def run_tests() -> None:
    c = TestClient(app)

    # Gate 1: Reject unverified hallucinated AI disease name ('Fusarium Leaf Spot').
    r1 = c.post(
        "/disease/doctor",
        json={
            "crop": "cotton",
            "candidate_disease": "Fusarium Leaf Spot",
            "symptoms": "पानावर तपकिरी डाग",
            "crop_stage": "Flowering",
            "spread_area": "अर्धा एकर",
            "both_sides_checked": True,
            "confirm_diagnosis": True,
        },
    ).json()
    assert r1["diagnosis_confirmed"] is False
    assert r1["medicine_recommended"] is False
    assert r1["unverified_ai_name"] is True
    assert r1["medicines"] == []
    print("[PASS] Gate 1: Unverified 'Fusarium Leaf Spot' rejected (no medicine).")

    # Gate 2: Missing evidence blocks medicine and asks ONE next question.
    r2 = c.post(
        "/disease/doctor",
        json={
            "crop": "cotton",
            "symptoms": "पानावर तपकिरी काळसर डाग",
            "confirm_diagnosis": True,
        },
    ).json()
    assert r2["diagnosis_confirmed"] is False
    assert r2["medicine_recommended"] is False
    assert r2["next_question"]
    print("[PASS] Gate 2: Missing crop_stage/spread_area blocked medicine ->", r2["next_question"])

    # Gate 3: All evidence present, but not yet confirmed -> Confirmation Gate.
    r3 = c.post(
        "/disease/doctor",
        json={
            "crop": "cotton",
            "candidate_disease": "Alternaria Leaf Spot",
            "symptoms": "पानावर तपकिरी काळसर डाग",
            "crop_stage": "Flowering",
            "spread_area": "अर्धा एकर",
            "both_sides_checked": True,
            "confirm_diagnosis": False,
        },
    ).json()
    assert r3["diagnosis_confirmed"] is False
    assert r3["medicine_recommended"] is False
    print("[PASS] Gate 3: Unconfirmed diagnosis paused before medicine.")

    # Gate 4: Verified Cotton Alternaria Leaf Spot + full evidence + confirmed -> Approved Medicine!
    r4 = c.post(
        "/disease/doctor",
        json={
            "crop": "cotton",
            "candidate_disease": "Alternaria Leaf Spot",
            "symptoms": "पानावर तपकिरी काळसर डाग",
            "crop_stage": "Flowering",
            "spread_area": "अर्धा एकर",
            "both_sides_checked": True,
            "confirm_diagnosis": True,
            "location": "Chh. Sambhajinagar",
        },
    ).json()
    assert r4["diagnosis_confirmed"] is True
    assert r4["medicine_recommended"] is True
    assert len(r4["medicines"]) >= 1
    assert not r4["blocked"]
    print("[PASS] Gate 4: Confirmed Cotton Alternaria -> Approved CIBRC/ICAR medicines returned!")

    # Rule 8: Verified disease without a verified CIBRC label claim -> exact Rule 8 fallback!
    r5 = c.post(
        "/disease/doctor",
        json={
            "crop": "soybean",
            "candidate_disease": "Powdery Mildew",
            "symptoms": "पानावर पांढऱ्या पावडरसारखा थर",
            "crop_stage": "Pod filling",
            "spread_area": "अर्धा एकर",
            "both_sides_checked": True,
            "confirm_diagnosis": True,
        },
    ).json()
    assert r5["diagnosis_confirmed"] is True
    assert r5["medicine_recommended"] is False
    assert r5["medicines"] == []
    assert "Verified chemical recommendation is not currently available" in r5["report_mr"]
    print("[PASS] Rule 8: No verified medicine claim for Soybean Powdery Mildew -> safe KVK fallback!")

    print("\n--- Final Treatment Report Preview ---\n" + r4["report_mr"])


if __name__ == "__main__":
    run_tests()
