"""Agricultural Medicine Verification Agent (strict 9-field verification & rejection engine)."""

import json
from pathlib import Path
import re

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "approved_medicines.json"
OFFICIAL_SOURCE_KEYWORDS = ("cibrc", "ppqs", "icar", "vnmkv", "mpkv")
FORMULATION_PATTERN = re.compile(r"\b(SC|WP|EC|SG|SL|WG|SP|FS|CS|ZC|WDG)\b", re.IGNORECASE)

REQUIRED_FIELDS = (
    "active_ingredient",
    "label_claim",
    "dosage",
    "application",
    "waiting_period",
    "source",
    "reference_date",
)


def _extract_formulation(record: dict) -> str:
    if record.get("formulation"):
        return str(record["formulation"]).strip()
    text = f"{record.get('product_name', '')} {record.get('active_ingredient', '')}"
    match = FORMULATION_PATTERN.search(text)
    return match.group(1).upper() if match else ""


def _classify_claim_type(record: dict) -> str:
    """Distinguish explicit CIBRC/PPQS approved label claims from research advisories."""
    if record.get("claim_type"):
        return str(record["claim_type"])
    combined = f"{record.get('label_claim', '')} {record.get('source', '')}".lower()
    if "cibrc" in combined or "ppqs" in combined:
        return "approved_label"
    if "advisory" in combined or "icar" in combined or "vnmkv" in combined or "mpkv" in combined:
        return "research_advisory"
    return "unverified"


def verify_medicine_record(
    record: dict,
    expected_crop: str,
    record_crop: str,
    expected_disease: str,
    record_disease_en: str,
    record_disease_mr: str,
) -> dict:
    """Run all 9 mandatory verification checks on a single medicine record."""
    reasons: list[str] = []

    if record_crop.strip().lower() != expected_crop.strip().lower():
        reasons.append(f"crop_mismatch ({record_crop} != {expected_crop})")

    exp_d = expected_disease.strip().lower()
    if exp_d not in (record_disease_en.strip().lower(), record_disease_mr.strip().lower()):
        reasons.append("disease_mismatch")

    for field in REQUIRED_FIELDS:
        val = str(record.get(field) or "").strip()
        if not val:
            reasons.append(f"missing_{field}")

    formulation = _extract_formulation(record)
    if not formulation:
        reasons.append("missing_formulation")

    source_l = str(record.get("source") or "").lower()
    if not any(kw in source_l for kw in OFFICIAL_SOURCE_KEYWORDS):
        reasons.append("unofficial_source")

    claim_type = _classify_claim_type(record)
    if claim_type != "approved_label":
        reasons.append(f"not_explicit_approved_label ({claim_type})")

    # Reject placeholder waiting period if caller requires explicit numeric label verification.
    waiting_l = str(record.get("waiting_period") or "").lower()
    is_numeric_waiting = bool(re.search(r"\d+", waiting_l))

    return {
        "verified": len(reasons) == 0,
        "claim_type": claim_type,
        "formulation": formulation,
        "explicit_waiting_days": is_numeric_waiting,
        "rejection_reasons": reasons,
        "record": record,
    }


def verify_medicines_for_disease(crop: str, disease: str, max_results: int = 3) -> dict:
    """STEP 1-5: Search official catalog, strictly verify every field, return up to 3."""
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8")).get("diseases", [])
    crop_l = crop.strip().lower()
    disease_l = disease.strip().lower()

    matched_entry = None
    for entry in catalog:
        if entry["crop"].lower() != crop_l:
            continue
        aliases = [a.lower() for a in entry.get("aliases", [])]
        if disease_l in (
            entry["disease_id"].lower(),
            entry["disease_name_en"].lower(),
            entry["disease_name_mr"].lower(),
            *aliases,
        ):
            matched_entry = entry
            break

    if not matched_entry:
        return {
            "crop": crop,
            "disease": disease,
            "verified_count": 0,
            "verified_medicines": [],
            "advisory_only": [],
            "rejected": [],
            "summary_mr": (
                f"'{crop}' पिकातील '{disease}' रोगासाठी अधिकृत पडताळलेली रासायनिक नोंद "
                "सध्या उपलब्ध नाही. कृपया जवळच्या KVK किंवा कृषी तज्ज्ञांचा सल्ला घ्या."
            ),
        }

    verified: list[dict] = []
    advisory_only: list[dict] = []
    rejected: list[dict] = []

    for med in matched_entry.get("approved_medicines", []):
        check = verify_medicine_record(
            med,
            expected_crop=crop,
            record_crop=matched_entry["crop"],
            expected_disease=matched_entry["disease_name_en"],
            record_disease_en=matched_entry["disease_name_en"],
            record_disease_mr=matched_entry["disease_name_mr"],
        )
        if check["verified"]:
            verified.append(
                {
                    "product_name": med["product_name"],
                    "active_ingredient": med["active_ingredient"],
                    "formulation": check["formulation"],
                    "claim_type": check["claim_type"],
                    "label_claim": med["label_claim"],
                    "dosage": med["dosage"],
                    "water_quantity": med.get("water_quantity", "अधिकृत लेबलप्रमाणे"),
                    "timing_stage": med.get("timing_stage", "सुरुवातीची लक्षणे दिसताच"),
                    "spray_frequency": med.get("spray_frequency", "अधिकृत लेबल व KVK सल्ल्यानुसार"),
                    "spray_interval": med.get("spray_interval", "अधिकृत लेबल व KVK सल्ल्यानुसार"),
                    "application": med["application"],
                    "precautions": med.get("precautions", "PPE वापरा आणि लेबल वाचा."),
                    "waiting_period": med["waiting_period"],
                    "explicit_waiting_days": check["explicit_waiting_days"],
                    "source": med["source"],
                    "reference_date": med["reference_date"],
                }
            )
        elif check["claim_type"] == "research_advisory":
            advisory_only.append(
                {
                    "product_name": med["product_name"],
                    "reason": "संशोधन सल्ला (ICAR/VNMKV Advisory) आहे; स्वतंत्र CIBRC लेबल पुष्टी आवश्यक आहे.",
                    "source": med.get("source"),
                }
            )
        else:
            rejected.append(
                {
                    "product_name": med.get("product_name", "unknown"),
                    "reasons": check["rejection_reasons"],
                }
            )

    verified = verified[:max_results]
    if verified:
        summary = (
            f"'{matched_entry['disease_name_mr']} ({matched_entry['disease_name_en']})' साठी "
            f"{len(verified)} अधिकृत पडताळलेले पर्याय मिळाले. फवारणीपूर्वी बाटलीवरील प्रतीक्षा कालावधी व लेबल तपासा."
        )
    else:
        summary = (
            f"'{matched_entry['disease_name_mr']}' साठी संपूर्ण अधिकृत लेबल पडताळणी झालेले "
            "रासायनिक औषध सध्या उपलब्ध नाही. अंदाजाने डोस दिलेला नाही — कृपया KVK शी संपर्क साधा."
        )

    return {
        "crop": matched_entry["crop"],
        "disease": f"{matched_entry['disease_name_mr']} ({matched_entry['disease_name_en']})",
        "verified_count": len(verified),
        "verified_medicines": verified,
        "advisory_only": advisory_only,
        "rejected": rejected,
        "summary_mr": summary,
    }
