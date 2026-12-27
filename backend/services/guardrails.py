"""Safety guardrails for Marathwada Kisan Sahayak RAG answers."""

import re

BANNED_OR_RESTRICTED_CHEMICALS = [
    "monocrotophos",
    "मोनोक्रोटोफॉस",
    "endosulfan",
    "एंडोसल्फान",
    "paraquat",
    "पॅराक्वाट",
    "phorate",
    "फोरेट",
    "carbofuran",
    "कार्बोफ्युरॉन",
    "methyl parathion",
    "मिथाईल पॅराथिऑन",
    "aldicarb",
    "अॅल्डिकार्ब",
    "chlordane",
    "क्लोरडेन",
]

DOSE_KEYWORDS = [
    "फवारणी",
    "खत",
    "औषध",
    "कीटकनाशक",
    "बुरशीनाशक",
    "मात्रा",
    "ग्राम",
    "मिली",
    "लिटर",
    "किलो",
    "एकरी",
    "हेक्टरी",
    "spray",
    "dose",
    "dosage",
    "pesticide",
    "fertilizer",
    "ml",
    "kg",
]

DOSE_DISCLAIMER = (
    "टीप: कोणतीही फवारणी, कीटकनाशक किंवा खताची मात्रा वापरण्यापूर्वी "
    "KVK किंवा कृषी अधिकाऱ्याचा सल्ला नक्की घ्या."
)

BLOCKED_ANSWER_TEMPLATE = (
    "सुरक्षेच्या कारणास्तव हे उत्तर थांबवले आहे, कारण यात प्रतिबंधित किंवा धोकादायक "
    "रसायनाचा उल्लेख आढळला ({terms}). कृपया पर्यायी सुरक्षित उपायांसाठी "
    "तुमच्या जवळच्या KVK किंवा कृषी अधिकाऱ्याशी संपर्क साधा."
)


def find_banned_chemicals(text: str) -> list[str]:
    lowered = text.lower()
    found: list[str] = []
    for chem in BANNED_OR_RESTRICTED_CHEMICALS:
        if chem.isascii():
            if re.search(rf"\b{re.escape(chem)}\b", lowered):
                found.append(chem)
        elif chem in text:
            found.append(chem)
    return found


def needs_dose_disclaimer(question: str, answer: str) -> bool:
    combined = f"{question} {answer}".lower()
    for kw in DOSE_KEYWORDS:
        if kw.isascii():
            if re.search(rf"\b{re.escape(kw)}\b", combined):
                return True
        elif kw in combined:
            return True
    return False


def apply_guardrails(question: str, answer: str) -> dict:
    """Apply banned-chemical filtering and conditional dose disclaimer."""
    blocked_terms = find_banned_chemicals(answer)
    if blocked_terms:
        terms = ", ".join(blocked_terms)
        return {
            "answer": BLOCKED_ANSWER_TEMPLATE.format(terms=terms),
            "disclaimer": DOSE_DISCLAIMER,
            "blocked": True,
        }

    disclaimer = DOSE_DISCLAIMER if needs_dose_disclaimer(question, answer) else None
    return {
        "answer": answer,
        "disclaimer": disclaimer,
        "blocked": False,
    }
