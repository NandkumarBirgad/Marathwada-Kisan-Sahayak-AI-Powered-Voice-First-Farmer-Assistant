"""Output Validation layer for Crop Disease Diagnosis Agent.

Enforces 4 strict quality gates before any diagnosis reaches the farmer:
1. Confidence capping (never claim High confidence from photo/symptoms alone).
2. Remove irrelevant cross-disease comparisons (e.g., Root Rot / YMV for Powdery Mildew).
3. Replace definitive microscopic claims ('spores') with cautious phrasing.
4. Strip blanket Trichoderma/Pseudomonas claims for non-soil-borne diseases.
"""

import re

INCOMPATIBLE_DIFFERENTIALS = {
    "powdery_mildew": ("yellow mosaic", "ymv", "पिवळा मोझॅक", "root rot", "charcoal rot", "मुळकुज", "चारकोल", "wilt", "मर रोग"),
    "leaf_spot": ("yellow mosaic", "ymv", "पिवळा मोझॅक", "root rot", "charcoal rot", "मुळकुज", "चारकोल"),
}

HIGH_CONFIDENCE_TERMS = ("जास्त", "उच्च", "high", "अधिक", "certain", "100%")
BLANKET_BIO_TERMS = ("trichoderma", "pseudomonas", "ट्रायकोडर्मा", "स्यूडोमोनास")

# Safe Marathi Vision typo fixes (prevents embarrassing or confusing words reaching farmers).
MARATHI_TYPO_FIXES = {
    "भोसरीसारखी": "बुरशीसारखी",
    "भोसरी": "बुरशी",
    "पातावर": "पानावर",
    "पातांवर": "पानांवर",
    "कपासाचा": "कापसाचा",
}


def _fix_marathi_typos(text: str, notes: list[str]) -> str:
    updated = text
    for wrong, right in MARATHI_TYPO_FIXES.items():
        if wrong in updated:
            updated = updated.replace(wrong, right)
            if "fixed_marathi_typo" not in notes:
                notes.append("fixed_marathi_typo")
    return updated


def _sanitize_microscopic_claims(text: str, notes: list[str]) -> str:
    if re.search(r"\bspores\b|बीजाणू|स्पोर", text, re.IGNORECASE):
        updated = re.sub(
            r"\bspores\b|बीजाणू|स्पोर",
            "बुरशीची fruiting bodies असू शकतात",
            text,
            flags=re.IGNORECASE,
        )
        notes.append("normalized_spore_claim")
        return updated
    return text


def validate_diagnosis_output(result: dict) -> tuple[dict, list[str]]:
    notes: list[str] = []
    category = result.get("symptom_category", "general")

    # 1. Confidence cap: never allow High/जास्त from photo/text alone.
    conf = str(result.get("confidence", "")).strip()
    if not conf or any(term in conf.lower() for term in HIGH_CONFIDENCE_TERMS):
        result["confidence"] = "मध्यम – अधिक तपासणी आवश्यक"
        notes.append("capped_high_confidence")
    elif "अधिक तपासणी" not in conf:
        result["confidence"] = f"{conf} – अधिक तपासणी आवश्यक"

    # 2. Remove irrelevant cross-disease comparisons AND deduplicate against primary disease.
    banned_diffs = INCOMPATIBLE_DIFFERENTIALS.get(category, ())
    primary_norm = str(result.get("possible_issue", "")).strip().lower()
    if result.get("differential_issues"):
        original = result["differential_issues"]
        seen: set[str] = set()
        filtered: list[str] = []
        for item in original:
            item_clean = _fix_marathi_typos(str(item).strip(), notes)
            item_norm = item_clean.lower()
            if not item_norm or item_norm in seen:
                continue
            if primary_norm and (item_norm == primary_norm or primary_norm in item_norm or item_norm in primary_norm):
                notes.append("removed_duplicate_differential")
                continue
            if banned_diffs and any(b in item_norm for b in banned_diffs):
                continue
            seen.add(item_norm)
            filtered.append(item_clean)
        if len(filtered) != len(original):
            notes.append("removed_irrelevant_differentials")
        result["differential_issues"] = filtered

    # 3. Cautious scientific wording + Marathi typo validation.
    result["symptoms"] = _fix_marathi_typos(
        _sanitize_microscopic_claims(str(result.get("symptoms", "")), notes),
        notes,
    )
    if result.get("differential_issues"):
        result["differential_issues"] = [
            _sanitize_microscopic_claims(d, notes) for d in result["differential_issues"]
        ]

    # 4. Strip blanket Trichoderma/Pseudomonas for non-soil-borne diseases.
    if category != "root_wilt" and result.get("organic_options"):
        original_bio = result["organic_options"]
        filtered_bio = [
            b for b in original_bio
            if not any(term in b.lower() for term in BLANKET_BIO_TERMS)
        ]
        if len(filtered_bio) != len(original_bio):
            notes.append("removed_blanket_biocontrol")
        result["organic_options"] = filtered_bio

    return result, notes
